"""Background worker: runs slow work, such as AI calls, outside the API.

Run with: python -m scripts.worker

It takes jobs from the background_job table, so no Redis or Celery is needed. Several
workers can run at the same time. Stop it with Ctrl+C: it finishes its current jobs.
"""

import asyncio
import contextlib
import logging
import signal
import socket
import traceback
from collections.abc import Awaitable, Callable

from sqlalchemy.exc import SQLAlchemyError

from src.ai import client as ai_client

# Every domain that other tables link to is imported, so SQLAlchemy can resolve them
from src.auth import models as auth_models  # noqa: F401
from src.background_jobs import service
from src.background_jobs.constants import JOB_TIMEOUT, JobErrorCode
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.database import async_session_factory, engine
from src.exceptions import ExternalServiceError
from src.models import generate_id
from src.organisations import models as organisations_models  # noqa: F401

logger = logging.getLogger(__name__)

JOBS_AT_ONCE = 3
IDLE_SECONDS = 3
DATABASE_RETRY_SECONDS = 10

# One line per kind of job. Each module adds its own function from its tasks.py.
# See docs/backend/files-jobs-ai.md
HANDLERS: dict[str, Callable[[BackgroundJob], Awaitable[None]]] = {}


async def run_job(job: BackgroundJob) -> None:
    """Run one job and save how it ended."""
    try:
        async with asyncio.timeout(JOB_TIMEOUT.total_seconds()):
            await HANDLERS[job.kind](job)
    except (ExternalServiceError, JobFailedError) as exc:
        code, can_retry = exc.code, exc.can_retry
    except TimeoutError:
        code, can_retry = JobErrorCode.TIMEOUT, True
    except Exception as exc:
        code, can_retry = JobErrorCode.UNEXPECTED, True
        # Where it failed, without the message, which can hold candidate data
        logger.error(
            "Job %s: %s\n%s",
            job.id,
            type(exc).__name__,
            "".join(traceback.format_tb(exc.__traceback__)),
        )
    else:
        async with async_session_factory() as session:
            await service.finish_job(session, job)
        logger.info("Job %s (%s) done", job.id, job.kind)
        return

    async with async_session_factory() as session:
        await service.fail_job(session, job, code=code, can_retry=can_retry)
    logger.warning(
        "Job %s (%s) try %s failed: %s", job.id, job.kind, job.attempts, code
    )


async def wait(stop: asyncio.Event, seconds: float) -> None:
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(stop.wait(), seconds)


async def work(worker: str, stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            async with async_session_factory() as session:
                job = await service.claim_job(session, kinds=HANDLERS, worker=worker)
            if job is None:
                await wait(stop, IDLE_SECONDS)
            else:
                await run_job(job)
        except (SQLAlchemyError, OSError) as exc:
            # The job stays with this worker until its lease ends, then runs again
            logger.error("Database problem: %s", type(exc).__name__)
            await wait(stop, DATABASE_RETRY_SECONDS)


async def main() -> None:
    stop = asyncio.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        # Windows has no signal handlers here; Ctrl+C then stops at once
        with contextlib.suppress(NotImplementedError):
            asyncio.get_running_loop().add_signal_handler(name, stop.set)

    if not HANDLERS:
        logger.warning("No kinds of job are registered yet, so nothing will run")
    worker = f"{socket.gethostname()[:60]}:{generate_id()[:8]}"
    logger.info("Worker %s started", worker)
    try:
        async with asyncio.TaskGroup() as group:
            for slot in range(JOBS_AT_ONCE):
                group.create_task(work(f"{worker}:{slot}", stop))
    finally:
        await ai_client.close()
        await engine.dispose()
        logger.info("Worker stopped")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
