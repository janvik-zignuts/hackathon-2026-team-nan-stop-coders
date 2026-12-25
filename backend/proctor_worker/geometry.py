"""Where a face and its eyes point. Pure functions on the points of one face.

Left and right are those of the picture, as a person sees it who looks at the snapshot.
"""

import math
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

# x and y in pixels, one row for each of the 478 points of MediaPipe
type Points = NDArray[np.float64]

NOSE = 1
# Outer and inner corner of each eye, and its iris, in the order of the picture
EYES = (((33, 133), 468), ((263, 362), 473))
OUTER_CORNERS = (33, 263)
# Where the line of the eyes is in a face that looks ahead, and how far is still ahead
EYE_LINE = 0.40
EYE_LINE_MARGIN = 0.15


class Direction(StrEnum):
    CENTER = "center"
    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"


def _eye_distance(points: Points) -> float:
    left, right = OUTER_CORNERS
    return max(float(np.linalg.norm(points[left] - points[right])), 1.0)


def find_head_direction(points: Points, ratio: float) -> Direction:
    left, right = OUTER_CORNERS
    middle = (points[left][0] + points[right][0]) / 2
    offset = float(points[NOSE][0] - middle) / _eye_distance(points)
    if offset < -ratio:
        return Direction.LEFT
    return Direction.RIGHT if offset > ratio else Direction.CENTER


def read_yaw_degrees(matrix: NDArray[np.float64]) -> float:
    """From the 4x4 matrix that MediaPipe gives for a face. 0 is straight ahead."""
    return math.degrees(
        math.atan2(-matrix[2, 0], math.hypot(matrix[0, 0], matrix[1, 0]))
    )


def measure_iris_offset(points: Points) -> float:
    """Mean of both eyes, as a share of the distance between them. Left is negative."""
    offsets = [
        points[iris][0] - (points[outer][0] + points[inner][0]) / 2
        for (outer, inner), iris in EYES
    ]
    return float(np.mean(offsets)) / _eye_distance(points)


def find_gaze(points: Points, offset: float, ratio: float) -> Direction:
    if offset < -ratio:
        return Direction.LEFT
    if offset > ratio:
        return Direction.RIGHT
    top, bottom = float(points[:, 1].min()), float(points[:, 1].max())
    height = max(bottom - top, 1.0)
    iris = float(np.mean([points[iris][1] for _, iris in EYES]))
    distance = (iris - top) / height - EYE_LINE
    if distance < -EYE_LINE_MARGIN:
        return Direction.UP
    return Direction.DOWN if distance > EYE_LINE_MARGIN else Direction.CENTER
