import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.background_jobs.service import add_job
from src.candidates import service as candidate_service
from src.exceptions import AppError, NotFoundError
from src.livekit import client as livekit_client
from src.livekit.constants import EgressState
from src.livekit.exceptions import LiveKitLimitError
from src.livekit.schemas import EgressReport, S3Target
from src.models import generate_id
from src.organisations.models import OrganisationSettings
from src.recordings.config import recording_settings
from src.recordings.constants import (
    AUDIO_FORMAT,
    MIME_TYPES,
    OPEN_STATUSES,
    PROCESS_JOB,
    RECORDING_SUBJECT,
    STOP_JOB,
    VIDEO_FORMAT,
    AuditAction,
    ProcessingStatus,
    RecordingErrorCode,
    RecordingStatus,
    SkipReason,
)
from src.recordings.exceptions import RecordingNotReadyError
from src.recordings.models import InterviewRecording
from src.recordings.schemas import (
    PlaybackLink,
    RecordingList,
    RecordingRead,
    SkippedRecording,
)
from src.storage import client as storage_client
from src.storage.config import storage_settings
from src.storage.constants import LINK_LIFETIME
from src.voice_interviews.constants import RecordingMode, SessionStatus
from src.voice_interviews.models import InterviewInvitation, VoiceSession

logger = logging.getLogger(__name__)

_ORDER = {
    RecordingStatus.STARTING: 0,
    RecordingStatus.ACTIVE: 1,
    RecordingStatus.ENDING: 2,
    RecordingStatus.COMPLETE: 3,
    RecordingStatus.FAILED: 3,
    RecordingStatus.SKIPPED: 3,
}
# After this many parts, recording stays off for the rest of the interview
MAX_PARTS = 3
# A recording that broke off this early holds nothing of the interview
MIN_RECORDED = timedelta(seconds=10)


def is_available() -> bool:
    return recording_settings.RECORDING_ENABLED and storage_settings.is_configured


async def read_state(session: AsyncSession, session_id: str) -> str:
    """`off`, or the status of the newest part."""
    status = await session.scalar(
        select(InterviewRecording.status)
        .where(
            InterviewRecording.session_id == session_id,
            InterviewRecording.status != RecordingStatus.SKIPPED,
            InterviewRecording.deleted_at.is_(None),
        )
        .order_by(InterviewRecording.part.desc())
        .limit(1)
    )
    return status or "off"


async def _load_parts(
    session: AsyncSession, session_id: str
) -> Sequence[InterviewRecording]:
    rows = await session.scalars(
        select(InterviewRecording)
        .where(InterviewRecording.session_id == session_id)
        .execution_options(populate_existing=True)
    )
    return rows.all()


def _holds_something(part: InterviewRecording) -> bool:
    if part.status != RecordingStatus.FAILED:
        return part.status in (
            RecordingStatus.ACTIVE,
            RecordingStatus.ENDING,
            RecordingStatus.COMPLETE,
        )
    if part.started_at is None:
        return False
    return part.ended_at is None or part.ended_at - part.started_at >= MIN_RECORDED


def _is_failed_start(part: InterviewRecording) -> bool:
    if part.status == RecordingStatus.SKIPPED:
        return part.error_code in (SkipReason.TOO_MANY, SkipReason.DISABLED)
    return part.status == RecordingStatus.FAILED and not _holds_something(part)


async def has_recorded(session: AsyncSession, session_id: str) -> bool:
    """Whether a part of this interview is recorded, or its recording is starting."""
    return any(
        part.status == RecordingStatus.STARTING or _holds_something(part)
        for part in await _load_parts(session, session_id)
    )


async def count_failed_starts(session: AsyncSession, session_id: str) -> int:
    """How often the recording of this interview could not start."""
    return sum(
        _is_failed_start(part) for part in await _load_parts(session, session_id)
    )


async def start(session: AsyncSession, voice: VoiceSession) -> str:
    """Start to record a live interview, or return the state of the running recording.

    The candidate agreed before the session was created, so its mode is the consent.
    Commits, and calls LiveKit with no transaction open.
    """
    # Copied first, because the commit below ends the transaction
    session_id, room, mode = voice.id, voice.room, voice.recording_mode
    if voice.status != SessionStatus.LIVE:
        return "off"
    if mode == RecordingMode.OFF or not is_available():
        await _note_skipped(session, voice)
        return "off"
    # A start that failed does not count: the interview waits until one works
    parts = [
        part
        for part in await _load_parts(session, session_id)
        if part.status != RecordingStatus.SKIPPED
    ]
    if sum(not _is_failed_start(part) for part in parts) >= MAX_PARTS:
        return await read_state(session, session_id)

    is_video = mode == RecordingMode.VIDEO
    file_format = VIDEO_FORMAT if is_video else AUDIO_FORMAT
    recording_id = generate_id()
    recording = InterviewRecording(
        id=recording_id,
        session_id=session_id,
        part=max((part.part for part in parts), default=0) + 1,
        mode=mode,
        status=RecordingStatus.STARTING,
        processing_status=ProcessingStatus.WAITING,
        original_key=(
            f"organisations/{voice.organisation_id}/interviews/{session_id}/"
            f"{recording_id}.original.{file_format}"
        ),
        file_format=file_format,
    )
    recording.mark_created(None)
    key = recording.original_key
    session.add(recording)
    try:
        await session.commit()
    except IntegrityError:
        # Another request is already recording
        await session.rollback()
        return await read_state(session, session_id)

    try:
        report = await livekit_client.start_recording(
            room,
            key=key,
            is_video=is_video,
            video_height=recording_settings.RECORDING_VIDEO_HEIGHT,
            video_kbps=recording_settings.RECORDING_VIDEO_KBPS,
            target=S3Target(
                endpoint=storage_settings.B2_ENDPOINT,
                region=storage_settings.B2_REGION,
                bucket=storage_settings.B2_BUCKET,
                access_key=storage_settings.B2_KEY_ID,
                secret=storage_settings.B2_APPLICATION_KEY.get_secret_value(),
            ),
        )
    except LiveKitLimitError:
        logger.warning("Recording skipped: too many at the same time")
        saved = await _lock(session, InterviewRecording.id == recording_id)
        if saved is not None and saved.provider_id is None:
            saved.status = RecordingStatus.SKIPPED
            saved.processing_status = ProcessingStatus.SKIPPED
            saved.error_code = SkipReason.TOO_MANY
            saved.mark_updated(None)
        await session.commit()
        return "off"
    except AppError as exc:
        logger.error("Recording not started: %s", type(exc).__name__)
        saved = await _lock(session, InterviewRecording.id == recording_id)
        if saved is not None and saved.provider_id is None:
            fail_recording(
                saved,
                RecordingErrorCode.START_FAILED,
                await find_retention_days(session, session_id),
            )
        await session.commit()
        return RecordingStatus.FAILED
    saved = await _lock(session, InterviewRecording.id == recording_id)
    if saved is None:
        raise NotFoundError
    # A webhook can be faster than this answer
    saved.provider_id = report.provider_id
    saved.mark_updated(None)
    await _apply(session, saved, report)
    status = saved.status
    await session.commit()
    return status


async def _note_skipped(session: AsyncSession, voice: VoiceSession) -> None:
    """Tell the hiring team once why there is nothing to play. Commits."""
    known = await session.scalar(
        select(InterviewRecording.id)
        .where(InterviewRecording.session_id == voice.id)
        .limit(1)
    )
    if known is not None:
        return
    wanted = await session.scalar(
        select(InterviewInvitation.recording_mode).where(
            InterviewInvitation.id == voice.invitation_id
        )
    )
    if wanted == RecordingMode.OFF:
        reason = SkipReason.TURNED_OFF
    elif not is_available():
        reason = SkipReason.DISABLED
    else:
        reason = SkipReason.NO_CONSENT
    recording_id = generate_id()
    note = InterviewRecording(
        id=recording_id,
        session_id=voice.id,
        part=1,
        mode=RecordingMode.OFF,
        status=RecordingStatus.SKIPPED,
        processing_status=ProcessingStatus.SKIPPED,
        # There is no file. The column is unique and never empty
        original_key=f"skipped/{recording_id}",
        file_format="",
        error_code=reason,
    )
    note.mark_created(None)
    session.add(note)
    await session.commit()


async def _lock(session: AsyncSession, where) -> InterviewRecording | None:
    return await session.scalar(
        select(InterviewRecording)
        .where(where, InterviewRecording.deleted_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def fail_recording(recording: InterviewRecording, code: str, days: int) -> None:
    recording.status = RecordingStatus.FAILED
    recording.processing_status = ProcessingStatus.FAILED
    recording.error_code = code
    # A part of the file can exist, so the worker has to delete it one day
    recording.expires_at = recording.expires_at or _retention_end(days)
    recording.mark_updated(None)


async def find_retention_days(session: AsyncSession, session_id: str) -> int:
    """What the organisation chose, or the standard of this server."""
    chosen = await session.scalar(
        select(OrganisationSettings.recording_retention_days)
        .join(
            VoiceSession,
            VoiceSession.organisation_id == OrganisationSettings.organisation_id,
        )
        .where(VoiceSession.id == session_id, OrganisationSettings.deleted_at.is_(None))
    )
    return chosen or recording_settings.RECORDING_RETENTION_DAYS


def _retention_end(days: int) -> datetime:
    return datetime.now(UTC) + timedelta(days=days)


async def apply_report(session: AsyncSession, report: EgressReport) -> None:
    """Save what LiveKit says. The same report twice, or a late one, changes nothing."""
    recording_id = await session.scalar(
        select(InterviewRecording.id)
        .join(VoiceSession, VoiceSession.id == InterviewRecording.session_id)
        .where(
            or_(
                InterviewRecording.provider_id == report.provider_id,
                and_(
                    InterviewRecording.provider_id.is_(None),
                    InterviewRecording.status == RecordingStatus.STARTING,
                    VoiceSession.room == report.room,
                ),
                # The start took too long for us, and LiveKit recorded all the same
                and_(
                    InterviewRecording.error_code == RecordingErrorCode.START_FAILED,
                    InterviewRecording.original_key == report.key,
                ),
            ),
            InterviewRecording.deleted_at.is_(None),
        )
        .limit(1)
    )
    if recording_id is None:
        # Of another environment that uses the same LiveKit project
        return
    recording = await _lock(session, InterviewRecording.id == recording_id)
    if recording is not None:
        recording.provider_id = recording.provider_id or report.provider_id
        await _apply(session, recording, report)
    await session.commit()


async def _apply(
    session: AsyncSession, recording: InterviewRecording, report: EgressReport
) -> None:
    has_file = bool(report.key and report.size)
    status = {
        EgressState.STARTING: RecordingStatus.STARTING,
        EgressState.ACTIVE: RecordingStatus.ACTIVE,
        EgressState.ENDING: RecordingStatus.ENDING,
        EgressState.COMPLETE: RecordingStatus.COMPLETE,
        # A recording that was cut off is still a recording
        EgressState.LIMIT_REACHED: RecordingStatus.COMPLETE,
        EgressState.FAILED: RecordingStatus.FAILED,
    }[report.state]
    if status == RecordingStatus.COMPLETE and not has_file:
        status = RecordingStatus.FAILED
    is_late_start = (
        recording.error_code == RecordingErrorCode.START_FAILED
        and status == RecordingStatus.COMPLETE
    )
    if is_late_start:
        recording.error_code = None
        recording.processing_status = ProcessingStatus.WAITING
        recording.expires_at = None
    elif _ORDER[status] <= _ORDER[RecordingStatus(recording.status)]:
        return
    recording.started_at = report.started_at or recording.started_at
    recording.ended_at = report.ended_at or recording.ended_at
    if status == RecordingStatus.FAILED:
        is_empty = report.state == EgressState.COMPLETE
        fail_recording(
            recording,
            RecordingErrorCode.NO_FILE
            if is_empty
            else RecordingErrorCode.PROVIDER_FAILED,
            await find_retention_days(session, recording.session_id),
        )
        return
    recording.status = status
    recording.mark_updated(None)
    if status != RecordingStatus.COMPLETE:
        return
    if report.state == EgressState.LIMIT_REACHED:
        recording.error_code = RecordingErrorCode.LIMIT_REACHED
    recording.duration_ms = report.duration_ms
    recording.original_size = report.size
    is_removed = await session.scalar(
        select(VoiceSession.deleted_at.is_not(None)).where(
            VoiceSession.id == recording.session_id
        )
    )
    if is_removed:
        # The candidate's data was deleted during the call, so the file goes too
        recording.expires_at = datetime.now(UTC)
        return
    recording.expires_at = _retention_end(
        await find_retention_days(session, recording.session_id)
    )
    await _add_job(session, PROCESS_JOB, recording)


async def _add_job(
    session: AsyncSession, kind: str, recording: InterviewRecording
) -> None:
    organisation_id = await session.scalar(
        select(VoiceSession.organisation_id).where(
            VoiceSession.id == recording.session_id
        )
    )
    if organisation_id is None:
        raise NotFoundError
    await add_job(
        session,
        kind=kind,
        subject_type=RECORDING_SUBJECT,
        subject_id=recording.id,
        organisation_id=organisation_id,
        actor_id=None,
    )


async def request_stop(session: AsyncSession, session_id: str) -> None:
    """Let the worker stop a running recording. The caller commits."""
    running = await session.scalars(
        select(InterviewRecording).where(
            InterviewRecording.session_id == session_id,
            InterviewRecording.status.in_(OPEN_STATUSES),
            InterviewRecording.deleted_at.is_(None),
        )
    )
    for recording in running.all():
        await _add_job(session, STOP_JOB, recording)


async def handle_webhook(
    session: AsyncSession, body: bytes, authorization: str
) -> None:
    event = livekit_client.read_webhook(body, authorization)
    if event.egress is not None:
        await apply_report(session, event.egress)


# For the hiring team


async def list_recordings(
    session: AsyncSession, context: AuthContext, application_id: str
) -> RecordingList:
    await candidate_service.get_application(session, context, application_id)
    rows = await session.scalars(
        select(InterviewRecording)
        .join(VoiceSession, VoiceSession.id == InterviewRecording.session_id)
        .where(
            VoiceSession.application_id == application_id,
            VoiceSession.organisation_id == context.organisation_id,
            VoiceSession.deleted_at.is_(None),
            InterviewRecording.deleted_at.is_(None),
        )
        .order_by(InterviewRecording.created_at)
    )
    return _read_list(rows.all())


def _read_list(rows: Sequence[InterviewRecording]) -> RecordingList:
    return RecordingList(
        items=[
            RecordingRead.model_validate(row)
            for row in rows
            if row.status != RecordingStatus.SKIPPED
        ],
        skipped=[
            SkippedRecording(
                session_id=row.session_id,
                reason=SkipReason(row.error_code or ""),
                at=row.created_at,
            )
            for row in rows
            if row.status == RecordingStatus.SKIPPED
        ],
    )


@dataclass(frozen=True)
class SessionRecordings:
    listed: RecordingList
    # In which a moment of the interview can be found
    playable: list[InterviewRecording]


async def list_parts(session: AsyncSession, session_id: str) -> SessionRecordings:
    """Of one interview. The caller has checked who may see it."""
    rows = (
        await session.scalars(
            select(InterviewRecording)
            .where(
                InterviewRecording.session_id == session_id,
                InterviewRecording.deleted_at.is_(None),
            )
            .order_by(InterviewRecording.part)
        )
    ).all()
    return SessionRecordings(
        listed=_read_list(rows),
        playable=[row for row in rows if row.storage_key is not None],
    )


async def create_playback_link(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    recording_id: str,
) -> PlaybackLink:
    """A short-lived private link. Every opening is written to the audit log."""
    await candidate_service.get_application(session, context, application_id)
    recording = await session.scalar(
        select(InterviewRecording)
        .join(VoiceSession, VoiceSession.id == InterviewRecording.session_id)
        .where(
            InterviewRecording.id == recording_id,
            InterviewRecording.deleted_at.is_(None),
            VoiceSession.application_id == application_id,
            VoiceSession.organisation_id == context.organisation_id,
        )
    )
    if recording is None:
        raise NotFoundError
    if recording.storage_key is None:
        raise RecordingNotReadyError
    key, mime_type = recording.storage_key, MIME_TYPES[recording.file_format]
    audit_service.record_event(
        session,
        action=AuditAction.PLAYED,
        entity_type="application",
        entity_id=application_id,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"recording_id": recording_id},
    )
    await session.commit()
    expires_at = datetime.now(UTC) + LINK_LIFETIME
    url = await storage_client.create_media_link(key, mime_type=mime_type)
    return PlaybackLink(url=url, expires_at=expires_at, mime_type=mime_type)
