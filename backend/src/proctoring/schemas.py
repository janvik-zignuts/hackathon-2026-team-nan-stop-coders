from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints

from proctor_worker.contract import (
    EventMode,
    EvidenceState,
    ProctoringSettings,
    ScanResult,
    SessionState,
    Severity,
)
from src.proctoring.constants import EventSource, ReviewState


class ProctoringSetup(BaseModel):
    """The box "Enable proctoring" and its settings."""

    is_enabled: bool = Field(
        description="On an interview round: whether the box is ticked at first. On an "
        "invitation: whether this interview is proctored"
    )
    settings: ProctoringSettings | None = Field(
        default=None, description="Null: the standard settings"
    )


class ProctoringOptions(BaseModel):
    can_proctor: bool = Field(
        description="False when this server is not set up for it. Then disable the box"
    )
    standard: ProctoringSettings


# The candidate


class ScanTask(BaseModel):
    """The look around the room. The interviewer joins after it."""

    seconds: int
    check_every_seconds: int = Field(
        description="Call `POST /candidate/voice-interview/scan/check` this often"
    )


class ScanCheck(BaseModel):
    is_interviewer_sent: bool = Field(description="True: stop checking")
    is_scanning: bool = Field(description="The camera is being looked at now")
    result: ScanResult | None


# The hiring team


class EventCount(BaseModel):
    source: EventSource
    type: str
    severity: Severity
    count: int


class ReferencePhoto(BaseModel):
    url: str = Field(description="Works for 5 minutes")
    taken_at: datetime


class IntegritySummary(BaseModel):
    status: SessionState | Literal["off"] = Field(
        description="`off`: the box was not ticked. `not_agreed`, `excused` (approved "
        "help) and `unavailable` (not set up, or no proctor came): there were no camera "
        "checks, and that says nothing against the candidate"
    )
    is_review_suggested: bool = Field(
        description="Someone should look at the timeline. Never proof of anything"
    )
    critical_count: int
    unreviewed_count: int
    counts: list[EventCount]
    scan: ScanResult | None
    camera_off_seconds: int
    reference_photo: ReferencePhoto | None
    started_at: datetime | None
    ended_at: datetime | None


class InterviewCameraChecks(BaseModel):
    """The camera checks of one interview, in short, for the report of a candidate."""

    session_id: str = Field(
        description="Voice interview. Open `GET /voice-interviews/{session_id}/integrity` "
        "and its `/timeline` for the pictures and to review"
    )
    status: SessionState = Field(
        description="`not_agreed`, `excused` and `unavailable`: there were no camera "
        "checks, and that says nothing against the candidate"
    )
    is_review_suggested: bool = Field(
        description="Someone should look at the timeline. Never proof of anything"
    )
    critical_count: int
    unreviewed_count: int = Field(
        description="Only of the camera. Page events are in `checks` of the report"
    )
    counts: list[EventCount]
    started_at: datetime | None
    ended_at: datetime | None


class RecordingPlace(BaseModel):
    recording_id: str = Field(description="Ask for a playback link of this part")
    offset_ms: int = Field(description="Where to start in this part")


class TimelineItem(BaseModel):
    id: str
    source: EventSource
    type: str
    severity: Severity
    mode: EventMode
    occurred_at: datetime
    duration_ms: int | None = Field(
        description="How long it had lasted when it was noted, not in total"
    )
    details: dict[str, Any] = Field(
        description="Depends on `type`: devices, people, faces, direction, confidence, "
        "brightness, or `text` for page events. Left and right are those of the picture"
    )
    is_snapshot: bool = Field(
        description="Only a picture for context. Do not show it as something noticed"
    )
    evidence_status: EvidenceState
    snapshot_url: str | None = Field(description="Works for 5 minutes")
    recording: RecordingPlace | None = Field(description="Null: not recorded then")
    can_review: bool
    review_status: ReviewState
    review_note: str | None
    reviewed_at: datetime | None


class Timeline(BaseModel):
    items: list[TimelineItem]
    is_live: bool = Field(description="More can come. Ask again every 5 seconds")
    server_now: datetime = Field(description="Send it as `changed_after` next time")


class IntegrityReview(BaseModel):
    status: Literal[ReviewState.CONFIRMED, ReviewState.DISMISSED]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
