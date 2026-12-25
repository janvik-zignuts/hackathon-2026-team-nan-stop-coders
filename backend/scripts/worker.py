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
from src.attempts import tasks as attempt_tasks

# Every domain that other tables link to is imported, so SQLAlchemy can resolve them
from src.auth import models as auth_models  # noqa: F401
from src.background_jobs import service
from src.background_jobs.constants import JOB_TIMEOUT, JobErrorCode
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.billing import tasks as billing_tasks
from src.campaigns import tasks as campaign_tasks
from src.campaigns.constants import SUGGEST_SETUP_JOB
from src.candidate_portal import models as candidate_portal_models  # noqa: F401
from src.candidates import tasks as candidate_tasks
from src.database import async_session_factory, engine
from src.direct_candidates import tasks as direct_candidate_tasks
from src.direct_candidates.constants import READ_RESUME_JOB
from src.email import client as email_client
from src.exceptions import ExternalServiceError
from src.gd_evaluations import constants as discussion_score_constants
from src.gd_evaluations import tasks as discussion_score_tasks
from src.interviews import tasks as interview_tasks
from src.interviews.constants import PREPARE_QUESTIONS_JOB
from src.livekit import client as livekit_client
from src.messages import tasks as message_tasks
from src.models import generate_id
from src.organisations import models as organisations_models  # noqa: F401
from src.questions import models as question_models  # noqa: F401
from src.recordings import constants as recording_constants
from src.recordings import tasks as recording_tasks
from src.reports import tasks as report_tasks
from src.reports.constants import RECOMMEND_JOB
from src.reviews import models as review_models  # noqa: F401
from src.rounds import tasks as round_tasks
from src.rounds.constants import (
    MATCH_ROUND_JOB,
    REWRITE_QUESTION_JOB,
    SUGGEST_ROUNDS_JOB,
    WRITE_ROUND_JOB,
)
from src.templates import models as template_models  # noqa: F401
from src.voice_interviews import tasks as voice_tasks
from src.voice_interviews.constants import EVALUATE_JOB

logger = logging.getLogger(__name__)

JOBS_AT_ONCE = 3
IDLE_SECONDS = 3
DATABASE_RETRY_SECONDS = 10
CLOSE_EXPIRED_SECONDS = 60

# One line per kind of job. Each module adds its own function from its tasks.py.
# See docs/backend/files-jobs-ai.md
HANDLERS: dict[str, Callable[[BackgroundJob], Awaitable[None]]] = {
    SUGGEST_SETUP_JOB: campaign_tasks.suggest_setup,
    SUGGEST_ROUNDS_JOB: round_tasks.suggest_rounds,
    WRITE_ROUND_JOB: round_tasks.write_round,
    REWRITE_QUESTION_JOB: round_tasks.rewrite_question,
    MATCH_ROUND_JOB: round_tasks.match_round_request,
    "match_resume": candidate_tasks.match_resume,
    "mark_attempt": attempt_tasks.mark_attempt,
    PREPARE_QUESTIONS_JOB: interview_tasks.prepare_resume_questions,
    RECOMMEND_JOB: report_tasks.recommend,
    "send_message": message_tasks.send_message,
    READ_RESUME_JOB: direct_candidate_tasks.read_resume,
    EVALUATE_JOB: voice_tasks.evaluate_interview,
    discussion_score_constants.EVALUATE_JOB: discussion_score_tasks.evaluate_discussion,
    recording_constants.STOP_JOB: recording_tasks.stop_recording,
    recording_constants.PROCESS_JOB: recording_tasks.process_recording,
    recording_constants.ANALYSE_JOB: recording_tasks.analyse_speakers,
}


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


# Run every minute, one after the other: end tests whose time is up and notice lost
# interviews, record expired credits, warn owners whose credits run low, take care of
# voice interviews that lost their agent or their candidate, and look after recordings
REGULAR_WORK: tuple[Callable[[], Awaitable[None]], ...] = (
    attempt_tasks.close_expired,
    billing_tasks.close_expired_packs,
    billing_tasks.warn_owners,
    voice_tasks.recover_stale_sessions,
    voice_tasks.mark_no_shows,
    recording_tasks.check_open_recordings,
    recording_tasks.delete_expired_recordings,
)


async def do_regular_work(stop: asyncio.Event) -> None:
    while not stop.is_set():
        for run in REGULAR_WORK:
            try:
                async with asyncio.timeout(JOB_TIMEOUT.total_seconds()):
                    await run()
            except Exception as exc:
                # Tried again in a minute. The message can hold candidate data
                logger.error(
                    "%s failed: %s\n%s",
                    run.__name__,
                    type(exc).__name__,
                    "".join(traceback.format_tb(exc.__traceback__)),
                )
        await wait(stop, CLOSE_EXPIRED_SECONDS)


async def main() -> None:
    stop = asyncio.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        # Windows has no signal handlers here; Ctrl+C then stops at once
        with contextlib.suppress(NotImplementedError):
            asyncio.get_running_loop().add_signal_handler(name, stop.set)

    worker = f"{socket.gethostname()[:60]}:{generate_id()[:8]}"
    logger.info("Worker %s started", worker)
    try:
        async with asyncio.TaskGroup() as group:
            for slot in range(JOBS_AT_ONCE):
                group.create_task(work(f"{worker}:{slot}", stop))
            group.create_task(do_regular_work(stop))
    finally:
        await ai_client.close()
        await email_client.close()
        await livekit_client.close()
        await engine.dispose()
        logger.info("Worker stopped")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
