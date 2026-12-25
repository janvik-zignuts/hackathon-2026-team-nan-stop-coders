"""Pictures of the camera checks. They run in the worker, never in the API."""

import logging
from datetime import UTC, datetime

from redis.exceptions import RedisError
from sqlalchemy import select

from proctor_worker.contract import EvidenceState, get_evidence_key
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.database import async_session_factory
from src.exceptions import AppError
from src.proctoring import service
from src.proctoring.constants import EVIDENCE_MIME_TYPE, SWEEP_BATCH
from src.proctoring.models import ProctoringEvent, ProctoringSession
from src.redis import client as redis_client
from src.storage import client as storage_client
from src.storage.exceptions import StorageError
from src.voice_interviews.constants import SessionStatus
from src.voice_interviews.models import VoiceSession

logger = logging.getLogger(__name__)


async def _set_evidence(
    event_id: str, status: EvidenceState, key: str | None = None
) -> None:
    async with async_session_factory() as session:
        event = await session.get(ProctoringEvent, event_id, with_for_update=True)
        if event is not None:
            event.evidence_status = status
            event.evidence_key = key
            event.mark_updated(None)
        await session.commit()


async def upload_evidence(job: BackgroundJob) -> None:
    """Move one picture from Redis to the storage. Doing it twice changes nothing."""
    event_id = job.subject_id
    async with async_session_factory() as session:
        event = await session.get(ProctoringEvent, event_id)
        if event is None or event.evidence_status != EvidenceState.PENDING:
            return
        is_removed = event.deleted_at is not None
        key = f"evidence/{event.organisation_id}/{event.session_id}/{event_id}.webp"
    if not redis_client.is_configured():
        return await _set_evidence(event_id, EvidenceState.LOST)
    redis = redis_client.get_redis()
    try:
        if is_removed:
            await redis.delete(get_evidence_key(event_id))
            return await _set_evidence(event_id, EvidenceState.DELETED)
        content: bytes | None = await redis.get(get_evidence_key(event_id))  # type: ignore[assignment]
        if content is None:
            logger.warning("The picture of event %s is gone", event_id)
            return await _set_evidence(event_id, EvidenceState.LOST)
        await storage_client.upload(key, content, EVIDENCE_MIME_TYPE)
    except (RedisError, OSError, StorageError) as exc:
        can_retry = not isinstance(exc, StorageError) or exc.can_retry
        if not can_retry or job.attempts >= job.max_attempts:
            await _set_evidence(event_id, EvidenceState.LOST)
        raise JobFailedError("evidence_not_uploaded", can_retry=can_retry) from exc
    await _set_evidence(event_id, EvidenceState.UPLOADED, key)
    try:
        await redis.delete(get_evidence_key(event_id))
    except (RedisError, OSError):
        # It ends by itself within an hour
        logger.warning("The picture of event %s stays in Redis for now", event_id)


async def delete_expired_evidence() -> None:
    """Delete pictures whose time is over, or whose candidate asked for it.

    Deleting a candidate's data sets `expires_at` to that moment.
    """
    async with async_session_factory() as session:
        rows = await session.execute(
            select(ProctoringEvent.id, ProctoringEvent.evidence_key)
            .where(
                ProctoringEvent.evidence_status == EvidenceState.UPLOADED,
                ProctoringEvent.expires_at < datetime.now(UTC),
            )
            .order_by(ProctoringEvent.expires_at)
            .limit(SWEEP_BATCH)
        )
        due = [(row[0], row[1]) for row in rows]
    for event_id, key in due:
        try:
            if key:
                await storage_client.delete(key)
        except StorageError as exc:
            logger.warning("Picture not deleted: %s", exc.code)
            continue
        await _set_evidence(event_id, EvidenceState.DELETED)


async def send_late_interviewers() -> None:
    """For a page that was closed during the scan. An open page asks by itself."""
    async with async_session_factory() as session:
        rows = await session.scalars(
            select(ProctoringSession.session_id)
            .join(VoiceSession, VoiceSession.id == ProctoringSession.session_id)
            .where(
                ProctoringSession.agent_sent_at.is_(None),
                ProctoringSession.scan_due_at < datetime.now(UTC),
                VoiceSession.status == SessionStatus.READY,
                VoiceSession.deleted_at.is_(None),
            )
            .order_by(ProctoringSession.scan_due_at)
            .limit(SWEEP_BATCH)
        )
        waiting = list(rows)
    for session_id in waiting:
        try:
            async with async_session_factory() as session:
                await service.send_interviewer(session, session_id)
        except AppError as exc:
            logger.warning("Interviewer not sent: %s", type(exc).__name__)
