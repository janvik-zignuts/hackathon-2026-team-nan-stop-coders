import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.background_jobs.service import add_job
from src.candidates import service as candidate_service
from src.exceptions import AppError, NotFoundError
from src.livekit import client as livekit_client
from src.livekit.constants import EgressState
from src.livekit.schemas import EgressReport, S3Target
from src.models import generate_id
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
)
from src.recordings.exceptions import RecordingNotReadyError
from src.recordings.models import InterviewRecording
from src.recordings.schemas import PlaybackLink, RecordingList, RecordingRead
from src.storage import client as storage_client
from src.storage.config import storage_settings
from src.storage.constants import LINK_LIFETIME
from src.voice_interviews.constants import RecordingMode, SessionStatus
from src.voice_interviews.models import VoiceSession

logger = logging.getLogger(__name__)

_ORDER = {
    RecordingStatus.STARTING: 0,
    RecordingStatus.ACTIVE: 1,
    RecordingStatus.ENDING: 2,
    RecordingStatus.COMPLETE: 3,
    RecordingStatus.FAILED: 3,
}
# After this many parts, recording stays off for the rest of the interview
MAX_PARTS = 3


def is_available() -> bool:
    return recording_settings.RECORDING_ENABLED and storage_settings.is_configured


async def read_state(session: AsyncSession, session_id: str) -> str:
    """`off`, or the status of the newest part."""
    status = await session.scalar(
        select(InterviewRecording.status)
        .where(
            InterviewRecording.session_id == session_id,
            InterviewRecording.deleted_at.is_(None),
        )
        .order_by(InterviewRecording.part.desc())
        .limit(1)
    )
    return status or "off"


async def start(session: AsyncSession, voice: VoiceSession) -> str:
    """Start to record a live interview, or return the state of the running recording.

    The candidate agreed before the session was created, so its mode is the consent.
    Commits, and calls LiveKit with no transaction open.
    """
    # Copied first, because the commit below ends the transaction
    session_id, room, mode = voice.id, voice.room, voice.recording_mode
    if (
        mode == RecordingMode.OFF
        or voice.status != SessionStatus.LIVE
        or not is_available()
    ):
        return "off"
    parts = await session.scalar(
        select(func.count())
        .select_from(InterviewRecording)
        .where(InterviewRecording.session_id == session_id)
    )
    if (parts or 0) >= MAX_PARTS:
        return await read_state(session, session_id)

    is_video = mode == RecordingMode.VIDEO
    file_format = VIDEO_FORMAT if is_video else AUDIO_FORMAT
    recording_id = generate_id()
    recording = InterviewRecording(
        id=recording_id,
        session_id=session_id,
        part=(parts or 0) + 1,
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
    except AppError as exc:
        logger.error("Recording not started: %s", type(exc).__name__)
        saved = await _lock(session, InterviewRecording.id == recording_id)
        if saved is not None and saved.provider_id is None:
            fail_recording(saved, RecordingErrorCode.START_FAILED)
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


async def _lock(session: AsyncSession, where) -> InterviewRecording | None:
    return await session.scalar(
        select(InterviewRecording)
        .where(where, InterviewRecording.deleted_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def fail_recording(recording: InterviewRecording, code: str) -> None:
    recording.status = RecordingStatus.FAILED
    recording.processing_status = ProcessingStatus.FAILED
    recording.error_code = code
    # A part of the file can exist, so the worker has to delete it one day
    recording.expires_at = recording.expires_at or _retention_end()
    recording.mark_updated(None)


def _retention_end() -> datetime:
    return datetime.now(UTC) + timedelta(
        days=recording_settings.RECORDING_RETENTION_DAYS
    )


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
    recording.expires_at = _retention_end()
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
    return RecordingList(items=[RecordingRead.model_validate(row) for row in rows])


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
