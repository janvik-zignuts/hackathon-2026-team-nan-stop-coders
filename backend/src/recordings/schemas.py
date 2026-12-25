from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.recordings.constants import (
    ProcessingStatus,
    RecordingStatus,
    SkipReason,
    SpeakerAnalysisStatus,
)


class RecordingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    part: int = Field(description="A new part starts when an earlier one broke off")
    mode: Literal["audio", "video"]
    status: RecordingStatus
    processing_status: ProcessingStatus = Field(
        description="`ready` and `original` can be played"
    )
    speaker_analysis: SpeakerAnalysisStatus = Field(
        description="`unavailable` means that nobody looked for a second voice"
    )
    file_format: str
    duration_ms: int | None
    original_size: int | None
    size: int | None
    started_at: datetime | None
    ended_at: datetime | None
    error_code: str | None
    expires_at: datetime | None


class SkippedRecording(BaseModel):
    session_id: str
    reason: SkipReason
    at: datetime


class RecordingList(BaseModel):
    items: list[RecordingRead]
    skipped: list[SkippedRecording] = Field(
        description="Interviews without a recording, and why. The interview itself "
        "went on as usual"
    )


class PlaybackLink(BaseModel):
    url: str = Field(description="Private link that stops working after a few minutes")
    expires_at: datetime
    mime_type: str
