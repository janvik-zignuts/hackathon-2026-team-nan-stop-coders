from datetime import timedelta
from enum import StrEnum

from proctor_worker.contract import EventType, SessionState

# A proctor is in the room, or can still join
OPEN_STATES = (SessionState.WAITING, SessionState.SCANNING, SessionState.LIVE)

# How long the interviewer waits for a proctor to join, and for a scan to end
PROCTOR_WAIT = timedelta(seconds=15)
SCAN_MARGIN = timedelta(seconds=30)

UPLOAD_JOB = "upload_evidence"
EVENT_SUBJECT = "proctoring_event"
EVIDENCE_MIME_TYPE = "image/webp"
SWEEP_BATCH = 100
TIMELINE_OVERLAP = timedelta(seconds=10)
MAX_EVENTS_PER_SESSION = 2000

# Where someone looks is weak evidence, so it never asks for a review by itself
WEAK_TYPES = (EventType.GAZE_OFF, EventType.GAZE_OFF_LONG)
# These ask for a review also as a warning
STRONG_TYPES = (
    EventType.MULTIPLE_PEOPLE,
    EventType.DEVICE,
    EventType.NO_FACE,
    EventType.SCAN_MULTIPLE_PEOPLE,
    EventType.SCAN_DEVICE,
)


class ReviewState(StrEnum):
    UNREVIEWED = "unreviewed"
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"


class EventSource(StrEnum):
    CAMERA = "camera"
    PAGE = "page"


class AuditAction(StrEnum):
    OPENED = "application.integrity_opened"
    REVIEWED = "application.integrity_event_reviewed"


class ProctoringMessage:
    OPTIONS = "Proctoring options fetched successfully."
    CONFIG = "Proctoring settings fetched successfully."
    EVENTS_SAVED = "Proctoring events saved."
    STATE_SAVED = "Proctoring state saved."
    SUMMARY = "Integrity summary fetched successfully."
    TIMELINE = "Integrity timeline fetched successfully."
    REVIEWED = "Review saved."
