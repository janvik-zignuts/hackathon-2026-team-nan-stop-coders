"""Runs the checks over a video file and prints events and timings. Nothing is saved.

Run with: python -m proctor_worker.replay clip.mp4 [--sensitivity high] [--save folder]
"""

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

from proctor_worker.config import get_settings
from proctor_worker.contract import ProctoringSettings, Sensitivity
from proctor_worker.evidence import encode
from proctor_worker.rules import LiveRules
from proctor_worker.session import load_detector
from proctor_worker.vision import FACE_FILE, Analyser


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", type=Path)
    parser.add_argument("--sensitivity", type=Sensitivity, default=Sensitivity.MEDIUM)
    parser.add_argument("--save", type=Path, help="Folder for the pictures of events")
    options = parser.parse_args()

    settings = get_settings()
    checks = ProctoringSettings(sensitivity=options.sensitivity)
    analyser = Analyser(
        checks,
        load_detector(settings),
        settings.PROCTOR_MODELS_DIR / FACE_FILE,
        objects_every=settings.PROCTOR_OBJECTS_EVERY,
    )
    rules = LiveRules(checks, cooldown_s=settings.PROCTOR_COOLDOWN_S)
    video = cv2.VideoCapture(str(options.clip))
    if not video.isOpened():
        sys.exit(f"{options.clip} cannot be opened")
    if options.save:
        options.save.mkdir(parents=True, exist_ok=True)

    next_at = 0.0
    while video.grab():
        at = video.get(cv2.CAP_PROP_POS_MSEC) / 1000
        if at < next_at:
            continue
        next_at = at + 1 / settings.PROCTOR_FPS
        is_read, frame = video.retrieve()
        if not is_read:
            continue
        picture = np.ascontiguousarray(frame[:, :, ::-1], dtype=np.uint8)
        for firing in rules.check_picture(analyser.analyse(picture, at), at):
            print(f"{at:7.1f}s {firing.severity:8} {firing.type} {firing.details}")
            if options.save:
                name = f"{at:07.1f}-{firing.type}.webp"
                (options.save / name).write_bytes(encode(picture))
    print(analyser.timings.describe())
    analyser.close()


if __name__ == "__main__":
    main()
