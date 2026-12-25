"""When something counts. Tune these for other cameras and lighting."""

from dataclasses import dataclass, replace

from proctor_worker.contract import Sensitivity


@dataclass(frozen=True)
class Thresholds:
    # Least score of the object detector
    person_score: float = 0.4
    phone_score: float = 0.25
    laptop_score: float = 0.4
    # Nose away from the middle of the eyes, as a share of the distance between them
    yaw_ratio: float = 0.25
    # Iris away from the middle of the eye, as a share of the distance between the eyes.
    # 3.5 pixels of the reference, at the size it was tuned for
    iris_ratio: float = 0.035
    # Mean of the grey picture, 0 to 255
    dark_below: float = 45

    seen_s: float = 1
    hidden_face_s: float = 3
    dark_s: float = 3
    turned_s: float = 5
    turned_long_s: float = 20
    camera_off_s: float = 5


MEDIUM = Thresholds()
PRESETS = {
    Sensitivity.MEDIUM: MEDIUM,
    # Fewer notes: surer of what it sees, and for longer
    Sensitivity.LOW: replace(
        MEDIUM,
        person_score=0.5,
        phone_score=0.4,
        laptop_score=0.5,
        yaw_ratio=0.35,
        iris_ratio=0.045,
        dark_below=35,
        seen_s=2,
        hidden_face_s=5,
        dark_s=5,
        turned_s=8,
        turned_long_s=30,
        camera_off_s=10,
    ),
    Sensitivity.HIGH: replace(
        MEDIUM,
        person_score=0.35,
        phone_score=0.2,
        laptop_score=0.35,
        yaw_ratio=0.2,
        iris_ratio=0.03,
        dark_below=55,
        hidden_face_s=2,
        dark_s=2,
        turned_s=4,
        turned_long_s=15,
    ),
}
