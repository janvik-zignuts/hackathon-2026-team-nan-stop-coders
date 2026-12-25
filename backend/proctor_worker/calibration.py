"""Learns how the eyes of one person look when they look ahead."""

from statistics import fmean, stdev

MIN_SAMPLES = 12
MAX_YAW_DEGREES = 20
TIME_LIMIT_S = 180
# Eyes are never perfectly still. About one pixel, as a share of the eye distance
MIN_DEVIATION = 0.01

STANDARD_CONFIDENCE = 0.65
CALIBRATED_CONFIDENCE = 0.85


class GazeCalibration:
    def __init__(self, ratio: float) -> None:
        self.ratio = ratio
        self.confidence = STANDARD_CONFIDENCE
        self._samples: list[float] = []
        self._started_at: float | None = None
        self._is_done = False

    def add(self, offset: float, yaw_degrees: float, at: float) -> None:
        """Give it only samples of someone who looks ahead."""
        if self._is_done:
            return
        if self._started_at is None:
            self._started_at = at
        if at - self._started_at > TIME_LIMIT_S:
            # The standard stays. Samples from so far apart say little
            self._is_done = True
            return
        if abs(yaw_degrees) > MAX_YAW_DEGREES:
            return
        self._samples.append(offset)
        if len(self._samples) >= MIN_SAMPLES:
            deviation = max(stdev(self._samples), MIN_DEVIATION)
            self.ratio = abs(fmean(self._samples)) + 2.5 * deviation
            self.confidence = CALIBRATED_CONFIDENCE
            self._is_done = True
