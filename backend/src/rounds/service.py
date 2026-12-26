"""The rounds of a job: content, approval of each round, and finalising the job."""

from collections.abc import Sequence
from datetime import UTC, datetime

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.background_jobs import schemas as job_schemas
from src.background_jobs import service as job_service
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.campaigns import service as campaign_service
from src.campaigns.constants import ApprovalPart, StepKind
from src.campaigns.exceptions import (
    EditsWouldBeLostError,
    SetupFieldError,
    SetupIncompleteError,
    SuggestionsNotAllowedError,
)
from src.campaigns.models import Campaign, CampaignJob, CampaignStep
from src.campaigns.schemas import InterviewSetup
from src.code_runs.utils import can_run as can_run_code
from src.code_runs.utils import list_problems
from src.discussion_topics import service as topic_service
from src.exceptions import NotFoundError
from src.files import service as file_service
from src.group_discussions.constants import TopicSource
from src.jobs import service as campaign_job_service
from src.jobs.service import LinkedJob
from src.projects.exceptions import ProjectsNotAvailableError
from src.projects.utils import can_run as can_run_project
from src.questions import service as question_service
from src.questions.constants import CodeLanguage
from src.questions.models import InterviewQuestion, TestQuestion
from src.questions.schemas import InterviewQuestionRead, TestQuestionRead
from src.reviews.exceptions import InvalidFieldError
from src.rounds import utils
from src.rounds.constants import (
    CHECK_PROJECT_JOB,
    MATCH_ROUND_JOB,
    QUESTION_KINDS,
    REWRITE_QUESTION_JOB,
    RUNNABLE_KINDS,
    SUGGEST_ROUNDS_JOB,
    WRITE_ROUND_JOB,
    AuditAction,
    RoundMessage,
    SubmitAs,
)
from src.rounds.exceptions import (
    JobPublishedError,
    NotAnInterviewError,
    NothingToWriteError,
    PlanNotApprovedError,
    ProjectNotCheckableError,
    ProjectRoundNotAvailableError,
    RoundHasQuestionsError,
    RoundNotReadyError,
    SkillsNotApprovedError,
    WrittenInInterviewError,
)
from src.rounds.schemas import (
    Attachment,
    DiscussionContent,
    JobRounds,
    RoundContent,
    RoundOption,
    RoundRead,
    RoundRequestRead,
    WorkTaskContent,
)

CONTENT: TypeAdapter[RoundContent] = TypeAdapter(RoundContent)


# Shared parts


async def _lock_round(
    session: AsyncSession,
    context: AuthContext,
    step_id: str,
    *,
    updated_at: datetime | None = None,
) -> tuple[Campaign, LinkedJob, CampaignStep]:
    """Lock the campaign of a round, and load the round after that."""
    found = (
        await session.execute(
            select(CampaignJob.campaign_id, CampaignJob.job_id)
            .join(CampaignStep, CampaignStep.campaign_job_id == CampaignJob.id)
            .join(Campaign, Campaign.id == CampaignJob.campaign_id)
            .where(
                CampaignStep.id == step_id,
                CampaignStep.deleted_at.is_(None),
                CampaignJob.deleted_at.is_(None),
                Campaign.organisation_id == context.organisation_id,
                Campaign.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if found is None:
        raise NotFoundError
    campaign_id, job_id = found
    campaign, linked = await campaign_service.prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=updated_at
    )
    steps = await campaign_service.list_job_steps(session, linked.link.id)
    step = next((step for step in steps if step.id == step_id), None)
    if step is None:
        raise NotFoundError
    return campaign, linked, step


async def _check_can_suggest(
    session: AsyncSession, campaign: Campaign, link: CampaignJob
) -> None:
    if not await campaign_service.can_suggest(session, campaign, link):
        raise SuggestionsNotAllowedError


async def _check_plan_approved(session: AsyncSession, link: CampaignJob) -> None:
    if not await campaign_service.is_approved(session, link, ApprovalPart.STEPS):
        raise PlanNotApprovedError


async def _add_job(
    session: AsyncSession,
    context: AuthContext,
    kind: str,
    row: CampaignJob | CampaignStep | TestQuestion | InterviewQuestion,
    payload: dict[str, object] | None = None,
) -> BackgroundJob:
    return await job_service.add_job(
        session,
        kind=kind,
        subject_type=row.__tablename__,
        subject_id=row.id,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
        payload=payload,
    )


def _record(
    session: AsyncSession,
    context: AuthContext,
    campaign: Campaign,
    action: AuditAction,
    details: dict[str, object],
) -> None:
    campaign_service.touch_campaign(campaign, context.user.id)
    audit_service.record_event(
        session,
        action=action,
        entity_type=Campaign.__tablename__,
        entity_id=campaign.id,
        organisation_id=campaign.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after=details,
    )


def _has_edits(steps: Sequence[CampaignStep]) -> bool:
    """Whether a new plan would replace something that a person changed."""
    return any(step.edited_at or step.content_edited_at for step in steps)


def _read_job(job: BackgroundJob | None) -> job_schemas.JobRead | None:
    return None if job is None else job_schemas.JobRead.model_validate(job)


# Reading


async def read_rounds(
    session: AsyncSession, context: AuthContext, campaign_id: str, job_id: str | None
) -> JobRounds:
    campaign = await campaign_service.get_campaign(session, context, campaign_id)
    linked = await campaign_job_service.find_job(session, campaign.id, job_id)
    return await _read_job_rounds(session, campaign, linked)


async def _read_job_rounds(
    session: AsyncSession, campaign: Campaign, linked: LinkedJob
) -> JobRounds:
    link = linked.link
    skills = await campaign_service.list_job_skills(session, link.id)
    steps = await campaign_service.list_job_steps(session, link.id)
    problems = await campaign_service.find_round_problems(
        session, link.id, steps, skills
    )
    tests = await question_service.list_test_questions(session, link.id)
    interviews = await question_service.list_interview_questions(session, link.id)
    plan_jobs = await campaign_service.list_background_jobs(
        session, campaign.organisation_id, SUGGEST_ROUNDS_JOB, [link.id]
    )
    writing_jobs = await campaign_service.list_background_jobs(
        session,
        campaign.organisation_id,
        WRITE_ROUND_JOB,
        [step.id for step in steps],
    )
    checking_jobs = await campaign_service.list_background_jobs(
        session,
        campaign.organisation_id,
        CHECK_PROJECT_JOB,
        [step.id for step in steps],
    )
    return JobRounds(
        job_id=linked.job.id,
        rounds=[
            RoundRead(
                **utils.read_step(step).model_dump(),
                content=utils.read_content(CONTENT, step),
                test_questions=[
                    TestQuestionRead.model_validate(row)
                    for row in tests
                    if row.step_id == step.id
                ],
                interview_questions=[
                    InterviewQuestionRead.model_validate(row)
                    for row in interviews
                    if row.step_id == step.id
                ],
                has_edits=step.content_edited_at is not None,
                problems=problems[step.id],
                warnings=_find_warnings(step),
                can_run=step.kind in RUNNABLE_KINDS,
                writing_job=_read_job(writing_jobs.get(step.id)),
                checking_job=_read_job(checking_jobs.get(step.id)),
            )
            for step in steps
        ],
        skills_approved=await campaign_service.is_approved(
            session, link, ApprovalPart.SKILLS
        ),
        rounds_approved=await campaign_service.is_approved(
            session, link, ApprovalPart.STEPS
        ),
        plan_problems=utils.find_plan_problems(steps),
        plan_has_edits=_has_edits(steps),
        plan_job=_read_job(plan_jobs.get(link.id)),
        missing=(
            []
            if link.finalised_at is not None
            else await campaign_service.find_missing_setup(session, linked)
        ),
        publish_problems=utils.find_run_problems(steps),
        finalised_at=link.finalised_at,
        is_locked=link.scoring_locked_at is not None,
        campaign_updated_at=campaign.updated_at,
    )


def _find_warnings(step: CampaignStep) -> list[str]:
    if step.kind == StepKind.INTERVIEW:
        return utils.find_interview_warnings(step)
    if step.kind == StepKind.GROUP_DISCUSSION:
        return utils.find_discussion_warnings(step)
    return utils.find_work_task_warnings(step)


# Requests to the AI


async def request_plan(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    *,
    replace_edits: bool,
) -> BackgroundJob:
    """Queue a new plan. It replaces the rounds and their content."""
    campaign, linked = await campaign_service.prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )
    link = linked.link
    await _check_can_suggest(session, campaign, link)
    if not await campaign_service.is_approved(session, link, ApprovalPart.SKILLS):
        raise SkillsNotApprovedError
    steps = await campaign_service.list_job_steps(session, link.id)
    if not replace_edits and _has_edits(steps):
        raise EditsWouldBeLostError
    job = await _add_job(session, context, SUGGEST_ROUNDS_JOB, link)
    await session.commit()
    return job


async def request_all_content(
    session: AsyncSession, context: AuthContext, campaign_id: str, job_id: str | None
) -> list[BackgroundJob]:
    """Queue the content of every round that has none yet. An interview needs none."""
    campaign, linked = await campaign_service.prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )
    link = linked.link
    await _check_can_suggest(session, campaign, link)
    await _check_plan_approved(session, link)
    questions = await question_service.list_test_questions(session, link.id)
    written = {question.step_id for question in questions}
    empty = [
        step
        for step in await campaign_service.list_job_steps(session, link.id)
        if step.kind != StepKind.INTERVIEW
        and not step.content
        and step.id not in written
    ]
    if not empty:
        raise NothingToWriteError
    # The others can still be written
    empty = [step for step in empty if not _is_blocked_project(step)]
    if not empty:
        raise ProjectRoundNotAvailableError
    jobs = [await _add_job(session, context, WRITE_ROUND_JOB, step) for step in empty]
    await session.commit()
    return jobs


def _is_blocked_project(step: CampaignStep) -> bool:
    return SubmitAs.PROJECT in utils.read_submit_as(step) and not can_run_project()


async def request_content(
    session: AsyncSession,
    context: AuthContext,
    step_id: str,
    *,
    replace_edits: bool,
    number_of_problems: int | None = None,
) -> BackgroundJob:
    """Queue new content for one round. The other rounds stay as they are.

    Without `number_of_problems`, AI chooses how many coding problems fit.
    """
    campaign, linked, step = await _lock_round(session, context, step_id)
    if step.kind == StepKind.INTERVIEW:
        raise WrittenInInterviewError
    if number_of_problems is not None:
        problem = None
        if step.kind != StepKind.WORK_TASK:
            problem = RoundMessage.NO_PROBLEMS
        elif (chosen := utils.read_submit_as(step)) and SubmitAs.CODE not in chosen:
            problem = RoundMessage.NOT_CODE
        elif not any(can_run_code(language) for language in CodeLanguage):
            problem = RoundMessage.CODE_NOT_AVAILABLE
        if problem:
            raise SetupFieldError("query.number_of_problems", problem)
    if _is_blocked_project(step):
        raise ProjectRoundNotAvailableError
    await _check_can_suggest(session, campaign, linked.link)
    await _check_plan_approved(session, linked.link)
    if not replace_edits and step.content_edited_at:
        raise EditsWouldBeLostError
    job = await _add_job(
        session,
        context,
        WRITE_ROUND_JOB,
        step,
        {"number_of_problems": number_of_problems} if number_of_problems else None,
    )
    await session.commit()
    return job


async def request_project_check(
    session: AsyncSession, context: AuthContext, step_id: str
) -> BackgroundJob:
    """Queue a run of the saved tests of code or a project with the saved solution."""
    campaign, linked, step = await _lock_round(session, context, step_id)
    await _check_can_suggest(session, campaign, linked.link)
    content = step.content or {}
    project = content.get("project")
    parts = [project] if project else list_problems(content)
    if not parts:
        raise ProjectNotCheckableError(RoundMessage.NOT_A_PROJECT)
    if not any(row.get("hidden_tests") and row.get("solution") for row in parts):
        raise ProjectNotCheckableError(RoundMessage.CHECK_NEEDS)
    if project and not can_run_project():
        raise ProjectsNotAvailableError
    if not utils.can_check(content):
        raise ProjectNotCheckableError(RoundMessage.CHECK_NOT_AVAILABLE)
    job = await _add_job(session, context, CHECK_PROJECT_JOB, step)
    await session.commit()
    return job


async def request_question(
    session: AsyncSession, context: AuthContext, step_id: str, question_id: str
) -> BackgroundJob:
    """Queue a new version of one question of a round."""
    campaign, linked, step = await _lock_round(session, context, step_id)
    await _check_can_suggest(session, campaign, linked.link)
    if step.kind == StepKind.INTERVIEW:
        raise WrittenInInterviewError
    questions = await question_service.list_test_questions(
        session, linked.link.id, step_id=step.id
    )
    question = next((row for row in questions if row.id == question_id), None)
    if question is None:
        raise NotFoundError
    job = await _add_job(session, context, REWRITE_QUESTION_JOB, question)
    await session.commit()
    return job


async def request_match(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    request: str,
) -> BackgroundJob:
    """Queue a search for the kind of round that is closest to HR's own words."""
    campaign, linked = await campaign_service.prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )
    await _check_can_suggest(session, campaign, linked.link)
    job = await _add_job(
        session, context, MATCH_ROUND_JOB, linked.link, {"request": request}
    )
    await session.commit()
    return job


async def read_match(
    session: AsyncSession, context: AuthContext, job_id: str
) -> RoundRequestRead:
    job = await job_service.get_job(session, context, job_id)
    if job.kind != MATCH_ROUND_JOB:
        raise NotFoundError
    return RoundRequestRead(
        job_id=job.id,
        status=JobStatus(job.status),
        error_code=job.error_code,
        request=job.payload["request"],
        options=[
            RoundOption.model_validate(option)
            for option in job.payload.get("options", [])
        ],
    )


# Content and approval of one round


async def _fill_attachments(
    session: AsyncSession, context: AuthContext, content: WorkTaskContent
) -> None:
    files = await file_service.list_task_files(
        session, context.organisation_id, [row.id for row in content.attachments]
    )
    attachments = {}
    for index, row in enumerate(content.attachments):
        file = files.get(row.id)
        if file is None:
            raise SetupFieldError(
                f"body.content.attachments.{index}.id", RoundMessage.FILE_UNKNOWN
            )
        attachments[file.id] = Attachment(
            id=file.id, filename=file.filename, mime_type=file.mime_type, size=file.size
        )
    # Each file once
    content.attachments = list(attachments.values())


async def save_content(
    session: AsyncSession,
    context: AuthContext,
    step_id: str,
    content: RoundContent,
    updated_at: datetime,
) -> JobRounds:
    campaign, linked, step = await _lock_round(
        session, context, step_id, updated_at=updated_at
    )
    if step.kind in QUESTION_KINDS:
        raise RoundHasQuestionsError
    if StepKind(step.kind) != content.kind:
        raise SetupFieldError("body.content.kind", RoundMessage.WRONG_KIND)
    if isinstance(content, DiscussionContent):
        await _check_topic(session, context, content)
    else:
        skills = await campaign_service.list_job_skills(session, linked.link.id)
        known = {skill.id for skill in skills}
        for index, criterion in enumerate(content.criteria):
            if criterion.skill_id not in known:
                raise SetupFieldError(
                    f"body.content.criteria.{index}.skill_id",
                    RoundMessage.SKILL_UNKNOWN,
                )
        await _fill_attachments(session, context, content)
        for index, criterion in enumerate(content.criteria):
            if (criterion.problem or 0) > len(content.code_tasks):
                raise SetupFieldError(
                    f"body.content.criteria.{index}.problem",
                    RoundMessage.PROBLEM_UNKNOWN,
                )
    values = content.model_dump(mode="json")
    if isinstance(content, WorkTaskContent):
        old_problems = list_problems(step.content or {})
        for problem, row, old in zip(
            content.code_tasks, values["code_tasks"], old_problems, strict=False
        ):
            # A client that does not know the solution must not remove it
            if "solution" not in problem.model_fields_set:
                row["solution"] = old.get("solution")
        old_content = step.content or {}
        is_same_kind = values["submit_as"] == old_content.get("submit_as")
        values["kind_note"] = old_content.get("kind_note", "") if is_same_kind else ""
    needs_check = utils.keep_checks(values, step.content or {})
    # Older content misses newer fields, and that alone is no change
    saved = utils.read_content(CONTENT, step)
    if saved is None or values != saved.model_dump(mode="json"):
        step.content = values
        step.submit_as = values.get("submit_as", [])
        await campaign_service.reopen_round(
            session, campaign, linked.link, step, context.user.id
        )
        _record(
            session,
            context,
            campaign,
            AuditAction.CONTENT_CHANGED,
            {"step_id": step.id},
        )
        if needs_check and utils.can_check(values):
            await _add_job(session, context, CHECK_PROJECT_JOB, step)
    await session.commit()
    return await _read_job_rounds(session, campaign, linked)


async def _check_topic(
    session: AsyncSession, context: AuthContext, content: DiscussionContent
) -> None:
    if content.topic_source is not TopicSource.BANK:
        return
    topic = await topic_service.find_topic(
        session, context.organisation_id, content.topic_id or ""
    )
    if topic is None:
        raise SetupFieldError("body.content.topic_id", RoundMessage.TOPIC_NOT_FOUND)


async def save_interview_setup(
    session: AsyncSession,
    context: AuthContext,
    step_id: str,
    setup: InterviewSetup,
    updated_at: datetime,
) -> JobRounds:
    """Save the interviewers and the mix. The questions stay as they are."""
    campaign, linked, step = await _lock_round(
        session, context, step_id, updated_at=updated_at
    )
    if step.kind != StepKind.INTERVIEW:
        raise NotAnInterviewError
    skills = await campaign_service.list_job_skills(session, linked.link.id)
    if problem := utils.find_section_problem(setup, skills):
        raise InvalidFieldError("body.interviewers", problem)
    current = utils.read_interview_setup(step)
    if "proctoring" not in setup.model_fields_set:
        setup = setup.model_copy(update={"proctoring": current.proctoring})
    fields = set(InterviewSetup.model_fields)
    values = setup.model_dump(mode="json", include=fields)
    # Read again, because older rows do not have every field
    if not step.interview_setup or values != current.model_dump(mode="json"):
        step.interview_setup = values
        is_live = await campaign_service.must_stay_complete(
            session, campaign, linked.link
        )
        if not is_live:
            step.approved_at = step.approved_by = None
        # A new plan would replace this choice, so AI asks first
        step.edited_at = datetime.now(UTC)
        step.mark_updated(context.user.id)
        _record(
            session,
            context,
            campaign,
            AuditAction.INTERVIEW_SETUP_CHANGED,
            {
                "step_id": step.id,
                "roles": [lead.role for lead in setup.interviewers],
                "resume_percent": setup.resume_percent,
                "has_proctoring": setup.proctoring is not None
                and setup.proctoring.is_enabled,
            },
        )
    await session.commit()
    return await _read_job_rounds(session, campaign, linked)


async def approve_round(
    session: AsyncSession, context: AuthContext, step_id: str, updated_at: datetime
) -> JobRounds:
    """Approve the content a person has read, with every draft question in it."""
    campaign, linked, step = await _lock_round(
        session, context, step_id, updated_at=updated_at
    )
    link = linked.link
    await _check_plan_approved(session, link)
    skills = await campaign_service.list_job_skills(session, link.id)
    problems = await campaign_service.find_round_problems(
        session, link.id, [step], skills
    )
    if problems[step.id]:
        raise RoundNotReadyError(
            f"{problems[step.id][0]}.", data={"problems": problems[step.id]}
        )
    # A second click keeps the first approval
    if step.approved_at is None:
        checks = await campaign_service.list_background_jobs(
            session, campaign.organisation_id, CHECK_PROJECT_JOB, [step.id]
        )
        check = checks.get(step.id)
        if check and check.status in (JobStatus.QUEUED, JobStatus.RUNNING):
            raise RoundNotReadyError(RoundMessage.CHECK_RUNNING)
        now = datetime.now(UTC)
        for question in await question_service.list_test_questions(
            session, link.id, step_id=step.id
        ):
            if question.approved_at is None:
                question.approved_at = now
                question.approved_by = context.user.id
                question.mark_updated(context.user.id)
        step.approved_at = now
        step.approved_by = context.user.id
        step.mark_updated(context.user.id)
        _record(session, context, campaign, AuditAction.APPROVED, {"step_id": step.id})
    await session.commit()
    return await _read_job_rounds(session, campaign, linked)


async def reopen_round(
    session: AsyncSession, context: AuthContext, step_id: str
) -> JobRounds:
    campaign, linked, step = await _lock_round(session, context, step_id)
    if await campaign_service.must_stay_complete(session, campaign, linked.link):
        raise JobPublishedError
    if step.approved_at is not None:
        step.approved_at = step.approved_by = None
        step.mark_updated(context.user.id)
        _record(session, context, campaign, AuditAction.REOPENED, {"step_id": step.id})
    await session.commit()
    return await _read_job_rounds(session, campaign, linked)


# The whole job


async def finalise_job(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    updated_at: datetime,
) -> JobRounds:
    """Confirm the whole setup of a job. It is read only until it is reopened.

    A setup for people added without a campaign opens at the same time, and everyone
    who waits for it joins.
    """
    # Imported here, because direct candidates build on the campaign modules
    from src.direct_candidates import service as direct_service

    # First of all, so nobody is added to the job in the meantime
    await direct_service.lock_direct_job(session, context, campaign_id)
    campaign, linked = await campaign_service.prepare_setup_change(
        session,
        context,
        campaign_id,
        job_id=job_id,
        updated_at=updated_at,
        allow_finalised=True,
    )
    # A second click keeps the first one
    if linked.link.finalised_at is None:
        missing = await campaign_service.find_missing_setup(session, linked)
        if campaign.is_direct:
            missing += await campaign_service.find_run_problems(session, linked)
        if missing:
            raise SetupIncompleteError(
                RoundMessage.JOB_NOT_READY, data=campaign_service.missing_data(missing)
            )
        linked.link.finalised_at = datetime.now(UTC)
        linked.link.finalised_by = context.user.id
        linked.link.mark_updated(context.user.id)
        _record(
            session,
            context,
            campaign,
            AuditAction.JOB_FINALISED,
            {"job_id": linked.job.id},
        )
        if campaign.is_direct:
            await campaign_service.open_direct_setup(session, context, campaign)
            await direct_service.attach_waiting(session, context, linked)
    await session.commit()
    return await _read_job_rounds(session, campaign, linked)


async def reopen_job(
    session: AsyncSession, context: AuthContext, campaign_id: str, job_id: str | None
) -> JobRounds:
    campaign, linked = await campaign_service.prepare_setup_change(
        session,
        context,
        campaign_id,
        job_id=job_id,
        updated_at=None,
        allow_finalised=True,
    )
    if await campaign_service.must_stay_complete(session, campaign, linked.link):
        raise JobPublishedError
    if linked.link.finalised_at is not None:
        linked.link.finalised_at = linked.link.finalised_by = None
        linked.link.mark_updated(context.user.id)
        _record(
            session,
            context,
            campaign,
            AuditAction.JOB_REOPENED,
            {"job_id": linked.job.id},
        )
        if campaign.is_direct:
            campaign_service.reopen_direct_setup(campaign, context.user.id)
    await session.commit()
    return await _read_job_rounds(session, campaign, linked)
