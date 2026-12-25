from collections.abc import Collection
from datetime import UTC, datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.constants import AttemptState
from src.attempts.models import Attempt
from src.auth.service import AuthContext
from src.background_jobs import service as job_service
from src.campaigns.constants import StepKind
from src.campaigns.models import CampaignStep
from src.candidate_portal.dependencies import CandidateContext
from src.candidates import service as candidate_service
from src.code_runs import service as code_run_service
from src.code_runs.constants import GIVE_UP_AFTER, RunStatus
from src.code_runs.exceptions import RunNotAvailableError, WaitForRunError
from src.e2b.config import e2b_settings
from src.exceptions import NotFoundError
from src.models import generate_id
from src.projects import utils
from src.projects.constants import (
    MAX_RUNS_PER_ATTEMPT,
    PREVIEW_KINDS,
    RUN_PROJECT_JOB,
    ProjectMessage,
    RunKind,
)
from src.projects.exceptions import (
    NotAProjectError,
    NothingToRunError,
    PreviewsUsedError,
    ProjectsNotAvailableError,
    TooManyProjectRunsError,
)
from src.projects.models import ProjectRun
from src.projects.schemas import ProjectResult, ProjectRunRead, TestResult
from src.rounds.constants import SubmitAs
from src.work_tasks import service as work_task_service
from src.work_tasks.models import WorkSubmission

# For other modules


async def list_final_runs(
    session: AsyncSession, attempt_ids: Collection[str]
) -> dict[str, ProjectRun]:
    """The hidden tests, by attempt."""
    rows = await session.scalars(
        select(ProjectRun).where(
            ProjectRun.attempt_id.in_(attempt_ids),
            ProjectRun.kind == RunKind.FINAL,
            ProjectRun.deleted_at.is_(None),
        )
    )
    return {row.attempt_id: row for row in rows}


def read_final_run(run: ProjectRun, test_count: int | None) -> ProjectResult:
    results = run.results or []
    return ProjectResult(
        passed=utils.count_passed(results),
        total=utils.count_total(results, test_count),
        tests=[TestResult.model_validate(row) for row in results],
        output=run.output,
    )


async def find_open_preview(
    session: AsyncSession, attempt_id: str, kind: RunKind
) -> ProjectRun | None:
    return await session.scalar(
        select(ProjectRun)
        .where(
            ProjectRun.attempt_id == attempt_id,
            ProjectRun.kind == kind,
            ProjectRun.sandbox_id.is_not(None),
            ProjectRun.expires_at > datetime.now(UTC),
            ProjectRun.deleted_at.is_(None),
        )
        .order_by(ProjectRun.created_at.desc())
        .limit(1)
    )


# Start and read


async def _check_preview_place(session: AsyncSession, attempt_id: str) -> None:
    """An own open preview is updated, so it needs no new place."""
    now = datetime.now(UTC)
    used = await session.scalar(
        select(func.count(func.distinct(ProjectRun.attempt_id))).where(
            ProjectRun.attempt_id != attempt_id,
            ProjectRun.kind.in_(PREVIEW_KINDS),
            ProjectRun.deleted_at.is_(None),
            or_(
                ProjectRun.expires_at > now,
                and_(
                    ProjectRun.finished_at.is_(None),
                    ProjectRun.created_at > now - GIVE_UP_AFTER,
                ),
            ),
        )
    )
    if (used or 0) >= e2b_settings.E2B_MAX_PREVIEWS:
        raise PreviewsUsedError


async def _add_run(
    session: AsyncSession,
    attempt_id: str,
    kind: RunKind,
    *,
    organisation_id: str,
    actor_id: str | None,
) -> ProjectRunRead:
    """Queue one run of what is saved. Lock the attempt first. Commits."""
    is_team = kind == RunKind.TEAM_PREVIEW
    if not utils.can_run():
        raise ProjectsNotAvailableError if is_team else RunNotAvailableError
    own = (
        ProjectRun.attempt_id == attempt_id,
        ProjectRun.kind == kind
        if is_team
        else ProjectRun.kind.in_([RunKind.TEST, RunKind.PREVIEW]),
        ProjectRun.deleted_at.is_(None),
    )
    latest = await session.scalar(
        select(ProjectRun)
        .where(*own, ProjectRun.kind == kind)
        .order_by(ProjectRun.created_at.desc())
        .limit(1)
    )
    if latest is not None and await _find_status(session, latest) == RunStatus.RUNNING:
        raise WaitForRunError
    count = await session.scalar(select(func.count(ProjectRun.id)).where(*own))
    if (count or 0) >= MAX_RUNS_PER_ATTEMPT:
        raise TooManyProjectRunsError
    if kind in PREVIEW_KINDS:
        await _check_preview_place(session, attempt_id)
    run = ProjectRun(
        id=generate_id(),
        attempt_id=attempt_id,
        kind=kind,
        output="",
        # Not the default of the database, so two runs never look equally old
        created_at=datetime.now(UTC),
    )
    run.mark_created(actor_id)
    session.add(run)
    await session.flush()
    await job_service.add_job(
        session,
        kind=RUN_PROJECT_JOB,
        subject_type=ProjectRun.__tablename__,
        subject_id=run.id,
        organisation_id=organisation_id,
        actor_id=actor_id,
    )
    await session.commit()
    return _build(run, RunStatus.RUNNING)


async def _find_status(session: AsyncSession, run: ProjectRun) -> RunStatus:
    return await code_run_service.find_run_status(session, run, RUN_PROJECT_JOB)


async def _read(
    session: AsyncSession, attempt_id: str, run_id: str, kinds: Collection[RunKind]
) -> ProjectRunRead:
    run = await session.scalar(
        select(ProjectRun).where(
            ProjectRun.id == run_id,
            ProjectRun.attempt_id == attempt_id,
            ProjectRun.kind.in_(kinds),
            ProjectRun.deleted_at.is_(None),
        )
    )
    if run is None:
        raise NotFoundError
    status = await _find_status(session, run)
    if status == RunStatus.FAILED:
        # It can finish between reading the run and reading the job
        await session.refresh(run)
        if run.finished_at is not None:
            status = RunStatus.DONE
    return _build(run, status)


def _build(run: ProjectRun, status: RunStatus) -> ProjectRunRead:
    return ProjectRunRead(
        id=run.id,
        status=status,
        message=_describe(run, status),
        results=[TestResult.model_validate(row) for row in run.results or []],
        output=run.output,
        url=run.url,
        expires_at=run.expires_at,
    )


def _describe(run: ProjectRun, status: RunStatus) -> str:
    is_preview = run.kind in PREVIEW_KINDS
    if status == RunStatus.RUNNING:
        return ProjectMessage.OPENING if is_preview else ProjectMessage.TESTING
    if status == RunStatus.FAILED:
        return ProjectMessage.FAILED
    if is_preview:
        return ProjectMessage.OPENED if run.url else ProjectMessage.NOT_OPENED
    results = run.results or []
    if not results:
        return ProjectMessage.NO_RESULT
    passed = utils.count_passed(results)
    if passed == len(results):
        return ProjectMessage.ALL_PASSED
    return ProjectMessage.SOME_PASSED.format(passed=passed, total=len(results))


async def _has_saved_project(session: AsyncSession, attempt_id: str) -> bool:
    saved = await session.scalar(
        select(WorkSubmission.project_files).where(
            WorkSubmission.attempt_id == attempt_id, WorkSubmission.deleted_at.is_(None)
        )
    )
    return bool(saved)


# For the candidate


async def start_run(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str, kind: RunKind
) -> ProjectRunRead:
    """Test or open what is saved. Commits."""
    attempt, step = await work_task_service.load_running(session, candidate, attempt_id)
    if SubmitAs.PROJECT not in step.content.get("submit_as", []):
        raise NotAProjectError
    if not await _has_saved_project(session, attempt.id):
        raise NothingToRunError(ProjectMessage.NOTHING_SAVED)
    return await _add_run(
        session,
        attempt.id,
        kind,
        organisation_id=candidate.organisation.id,
        actor_id=None,
    )


async def read_run(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str, run_id: str
) -> ProjectRunRead:
    attempt = await work_task_service.get_own_attempt_id(session, candidate, attempt_id)
    # The result of the hidden tests is only for the team
    return await _read(session, attempt, run_id, [RunKind.TEST, RunKind.PREVIEW])


# For the team


async def _get_team_attempt(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    attempt_id: str,
    *,
    for_update: bool = False,
) -> Attempt:
    await candidate_service.get_application(session, context, application_id)
    query = (
        select(Attempt)
        .join(CampaignStep, CampaignStep.id == Attempt.step_id)
        .where(
            Attempt.id == attempt_id,
            Attempt.application_id == application_id,
            Attempt.deleted_at.is_(None),
            CampaignStep.kind == StepKind.WORK_TASK,
        )
    )
    if for_update:
        query = query.with_for_update(of=Attempt)
    attempt = await session.scalar(query)
    if attempt is None:
        raise NotFoundError
    return attempt


async def start_team_preview(
    session: AsyncSession, context: AuthContext, application_id: str, attempt_id: str
) -> ProjectRunRead:
    """Open what a candidate handed in. Commits."""
    attempt = await _get_team_attempt(
        session, context, application_id, attempt_id, for_update=True
    )
    if attempt.state != AttemptState.SUBMITTED:
        raise NothingToRunError(ProjectMessage.NOT_SUBMITTED)
    if not await _has_saved_project(session, attempt.id):
        raise NothingToRunError(ProjectMessage.NOTHING_HANDED_IN)
    return await _add_run(
        session,
        attempt.id,
        RunKind.TEAM_PREVIEW,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
    )


async def read_team_preview(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    attempt_id: str,
    run_id: str,
) -> ProjectRunRead:
    attempt = await _get_team_attempt(session, context, application_id, attempt_id)
    return await _read(session, attempt.id, run_id, [RunKind.TEAM_PREVIEW])
