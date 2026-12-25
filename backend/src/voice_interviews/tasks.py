import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, or_, select, update

from src.attempts.models import Attempt
from src.database import async_session_factory
from src.exceptions import AppError
from src.interviews.constants import DEFAULT_RECORDING_DAYS
from src.livekit import client as livekit_client
from src.organisations.models import OrganisationSettings
from src.storage import client as storage_client
from src.voice_interviews import service
from src.voice_interviews.constants import (
    ENDED_STATUSES,
    RECORDINGS_BATCH,
    RecordingStatus,
)
from src.voice_interviews.models import Interview

logger = logging.getLogger(__name__)


# After this time a call without an end was lost, and its recording has stopped
LONGEST_CALL = timedelta(hours=3)


async def finish_recordings() -> None:
    """Save the result of recordings soon after the call: LiveKit forgets them later."""
    has_ended = or_(
        Interview.status.in_(ENDED_STATUSES),
        Interview.created_at < datetime.now(UTC) - LONGEST_CALL,
    )
    is_open = and_(
        Interview.recording_status == RecordingStatus.RECORDING,
        Interview.deleted_at.is_(None),
        has_ended,
    )
    async with async_session_factory() as session:
        # The API stopped before LiveKit answered
        await session.execute(
            update(Interview)
            .where(is_open, Interview.recording_id.is_(None))
            .values(recording_status=RecordingStatus.FAILED)
            .execution_options(synchronize_session=False)
        )
        await session.commit()
        interview_ids = await session.scalars(
            select(Interview.id)
            .where(is_open)
            .order_by(Interview.created_at)
            .limit(RECORDINGS_BATCH)
        )
        for interview_id in interview_ids.all():
            await service.refresh_recording(session, interview_id)


async def remove_recordings() -> None:
    """Delete recordings whose time is over, or that nobody may keep any more."""
    now = datetime.now(UTC)
    async with async_session_factory() as session:
        rows = (
            await session.execute(
                select(Interview.id, Interview.recording_id, Interview.recording_key)
                .outerjoin(Attempt, Attempt.id == Interview.attempt_id)
                .outerjoin(
                    OrganisationSettings,
                    and_(
                        OrganisationSettings.organisation_id
                        == Interview.organisation_id,
                        OrganisationSettings.deleted_at.is_(None),
                    ),
                )
                .where(
                    Interview.recording_key.is_not(None),
                    or_(
                        # The candidate's data was deleted
                        Interview.deleted_at.is_not(None),
                        # They changed their answer to no
                        Attempt.recording_allowed.is_(False),
                        Interview.created_at
                        < now
                        - func.make_interval(
                            0,
                            0,
                            0,
                            func.coalesce(
                                OrganisationSettings.retention_days,
                                DEFAULT_RECORDING_DAYS,
                            ),
                        ),
                    ),
                )
                .order_by(Interview.created_at)
                .limit(RECORDINGS_BATCH)
            )
        ).all()
    for interview_id, recording_id, key in rows:
        try:
            await _remove(interview_id, recording_id, key)
        except AppError as exc:
            # Tried again in a minute
            logger.warning(
                "Recording of %s stays: %s", interview_id, type(exc).__name__
            )


async def _remove(interview_id: str, recording_id: str | None, key: str) -> None:
    if recording_id is not None:
        state = await livekit_client.read_recording(recording_id)
        if state is not None and state.is_running:
            # The file arrives in storage only after this, so it is deleted next time
            await livekit_client.stop_recording(recording_id)
            return
    await storage_client.delete(key)
    async with async_session_factory() as session:
        await session.execute(
            update(Interview)
            .where(Interview.id == interview_id)
            .values(recording_status=RecordingStatus.REMOVED, recording_key=None)
        )
        await session.commit()
