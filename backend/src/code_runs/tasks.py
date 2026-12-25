"""Runs the code of candidates in a sandbox at E2B, one test after the other.

The right outputs never go to the sandbox: they are compared here.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from src.attempts.models import Attempt
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns.models import CampaignStep
from src.candidates.models import Application
from src.code_runs import service
from src.code_runs.constants import (
    COMPILE_SECONDS,
    EXTRA_SECONDS,
    FOLDER,
    INPUT_FILE,
    MAX_TOO_SLOW,
    MAX_TRIES,
    PROGRAMS,
    START_SECONDS,
    TestStatus,
)
from src.code_runs.models import CodeRun
from src.code_runs.utils import build_command, find_status, shorten
from src.database import async_session_factory
from src.e2b import client as e2b_client
from src.e2b.config import e2b_settings
from src.e2b.exceptions import E2BError
from src.projects.constants import CODE_KIT
from src.questions.constants import CodeLanguage


@dataclass
class Outcome:
    """Results are in the order of the tests. Empty when nothing could be compiled."""

    results: list[dict[str, Any]] = field(default_factory=list)
    compile_error: str = ""


def _build_result(
    status: TestStatus, output: str = "", error: str = ""
) -> dict[str, Any]:
    return {"status": status.value, "output": shorten(output), "error": shorten(error)}


async def run_tests(
    language: str, code: str, tests: Sequence[dict[str, Any]]
) -> Outcome:
    """Run the code once for each test. Raises `E2BError` when E2B does not work."""
    program = PROGRAMS[CodeLanguage(language)]
    lifetime = (
        START_SECONDS + COMPILE_SECONDS + len(tests) * (program.seconds + EXTRA_SECONDS)
    )
    template = CODE_KIT if e2b_settings.has_kits else None
    outcome = Outcome()
    async with e2b_client.open_sandbox(template, lifetime) as sandbox:
        await sandbox.write(f"{FOLDER}/{program.filename}", code)
        if program.compile_command:
            compiled = await sandbox.run(
                program.compile_command, folder=FOLDER, seconds=COMPILE_SECONDS
            )
            if compiled is None or compiled.exit_code != 0:
                message = compiled.stderr or compiled.stdout if compiled else ""
                outcome.compile_error = shorten(message) or "Compiling took too long."
                return outcome
        command = build_command(program)
        too_slow = 0
        for test in tests:
            if too_slow >= MAX_TOO_SLOW:
                outcome.results.append(_build_result(TestStatus.TOO_SLOW))
                continue
            # One input at a time, so the code never sees the other tests in advance
            await sandbox.write(f"{FOLDER}/{INPUT_FILE}", test["input"])
            answer = await sandbox.run(
                command, folder=FOLDER, seconds=program.seconds + EXTRA_SECONDS
            )
            if answer is None:
                result = _build_result(TestStatus.TOO_SLOW)
            else:
                status = find_status(answer.exit_code, answer.stdout, test["output"])
                result = _build_result(status, answer.stdout, answer.stderr)
            too_slow += result["status"] == TestStatus.TOO_SLOW
            outcome.results.append(result)
    return outcome


async def run_code(job: BackgroundJob) -> None:
    """Run the examples or the candidate's own input, while they wait."""
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(CodeRun, CampaignStep.content)
                .join(Attempt, Attempt.id == CodeRun.attempt_id)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .join(Application, Application.id == Attempt.application_id)
                .where(
                    CodeRun.id == job.subject_id,
                    CodeRun.question_id.is_(None),
                    CodeRun.finished_at.is_(None),
                    CodeRun.deleted_at.is_(None),
                    Attempt.deleted_at.is_(None),
                    Application.organisation_id == job.organisation_id,
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                )
            )
        ).one_or_none()
    if row is None:
        return
    run, content = row
    tests = service.list_tests(run, content)
    tries = 0
    while True:
        tries += 1
        try:
            outcome = await run_tests(run.language, run.code, tests)
        except E2BError as exc:
            if not exc.can_retry or tries >= MAX_TRIES:
                # The normal delay of a job is too long while someone waits. They can
                # run it again themselves
                raise JobFailedError(exc.code) from exc
        else:
            break

    async with async_session_factory() as session:
        saved = await session.scalar(
            select(CodeRun)
            .where(CodeRun.id == run.id, CodeRun.deleted_at.is_(None))
            .with_for_update()
        )
        if saved is None:
            return
        saved.results = outcome.results
        saved.compile_error = outcome.compile_error
        saved.finished_at = datetime.now(UTC)
        saved.mark_updated(None)
        await session.commit()
