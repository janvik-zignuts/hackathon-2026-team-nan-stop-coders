"""Looks at one picture: people, devices, faces, where they look, and light."""

import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import mediapipe as mp
import numpy as np
import onnxruntime
from mediapipe.tasks.python import BaseOptions, vision
from numpy.typing import NDArray
from PIL import Image

from proctor_worker.calibration import GazeCalibration
from proctor_worker.contract import ProctoringSettings
from proctor_worker.geometry import (
    Direction,
    find_gaze,
    find_head_direction,
    measure_iris_offset,
    read_yaw_degrees,
)
from proctor_worker.rules import LAPTOP, PHONE, Device, Signals
from proctor_worker.thresholds import PRESETS, Thresholds

# Height, width and the three colours red, green and blue
type Picture = NDArray[np.uint8]

DETECTOR_FILE = "rf-detr-nano.onnx"
FACE_FILE = "face_landmarker.task"
MAX_FACES = 3

PERSON = "person"
# The numbers of the COCO data set, which the model was trained with
CLASSES = {1: PERSON, 73: LAPTOP, 77: PHONE}
# Two boxes of one kind that cover each other this much are the same thing
SAME_BOX = 0.6
# What the model was trained with
COLOUR_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
COLOUR_DEVIATION = np.array([0.229, 0.224, 0.225], dtype=np.float32)


@dataclass(frozen=True)
class FoundObjects:
    people: int = 0
    devices: tuple[Device, ...] = ()


class ObjectDetector(Protocol):
    def detect(self, picture: Picture, limits: Thresholds) -> FoundObjects: ...


class RfDetrDetector:
    """RF-DETR Nano (Apache-2.0). One can serve every session of a process."""

    def __init__(self, path: Path, *, threads: int) -> None:
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        # Without this, waiting threads keep the processor busy between two pictures
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self._session = onnxruntime.InferenceSession(
            str(path), options, providers=["CPUExecutionProvider"]
        )
        source = self._session.get_inputs()[0]
        self._input = source.name
        self._size = (int(source.shape[3]), int(source.shape[2]))

    def detect(self, picture: Picture, limits: Thresholds) -> FoundObjects:
        height, width = picture.shape[:2]
        small = Image.fromarray(picture).resize(self._size, Image.Resampling.BILINEAR)
        values = np.asarray(small, dtype=np.float32) / 255
        values = (values - COLOUR_MEAN) / COLOUR_DEVIATION
        boxes, logits = self._session.run(
            ["dets", "labels"], {self._input: values.transpose(2, 0, 1)[None]}
        )
        least = {
            PERSON: limits.person_score,
            PHONE: limits.phone_score,
            LAPTOP: limits.laptop_score,
        }
        found: list[Device] = []
        for number, label in CLASSES.items():
            scores = 1 / (1 + np.exp(-logits[0, :, number]))
            order = np.argsort(-scores)
            kept: list[Device] = []
            for index in order[scores[order] >= least[label]]:
                x, y, w, h = boxes[0, index]
                box = (
                    round(float(x - w / 2) * width),
                    round(float(y - h / 2) * height),
                    round(float(x + w / 2) * width),
                    round(float(y + h / 2) * height),
                )
                if all(_overlap(box, other.box) < SAME_BOX for other in kept):
                    kept.append(Device(label, float(scores[index]), box))
            found += kept
        return FoundObjects(
            people=sum(item.label == PERSON for item in found),
            devices=tuple(item for item in found if item.label != PERSON),
        )


def _overlap(a: Sequence[int], b: Sequence[int]) -> float:
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0
    shared = width * height
    areas = ((box[2] - box[0]) * (box[3] - box[1]) for box in (a, b))
    return shared / (sum(areas) - shared)


@dataclass
class Timings:
    """Milliseconds for each stage, added up."""

    pictures: int = 0
    total_ms: float = 0
    stages: dict[str, float] = field(default_factory=dict)

    def add(self, stage: str, started_at: float) -> None:
        spent = (time.perf_counter() - started_at) * 1000
        self.stages[stage] = self.stages.get(stage, 0) + spent
        self.total_ms += spent

    @property
    def average_ms(self) -> int | None:
        return round(self.total_ms / self.pictures) if self.pictures else None

    def describe(self) -> str:
        count = max(self.pictures, 1)
        stages = " ".join(f"{k}={v / count:.0f}ms" for k, v in self.stages.items())
        return f"pictures={self.pictures} average={self.average_ms or 0}ms {stages}"


class Analyser:
    """For one interview. Not safe for two pictures at the same time."""

    def __init__(
        self,
        settings: ProctoringSettings,
        detector: ObjectDetector,
        face_model: Path,
        *,
        objects_every: int,
    ) -> None:
        self._on = settings.detectors
        self._limits = PRESETS[settings.sensitivity]
        self._detector = detector
        self._objects_every = objects_every
        self._faces = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(face_model)),
                num_faces=MAX_FACES,
                output_facial_transformation_matrixes=True,
            )
        )
        self.timings = Timings()
        self.restart()

    def restart(self) -> None:
        """After the scan, or when the camera comes back: nothing seen before counts."""
        self._calibration = GazeCalibration(self._limits.iris_ratio)
        self.forget_objects()

    def forget_objects(self) -> None:
        self._objects = FoundObjects()
        self._until_objects = 0

    def close(self) -> None:
        self._faces.close()

    def analyse(self, picture: Picture, at: float) -> Signals:
        # Every 4th pixel says enough about the light
        brightness = float(picture[::4, ::4].mean())
        self._look_for_objects(picture)
        started_at = time.perf_counter()
        result = self._faces.detect(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=picture)
        )
        self.timings.add("faces", started_at)
        self.timings.pictures += 1
        faces = result.face_landmarks
        head = gaze = Direction.CENTER
        if len(faces) == 1:
            height, width = picture.shape[:2]
            points = np.array([(p.x * width, p.y * height) for p in faces[0]])
            head = find_head_direction(points, self._limits.yaw_ratio)
            if head is Direction.CENTER:
                # The eyes of a turned head say nothing about the screen
                yaw = read_yaw_degrees(result.facial_transformation_matrixes[0])
                gaze = self._read_gaze(points, yaw, at)
        return Signals(
            people=self._objects.people,
            faces=len(faces),
            brightness=brightness,
            devices=self._objects.devices,
            head=head,
            gaze=gaze,
            gaze_confidence=self._calibration.confidence,
        )

    def _look_for_objects(self, picture: Picture) -> None:
        if self._until_objects > 0:
            self._until_objects -= 1
            return
        self._until_objects = self._objects_every - 1
        started_at = time.perf_counter()
        found = self._detector.detect(picture, self._limits)
        self.timings.add("objects", started_at)
        wanted = {PHONE: self._on.phones, LAPTOP: self._on.laptops}
        self._objects = FoundObjects(
            found.people, tuple(d for d in found.devices if wanted[d.label])
        )

    def _read_gaze(
        self, points: NDArray[np.float64], yaw: float, at: float
    ) -> Direction:
        offset = measure_iris_offset(points)
        gaze = find_gaze(points, offset, self._calibration.ratio)
        if gaze is Direction.CENTER:
            self._calibration.add(offset, yaw, at)
        return gaze
