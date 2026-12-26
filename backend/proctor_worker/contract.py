"""What the API and the proctor worker agree on. The API imports this file, so the two
sides cannot differ. It imports nothing of either side.
"""

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, Field


class Sensitivity(StrEnum):
    """Chooses a set of thresholds in the worker."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SessionState(StrEnum):
    # No proctor has joined yet
    WAITING = "waiting"
    SCANNING = "scanning"
    LIVE = "live"
    FINISHED = "finished"
    # These never have a proctor. They tell the hiring team why
    NOT_AGREED = "not_agreed"
    EXCUSED = "excused"
    UNAVAILABLE = "unavailable"


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class EventMode(StrEnum):
    SCAN = "scan"
    LIVE = "live"


class EvidenceState(StrEnum):
    NONE = "none"
    PENDING = "pending"
    UPLOADED = "uploaded"
    # The picture was gone before it could be uploaded
    LOST = "lost"
    DELETED = "deleted"


class Detectors(BaseModel):
    """What is checked. Each one can be switched off."""

    multiple_people: bool = True
    phones: bool = True
    laptops: bool = Field(
        default=True,
        description="A second laptop. Switch it off for people with a separate webcam: "
        "their own laptop can be in the picture",
    )
    no_face: bool = Field(default=True, description="Nobody in the picture")
    face_not_visible: bool = Field(
        default=True, description="Someone is there, but turned away"
    )
    head_turn: bool = True
    gaze: bool = Field(
        default=True, description="Looking away from the screen. Weak evidence"
    )
    low_light: bool = True


class ProctoringSettings(BaseModel):
    detectors: Detectors = Detectors()
    is_camera_required: bool = Field(
        default=True,
        description="Notes when the camera is off. It never stops an interview, and it "
        "does not count for people who did not agree to camera checks",
    )
    sensitivity: Sensitivity = Sensitivity.MEDIUM
    is_scan_required: bool = Field(
        default=False, description="Show the room with the camera before the interview"
    )
    scan_seconds: Annotated[int, Field(ge=10, le=60)] = 20
    show_warnings: bool = Field(
        default=True,
        description="Tell the candidate about things they can fix, such as a dark room, "
        "a phone or another person in the picture",
    )
    snapshot_seconds: Annotated[int, Field(ge=0, le=600)] = Field(
        default=60, description="A picture every so many seconds. 0: none"
    )
    retention_days: Annotated[int, Field(ge=1, le=365)] = Field(
        default=90,
        description="Pictures are deleted after this, or earlier when the organisation "
        "keeps data for a shorter time",
    )


# Redis. The API writes the rooms, the worker everything else

# A hash: ID of the interview to the time it was added
ROOMS_KEY = "proctor:rooms"
EVIDENCE_LIFETIME_SECONDS = 3600


def get_evidence_key(event_id: str) -> str:
    """The picture of an event, until the upload job has put it in the storage."""
    return f"proctor:evidence:{event_id}"


# Events


class EventType(StrEnum):
    MULTIPLE_PEOPLE = "multiple_people_detected"
    DEVICE = "prohibited_device_detected"
    NO_FACE = "no_face_detected"
    FACE_NOT_VISIBLE = "face_not_visible"
    HEAD_TURNED = "head_turned_pattern"
    HEAD_TURNED_LONG = "head_turn_long"
    GAZE_OFF = "gaze_off_screen_pattern"
    GAZE_OFF_LONG = "gaze_long"
    TOO_DARK = "environment_too_dark"
    CAMERA_OFF = "camera_off"
    SCAN_MULTIPLE_PEOPLE = "scan_multiple_people"
    SCAN_DEVICE = "scan_device_detected"
    SCAN_COMPLETED = "scan_completed"
    SCAN_SNAPSHOT = "scan_snapshot"
    REFERENCE_PHOTO = "reference_photo"
    PERIODIC_SNAPSHOT = "periodic_snapshot"


# Pictures for context. They are never shown as something that was noticed
SNAPSHOT_TYPES = frozenset(
    {
        EventType.SCAN_COMPLETED,
        EventType.SCAN_SNAPSHOT,
        EventType.REFERENCE_PHOTO,
        EventType.PERIODIC_SNAPSHOT,
    }
)

EventId = Annotated[str, Field(pattern=r"^[0-9a-f-]{36}$")]
MAX_EVENTS_PER_BATCH = 50


class EventRecord(BaseModel):
    """The worker makes the ID, so sending an event twice saves it once."""

    id: EventId
    type: EventType
    severity: Severity
    mode: EventMode
    occurred_at: AwareDatetime
    episode_id: EventId | None = None
    duration_ms: Annotated[int, Field(ge=0)] | None = None
    details: dict[str, Any] = {}
    has_picture: bool = False


class EventBatch(BaseModel):
    events: Annotated[
        list[EventRecord], Field(min_length=1, max_length=MAX_EVENTS_PER_BATCH)
    ]


class ScanStatus(StrEnum):
    PASSED = "passed"
    ISSUES_FOUND = "issues_found"
    # No proctor came, or the camera never turned on
    SKIPPED = "skipped"


class ScanResult(BaseModel):
    status: ScanStatus
    issues: list[EventType] = []


# The internal API


class ProctoringConfig(BaseModel):
    is_running: bool = Field(description="False: do not join, or leave now")
    room: str
    candidate_identity: str
    settings: ProctoringSettings
    needs_scan: bool = Field(description="The interviewer waits for the scan")
    has_reference_photo: bool
    frames: int = Field(description="Of earlier workers. New totals add to it")
    camera_off_ms: int


class StateReport(BaseModel):
    """Totals, not differences, so sending a report twice changes nothing."""

    worker_id: Annotated[str, Field(max_length=120)]
    status: Literal[SessionState.SCANNING, SessionState.LIVE, SessionState.FINISHED]
    frames: Annotated[int, Field(ge=0)]
    average_ms: Annotated[int, Field(ge=0)] | None = None
    camera_off_ms: Annotated[int, Field(ge=0)]
    scan_result: ScanResult | None = None


class StateAnswer(BaseModel):
    is_running: bool = Field(description="False: leave the room")
    needs_scan: bool = Field(description="False during a scan: it was given up")


# To the page of the candidate, on the topic `verviq.events`


class CandidateMessage(StrEnum):
    WARNING = "proctor.warning"
    SCAN_COMPLETED = "proctor.scan_completed"
