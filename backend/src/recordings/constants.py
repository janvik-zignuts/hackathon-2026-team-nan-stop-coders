from datetime import timedelta
from enum import StrEnum


class RecordingStatus(StrEnum):
    """Of the provider. Only its own report makes a recording complete."""

    STARTING = "starting"
    ACTIVE = "active"
    ENDING = "ending"
    COMPLETE = "complete"
    FAILED = "failed"
    # Nothing was recorded, for a known reason. `error_code` says which
    SKIPPED = "skipped"


class ProcessingStatus(StrEnum):
    WAITING = "waiting"
    READY = "ready"
    # The original is kept, because a smaller file could not be made
    ORIGINAL = "original"
    FAILED = "failed"
    DELETED = "deleted"
    SKIPPED = "skipped"


class SpeakerAnalysisStatus(StrEnum):
    # Switched off, or no provider. It is never simulated
    UNAVAILABLE = "unavailable"
    WAITING = "waiting"
    READY = "ready"
    FAILED = "failed"


OPEN_STATUSES = (
    RecordingStatus.STARTING,
    RecordingStatus.ACTIVE,
    RecordingStatus.ENDING,
)

PROCESS_JOB = "process_recording"
STOP_JOB = "stop_recording"
ANALYSE_JOB = "analyse_speakers"
RECORDING_SUBJECT = "interview_recording"

AUDIO_FORMAT = "ogg"
VIDEO_FORMAT = "mp4"
MIME_TYPES = {AUDIO_FORMAT: "audio/ogg", VIDEO_FORMAT: "video/mp4"}
# Inside the job timeout of five minutes, so that the job can still save the result
FFMPEG_TIMEOUT = timedelta(minutes=4)
# Without news from the provider for this long, the worker asks for the state
STATE_CHECK_AFTER = timedelta(minutes=2)
SWEEP_BATCH = 50

# A second voice counts only when it speaks this long in total, at least this often
MIN_OTHER_SPEAKER_SECONDS = 4.0
MIN_OTHER_SPEAKER_TIMES = 2
MIN_SPEAKER_CONFIDENCE = 0.6
# Transcript times and recording times never match exactly
TURN_MARGIN_SECONDS = 0.4


class RecordingErrorCode(StrEnum):
    START_FAILED = "start_failed"
    PROVIDER_FAILED = "provider_failed"
    LIMIT_REACHED = "provider_limit_reached"
    NO_FILE = "no_file"
    COMPRESSION_FAILED = "compression_failed"
    FFMPEG_MISSING = "ffmpeg_missing"


class SkipReason(StrEnum):
    # The invitation was made without a recording. Only older interviews
    TURNED_OFF = "turned_off"
    # The candidate agreed to an interview without one. Only older interviews
    NO_CONSENT = "no_consent"
    # Recording is switched off on this server, or has no storage
    DISABLED = "disabled"
    # The provider already records as many calls as the plan allows
    TOO_MANY = "too_many_recordings"


class AuditAction(StrEnum):
    PLAYED = "application.recording_opened"


class RecordingMessage:
    LISTED = "Recordings fetched successfully."
    LINK = "The link works for a few minutes."
    WEBHOOK_HANDLED = "Received."
    NOT_READY = "This recording is not ready yet."
