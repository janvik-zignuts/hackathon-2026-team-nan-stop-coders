from collections.abc import Collection, Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts import service as attempt_service
from src.attempts.exceptions import InvalidFieldError
from src.background_jobs import service as job_service
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.candidate_portal.dependencies import CandidateContext
from src.code_runs.constants import (
    GIVE_UP_AFTER,
    MAX_RUNS_PER_ATTEMPT,
    RUN_CODE_JOB,
    CodeRunMessage,
    RunStatus,
    TestStatus,
)
from src.code_runs.exceptions import (
    RunNotAvailableError,
    TooManyRunsError,
    WaitForRunError,
)
from src.code_runs.models import CodeRun
from src.code_runs.schemas import (
    CodeResult,
    HiddenTestResult,
    RunRead,
    RunRequest,
    RunResult,
)
from src.code_runs.utils import can_run
from src.exceptions import NotFoundError
from src.models import generate_id
from src.projects.models import ProjectRun
from src.questions.models import TestQuestion

# For other modules


async def list_final_runs(
    session: AsyncSession, attempt_ids: Collection[str]
) -> dict[tuple[str, str], CodeRun]:
    """The hidden tests, by attempt and question."""
    rows = await session.scalars(
        select(CodeRun).where(
            CodeRun.attempt_id.in_(attempt_ids),
            CodeRun.is_final.is_(True),
            CodeRun.deleted_at.is_(None),
        )
    )
    return {(row.attempt_id, row.question_id): row for row in rows}


def read_final_run(run: CodeRun, tests: Sequence[dict[str, Any]]) -> CodeResult:
    results = run.results or []
    return CodeResult(
        passed=count_passed(results),
        total=len(tests),
        compile_error=run.compile_error,
        note=run.note,
        # Without results when it could not be compiled
        tests=[
            HiddenTestResult(
                number=number,
                input=test["input"],
                expected=test["output"],
                output=result["output"],
                error=result["error"],
                status=TestStatus(result["status"]),
            )
            for number, (test, result) in enumerate(
                zip(tests, results, strict=False), start=1
            )
        ],
    )


def count_passed(results: Sequence[dict[str, Any]]) -> int:
    return sum(result["status"] == TestStatus.PASSED for result in results)


async def find_run_status(
    session: AsyncSession, run: CodeRun | ProjectRun, job_kind: str
) -> RunStatus:
    """Where a run is that someone waits for."""
    if run.finished_at is not None:
        return RunStatus.DONE
    if run.created_at < datetime.now(UTC) - GIVE_UP_AFTER:
        return RunStatus.FAILED
    status = await session.scalar(
        select(BackgroundJob.status)
        .where(
            BackgroundJob.kind == job_kind,
            BackgroundJob.subject_id == run.id,
            BackgroundJob.deleted_at.is_(None),
        )
        .order_by(BackgroundJob.created_at.desc())
        .limit(1)
    )
    if status in (JobStatus.QUEUED, JobStatus.RUNNING):
        return RunStatus.RUNNING
    return RunStatus.FAILED


# For the candidate


async def _find_status(session: AsyncSession, run: CodeRun) -> RunStatus:
    return await find_run_status(session, run, RUN_CODE_JOB)


async def start_run(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    data: RunRequest,
) -> RunRead:
    """Queue one run of the examples, or of the candidate's own input. Commits."""
    attempt, question = await attempt_service.lock_code_question(
        session, candidate, attempt_id, data.question_id
    )
    if data.language not in (question.code or {}).get("starter", {}):
        raise InvalidFieldError("body.language", CodeRunMessage.LANGUAGE_NOT_OFFERED)
    if not can_run(data.language):
        raise RunNotAvailableError
    own_runs = (
        CodeRun.attempt_id == attempt.id,
        CodeRun.is_final.is_(False),
        CodeRun.deleted_at.is_(None),
    )
    latest = await session.scalar(
        select(CodeRun).where(*own_runs).order_by(CodeRun.created_at.desc()).limit(1)
    )
    if latest is not None and await _find_status(session, latest) == RunStatus.RUNNING:
        raise WaitForRunError
    count = await session.scalar(select(func.count(CodeRun.id)).where(*own_runs))
    if (count or 0) >= MAX_RUNS_PER_ATTEMPT:
        raise TooManyRunsError
    run = CodeRun(
        id=generate_id(),
        attempt_id=attempt.id,
        question_id=question.id,
        is_final=False,
        language=data.language,
        code=data.code,
        custom_input=data.custom_input,
        compile_error="",
        note="",
        # Not the default of the database, so two runs never look equally old
        created_at=datetime.now(UTC),
    )
    run.mark_created(None)
    session.add(run)
    await session.flush()
    await job_service.add_job(
        session,
        kind=RUN_CODE_JOB,
        subject_type=CodeRun.__tablename__,
        subject_id=run.id,
        organisation_id=candidate.organisation.id,
        actor_id=None,
    )
    await session.commit()
    return _build(run, question, RunStatus.RUNNING)


async def read_run(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str, run_id: str
) -> RunRead:
    attempt, _ = await attempt_service.get_own_attempt(session, candidate, attempt_id)
    row = (
        await session.execute(
            select(CodeRun, TestQuestion)
            .join(TestQuestion, TestQuestion.id == CodeRun.question_id)
            .where(
                CodeRun.id == run_id,
                CodeRun.attempt_id == attempt.id,
                # The result of the hidden tests is only for the team
                CodeRun.is_final.is_(False),
                CodeRun.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError
    run, question = row
    status = await _find_status(session, run)
    if status == RunStatus.FAILED:
        # It can finish between reading the run and reading the job
        await session.refresh(run)
        if run.finished_at is not None:
            status = RunStatus.DONE
    return _build(run, question, status)


def list_tests(run: CodeRun, question: TestQuestion) -> list[dict[str, Any]]:
    """Input and right output of each test of this run."""
    if run.custom_input is not None:
        return [{"input": run.custom_input, "output": None}]
    field = "hidden_tests" if run.is_final else "sample_tests"
    return (question.code or {}).get(field) or []


def _build(run: CodeRun, question: TestQuestion, status: RunStatus) -> RunRead:
    results = [
        RunResult(
            input=test["input"],
            expected=test["output"],
            output=result["output"],
            error=result["error"],
            status=TestStatus(result["status"]),
            passed=result["status"] == TestStatus.PASSED,
        )
        for test, result in zip(
            list_tests(run, question), run.results or [], strict=False
        )
    ]
    return RunRead(
        id=run.id,
        question_id=run.question_id,
        status=status,
        message=_describe(run, status),
        compile_error=run.compile_error,
        results=results,
    )


def _describe(run: CodeRun, status: RunStatus) -> str:
    if status == RunStatus.RUNNING:
        return CodeRunMessage.STARTED
    if status == RunStatus.FAILED:
        return CodeRunMessage.FAILED
    if run.compile_error:
        return CodeRunMessage.NOT_COMPILED
    if run.custom_input is not None:
        return CodeRunMessage.FINISHED
    results = run.results or []
    passed = count_passed(results)
    if passed == len(results):
        return CodeRunMessage.ALL_PASSED
    return CodeRunMessage.SOME_PASSED.format(passed=passed, total=len(results))
