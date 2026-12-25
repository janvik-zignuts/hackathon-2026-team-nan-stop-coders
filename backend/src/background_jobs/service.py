from collections.abc import Collection
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.service import AuthContext
from src.background_jobs.constants import (
    LEASE_DURATION,
    MAX_ATTEMPTS,
    RETRY_DELAY,
    JobErrorCode,
    JobStatus,
)
from src.background_jobs.models import BackgroundJob
from src.exceptions import NotFoundError
from src.models import generate_id

# For the APIs


async def add_job(
    session: AsyncSession,
    *,
    kind: str,
    subject_type: str,
    subject_id: str,
    organisation_id: str,
    actor_id: str | None,
    payload: dict[str, Any] | None = None,
) -> BackgroundJob:
    """Add a job to the caller's transaction, so both are saved or neither is.

    If the same work is already waiting or running, that job is returned instead, so a
    double click does not pay for the AI twice. Check permission before calling this.
    """
    key = f"{kind}:{subject_id}"
    job = BackgroundJob(
        id=generate_id(),
        organisation_id=organisation_id,
        kind=kind,
        subject_type=subject_type,
        subject_id=subject_id,
        status=JobStatus.QUEUED,
        max_attempts=MAX_ATTEMPTS,
        idempotency_key=key,
        payload=payload or {},
    )
    job.mark_created(actor_id)
    try:
        async with session.begin_nested():
            session.add(job)
    except IntegrityError:
        # Any status, because the other job may have finished in the meantime
        existing = await session.scalar(
            select(BackgroundJob)
            .where(
                BackgroundJob.idempotency_key == key,
                BackgroundJob.organisation_id == organisation_id,
                BackgroundJob.deleted_at.is_(None),
            )
            .order_by(BackgroundJob.created_at.desc())
            .limit(1)
        )
        if existing is None:
            raise
        return existing
    return job


async def get_job(
    session: AsyncSession, context: AuthContext, job_id: str
) -> BackgroundJob:
    job = await session.scalar(
        select(BackgroundJob).where(
            BackgroundJob.id == job_id,
            BackgroundJob.organisation_id == context.organisation_id,
            BackgroundJob.deleted_at.is_(None),
        )
    )
    if job is None:
        raise NotFoundError
    return job


# For the worker. No person is logged in, so updated_by is empty


async def claim_job(
    session: AsyncSession, *, kinds: Collection[str], worker: str
) -> BackgroundJob | None:
    """Take the next job for this worker, or return None. Commits."""
    now = datetime.now(UTC)
    lease_ended = and_(
        BackgroundJob.status == JobStatus.RUNNING,
        BackgroundJob.lease_expires_at < now,
    )
    await session.execute(
        update(BackgroundJob)
        .where(lease_ended, BackgroundJob.attempts >= BackgroundJob.max_attempts)
        .values(
            status=JobStatus.FAILED,
            error_code=JobErrorCode.WORKER_STOPPED,
            finished_at=now,
            locked_by=None,
            lease_expires_at=None,
            updated_by=None,
        )
        .execution_options(synchronize_session=False)
    )
    job = await session.scalar(
        select(BackgroundJob)
        .where(
            BackgroundJob.kind.in_(kinds),
            BackgroundJob.deleted_at.is_(None),
            or_(
                and_(
                    BackgroundJob.status == JobStatus.QUEUED,
                    BackgroundJob.run_after <= now,
                ),
                and_(lease_ended, BackgroundJob.attempts < BackgroundJob.max_attempts),
            ),
        )
        .order_by(BackgroundJob.run_after)
        .limit(1)
        # Two workers never get the same job, and neither waits for the other
        .with_for_update(skip_locked=True)
    )
    if job is not None:
        job.status = JobStatus.RUNNING
        job.attempts += 1
        job.started_at = now
        job.locked_by = worker
        job.lease_expires_at = now + LEASE_DURATION
        job.mark_updated(None)
    await session.commit()
    return job


async def finish_job(session: AsyncSession, job: BackgroundJob) -> None:
    await _release(
        session,
        job,
        status=JobStatus.DONE,
        error_code="",
        finished_at=datetime.now(UTC),
    )


async def fail_job(
    session: AsyncSession,
    job: BackgroundJob,
    *,
    code: str,
    can_retry: bool,
    retry_after: timedelta | None = None,
) -> None:
    """Queue another try after a delay, or record the final failure."""
    now = datetime.now(UTC)
    if retry_after is not None:
        # The provider asked to wait, so this try does not count
        await _release(
            session,
            job,
            status=JobStatus.QUEUED,
            error_code=code,
            run_after=now + retry_after,
            attempts=job.attempts - 1,
        )
    elif can_retry and job.attempts < job.max_attempts:
        delay = RETRY_DELAY * 2 ** (job.attempts - 1)
        await _release(
            session,
            job,
            status=JobStatus.QUEUED,
            error_code=code,
            run_after=now + delay,
        )
    else:
        await _release(
            session, job, status=JobStatus.FAILED, error_code=code, finished_at=now
        )


async def _release(session: AsyncSession, job: BackgroundJob, **values: Any) -> None:
    await session.execute(
        update(BackgroundJob)
        .where(
            BackgroundJob.id == job.id,
            # Changes nothing if another worker has taken the job over
            BackgroundJob.status == JobStatus.RUNNING,
            BackgroundJob.locked_by == job.locked_by,
            BackgroundJob.attempts == job.attempts,
        )
        .values(locked_by=None, lease_expires_at=None, updated_by=None, **values)
        .execution_options(synchronize_session=False)
    )
    await session.commit()
