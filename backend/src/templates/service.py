"""Templates of a job, and new jobs made from a template or from another job."""

from datetime import UTC, datetime
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.campaigns import service as campaign_service
from src.campaigns.constants import (
    COPY_PREFIX,
    CampaignStatus,
    FirstStepAccess,
    Monitoring,
)
from src.campaigns.constants import NAME_MAX_LENGTH as CAMPAIGN_NAME_LENGTH
from src.campaigns.exceptions import SetupIncompleteError
from src.campaigns.models import (
    Campaign,
    CampaignJob,
    CampaignSkill,
    CampaignStep,
)
from src.candidates.models import Application
from src.exceptions import NotFoundError
from src.jobs import service as campaign_job_service
from src.jobs.constants import TITLE_MAX_LENGTH, CampaignJobStatus
from src.jobs.models import Job
from src.jobs.schemas import CampaignJobInput
from src.jobs.service import LinkedJob
from src.models import AuditedBase, generate_id
from src.pagination import PaginationParams, fetch_page
from src.questions import utils as question_utils
from src.questions.models import InterviewQuestion, TestQuestion
from src.questions.schemas import TestQuestionContent
from src.templates import utils
from src.templates.constants import (
    SCHEMA_VERSION,
    AuditAction,
    ReadyMadeCode,
    TemplateMessage,
)
from src.templates.exceptions import (
    NoInterviewInTemplateError,
    TemplateNotReadableError,
)
from src.templates.models import JobTemplate
from src.templates.schemas import (
    JobDuplicate,
    JobFromTemplate,
    RoundBrief,
    TemplateCreate,
    TemplateItem,
    TemplateJob,
    TemplateRead,
    TemplateSetup,
)

# Reading


def _load_setup(template: JobTemplate) -> TemplateSetup:
    """The one place that reads a saved setup. Convert older versions here."""
    if template.schema_version != SCHEMA_VERSION:
        raise TemplateNotReadableError
    try:
        return TemplateSetup.model_validate(template.setup)
    except ValidationError as exc:
        raise TemplateNotReadableError from exc


def _read_ready_made(code: ReadyMadeCode) -> TemplateItem:
    default = utils.read_default(code)
    setup = utils.build_ready_made(code)
    return TemplateItem(
        id=code,
        name=default.title,
        notes=default.notes,
        is_ready_made=True,
        created_by=None,
        created_at=None,
        **_summarise(setup),
    )


def _load_for_list(template: JobTemplate) -> TemplateSetup:
    """One that cannot be read shows without details, so the others still appear."""
    try:
        return _load_setup(template)
    except TemplateNotReadableError:
        return TemplateSetup(job=TemplateJob(), skills=[], rounds=[])


def _read_saved(
    template: JobTemplate, setup: TemplateSetup, creator: str | None
) -> TemplateItem:
    return TemplateItem(
        id=template.id,
        name=template.name,
        notes="",
        is_ready_made=False,
        created_by=creator,
        created_at=template.created_at,
        **_summarise(setup),
    )


def _summarise(setup: TemplateSetup) -> dict[str, object]:
    return {
        "job_title": setup.job.title,
        "skills": [skill.name for skill in setup.skills],
        "rounds": [RoundBrief.model_validate(row) for row in setup.rounds],
    }


def list_ready_made() -> list[TemplateItem]:
    return [_read_ready_made(code) for code in ReadyMadeCode]


async def list_templates(
    session: AsyncSession,
    context: AuthContext,
    *,
    page: PaginationParams,
    search: str | None,
) -> tuple[list[TemplateItem], int]:
    """The saved ones of the organisation, newest first."""
    query = (
        select(JobTemplate, AppUser.name)
        .outerjoin(AppUser, AppUser.id == JobTemplate.created_by)
        .where(
            JobTemplate.organisation_id == context.organisation_id,
            JobTemplate.deleted_at.is_(None),
        )
        .order_by(JobTemplate.created_at.desc(), JobTemplate.id)
    )
    if search:
        query = query.where(JobTemplate.name.icontains(search, autoescape=True))
    rows, total = await fetch_page(session, query, page)
    return [
        _read_saved(template, _load_for_list(template), creator)
        for template, creator in rows
    ], total


async def _get_template(
    session: AsyncSession,
    context: AuthContext,
    template_id: str,
    *,
    for_update: bool = False,
) -> JobTemplate:
    query = select(JobTemplate).where(
        JobTemplate.id == template_id,
        JobTemplate.organisation_id == context.organisation_id,
        JobTemplate.deleted_at.is_(None),
    )
    if for_update:
        query = query.with_for_update()
    template = await session.scalar(query)
    if template is None:
        raise NotFoundError
    return template


async def read_template(
    session: AsyncSession, context: AuthContext, template_id: str
) -> TemplateRead:
    if isinstance(template_id, ReadyMadeCode):
        item = _read_ready_made(template_id)
        setup = utils.build_ready_made(template_id)
    else:
        template = await _get_template(session, context, template_id)
        setup = _load_setup(template)
        creator = await session.scalar(
            select(AppUser.name).where(AppUser.id == template.created_by)
        )
        item = _read_saved(template, setup, creator)
    return TemplateRead(**item.model_dump(), setup=setup)


# Saving


async def save_template(
    session: AsyncSession, context: AuthContext, data: TemplateCreate
) -> TemplateRead:
    """Keep a copy of a job that a person has approved. Later changes do not reach it."""
    # The lock keeps the setup unchanged between the check and the copy
    campaign = await campaign_service.get_campaign(
        session, context, data.campaign_id, for_update=True
    )
    linked = await campaign_job_service.find_job(session, campaign.id, data.job_id)
    missing = await campaign_service.find_missing_setup(session, linked)
    if missing:
        raise SetupIncompleteError(
            TemplateMessage.NOT_READY, data=campaign_service.missing_data(missing)
        )
    setup = await _build_setup(session, linked)
    template = JobTemplate(
        id=generate_id(),
        organisation_id=campaign.organisation_id,
        name=data.name,
        setup=setup.model_dump(mode="json"),
        schema_version=SCHEMA_VERSION,
    )
    template.mark_created(context.user.id)
    session.add(template)
    _record(
        session,
        context,
        template,
        AuditAction.TEMPLATE_SAVED,
        after={"name": data.name, "job_id": linked.job.id},
    )
    await session.commit()
    return await read_template(session, context, template.id)


async def rename_template(
    session: AsyncSession, context: AuthContext, template_id: str, name: str
) -> TemplateRead:
    template = await _get_template(session, context, template_id, for_update=True)
    if template.name != name:
        before = {"name": template.name}
        template.name = name
        template.mark_updated(context.user.id)
        _record(
            session,
            context,
            template,
            AuditAction.TEMPLATE_RENAMED,
            before=before,
            after={"name": name},
        )
    await session.commit()
    return await read_template(session, context, template.id)


async def delete_template(
    session: AsyncSession, context: AuthContext, template_id: str
) -> None:
    """Jobs that were made from it keep their own copy."""
    template = await _get_template(session, context, template_id, for_update=True)
    template.mark_deleted(context.user.id)
    _record(
        session,
        context,
        template,
        AuditAction.TEMPLATE_DELETED,
        before={"name": template.name},
    )
    await session.commit()


def _record(
    session: AsyncSession,
    context: AuthContext,
    row: JobTemplate | Campaign,
    action: AuditAction,
    *,
    before: dict[str, object] | None = None,
    after: dict[str, object] | None = None,
) -> None:
    audit_service.record_event(
        session,
        action=action,
        entity_type=row.__tablename__,
        entity_id=row.id,
        organisation_id=row.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        before=before,
        after=after,
    )


async def _build_setup(session: AsyncSession, linked: LinkedJob) -> TemplateSetup:
    """Read the setup of a job. Links to skills that were removed are left out."""
    job, link = linked.job, linked.link
    skills = await campaign_service.list_job_skills(session, link.id)
    steps = await campaign_service.list_job_steps(session, link.id)
    known = {skill.id: skill.id for skill in skills}

    tests: dict[str | None, list[dict[str, object]]] = {}
    for test in await session.scalars(
        select(TestQuestion)
        .where(
            TestQuestion.campaign_job_id == link.id,
            TestQuestion.skill_id.in_(known),
            TestQuestion.deleted_at.is_(None),
        )
        .order_by(TestQuestion.position, TestQuestion.id)
    ):
        fields = {
            name: getattr(test, name) for name in TestQuestionContent.model_fields
        }
        fields |= {
            "code": test.code or None,
            "skill_id": test.skill_id,
            "source": test.source,
        }
        tests.setdefault(test.step_id, []).append(fields)

    interviews: dict[str | None, list[dict[str, object]]] = {}
    for question in await session.scalars(
        select(InterviewQuestion)
        .where(
            InterviewQuestion.campaign_job_id == link.id,
            InterviewQuestion.skill_id.in_(known),
            InterviewQuestion.deleted_at.is_(None),
        )
        .order_by(InterviewQuestion.position, InterviewQuestion.id)
    ):
        interviews.setdefault(question.step_id, []).append(
            {
                "skill_id": question.skill_id,
                "asked_by": question.asked_by,
                "body": question.body,
                "follow_up": question.follow_up,
                "expected_points": question.expected_points,
                "difficulty": question.difficulty,
                "answer_seconds": question.answer_seconds,
                "source": question.source,
            }
        )

    return TemplateSetup.model_validate(
        {
            "job": {
                name: getattr(job, name) for name in campaign_job_service.JOB_FIELDS
            },
            "skills": [
                {
                    "id": skill.id,
                    "name": skill.name,
                    "need": skill.need,
                    "weight": skill.weight,
                    "reason": skill.reason,
                    "topics": skill.topics,
                    "proof": skill.proof,
                    "score_guide": skill.score_guide or {},
                }
                for skill in skills
            ],
            "rounds": [
                {
                    "kind": step.kind,
                    "name": step.name,
                    "reason": step.reason,
                    "skill_ids": [row for row in step.skill_ids if row in known],
                    "topics": step.topics,
                    "minutes": step.minutes,
                    "weight": step.weight,
                    "pass_mark": step.pass_mark,
                    "interview_setup": step.interview_setup or None,
                    "content": campaign_service.copy_content(step.content, known)
                    or None,
                    "test_questions": tests.get(step.id, []),
                    "interview_questions": interviews.get(step.id, []),
                }
                for step in steps
            ],
        }
    )


# New jobs


async def add_from_template(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    data: JobFromTemplate,
) -> tuple[Campaign, str]:
    """Add a job with its own copy of the template. Returns the ID of the new job."""
    campaign = await campaign_service.prepare_change(
        session, context, campaign_id, updated_at=data.updated_at
    )
    template_id = template_code = None
    if isinstance(data.template_id, ReadyMadeCode):
        template_code = data.template_id
        setup = utils.build_ready_made(data.template_id)
    else:
        template = await _get_template(session, context, data.template_id)
        template_id = template.id
        setup = _load_setup(template)
    linked = await _create_from_setup(
        session,
        context,
        campaign,
        setup,
        title=data.title or setup.job.title,
        openings=1,
    )
    linked.link.source_template_id = template_id
    linked.link.source_template_code = template_code
    _record(
        session,
        context,
        campaign,
        AuditAction.JOB_ADDED_FROM_TEMPLATE,
        after={"job_id": linked.job.id, "template_id": data.template_id},
    )
    await session.commit()
    return campaign, linked.job.id


async def duplicate_job(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str,
    data: JobDuplicate,
) -> tuple[Campaign, str]:
    """Copy a job in the same campaign, for example because the first one is locked."""
    campaign = await campaign_service.prepare_change(
        session, context, campaign_id, updated_at=data.updated_at
    )
    source = await campaign_job_service.find_job(session, campaign.id, job_id)
    setup = await _build_setup(session, source)
    linked = await _create_from_setup(
        session,
        context,
        campaign,
        setup,
        title=f"{COPY_PREFIX}{source.job.title}"[:TITLE_MAX_LENGTH]
        if source.job.title
        else "",
        openings=source.openings,
    )
    linked.link.source_template_id = source.link.source_template_id
    linked.link.source_template_code = source.link.source_template_code
    _record(
        session,
        context,
        campaign,
        AuditAction.JOB_DUPLICATED,
        after={"job_id": linked.job.id, "copied_from_id": source.job.id},
    )
    await session.commit()
    return campaign, linked.job.id


async def _create_from_setup(
    session: AsyncSession,
    context: AuthContext,
    campaign: Campaign,
    setup: TemplateSetup,
    *,
    title: str,
    openings: int,
) -> LinkedJob:
    """Create the job and its whole setup. A person must approve every part again."""
    actor_id = context.user.id
    job = setup.job
    linked = await campaign_job_service.add_job_to_campaign(
        session,
        campaign,
        CampaignJobInput(
            title=title,
            description=job.description,
            industry=job.industry,
            requirements=job.requirements,
            department=job.department,
            employment_type=job.employment_type,
            experience_min=_to_decimal(job.experience_min),
            experience_max=_to_decimal(job.experience_max),
            openings=openings,
            # A published campaign opens it only when it is finished
            status=(
                CampaignJobStatus.ACTIVE
                if campaign.status == CampaignStatus.DRAFT
                else CampaignJobStatus.INACTIVE
            ),
        ),
        actor_id,
    )
    monitoring = await campaign_service.get_monitoring(session, campaign.id)
    await _fill_setup(session, linked.link, setup, monitoring, actor_id)
    campaign_service.touch_campaign(campaign, actor_id)
    return linked


async def prepare_direct_interview(
    session: AsyncSession,
    context: AuthContext,
    job: Job,
    candidate_id: str,
    template_choice: str,
) -> CampaignJob:
    """The interview of a template, for one person added without a campaign.

    People of the same job and template share it, so that they can be compared. Nobody can
    change it: the person who chooses the template approves it. The caller commits.
    """
    template_id = template_code = None
    if isinstance(template_choice, ReadyMadeCode):
        template_code = template_choice
        setup = utils.build_ready_made(template_choice)
    else:
        template = await _get_template(session, context, template_choice)
        template_id = template.id
        setup = _load_setup(template)
    interview = utils.keep_interview(setup)
    if interview is None:
        raise NoInterviewInTemplateError

    # So that two requests cannot both create it
    await session.execute(select(Job.id).where(Job.id == job.id).with_for_update())
    found = await session.scalar(
        select(CampaignJob)
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            Campaign.is_direct.is_(True),
            Campaign.status == CampaignStatus.PUBLISHED,
            Campaign.organisation_id == context.organisation_id,
            Campaign.deleted_at.is_(None),
            CampaignJob.job_id == job.id,
            CampaignJob.deleted_at.is_(None),
            CampaignJob.source_template_id == template_id
            if template_id
            else CampaignJob.source_template_code == template_code,
            # One application for each person in a campaign, also a closed one
            ~exists().where(
                Application.campaign_id == Campaign.id,
                Application.candidate_id == candidate_id,
                Application.deleted_at.is_(None),
            ),
        )
        .order_by(CampaignJob.created_at)
        .limit(1)
    )
    if found is not None:
        return found

    actor_id = context.user.id
    now = datetime.now(UTC)
    campaign = Campaign(
        id=generate_id(),
        organisation_id=context.organisation_id,
        # Candidates see it in their emails
        name=job.title[:CAMPAIGN_NAME_LENGTH],
        is_direct=True,
        registration_enabled=False,
        status=CampaignStatus.PUBLISHED,
        first_step_access=FirstStepAccess.APPROVAL,
        published_at=now,
    )
    _add(session, campaign, actor_id)
    await session.flush()
    link = CampaignJob(
        id=generate_id(),
        organisation_id=context.organisation_id,
        campaign_id=campaign.id,
        job_id=job.id,
        openings=None,
        status=CampaignJobStatus.ACTIVE,
        position=0,
        source_template_id=template_id,
        source_template_code=template_code,
    )
    _add(session, link, actor_id)
    await session.flush()
    await _fill_setup(
        session, link, interview, Monitoring.SCREEN, actor_id, approved_at=now
    )
    await session.flush()
    # Last, because nothing can be added to a locked setup
    link.finalised_at = link.scoring_locked_at = now
    link.finalised_by = actor_id
    await session.flush()
    _record(
        session,
        context,
        campaign,
        AuditAction.DIRECT_INTERVIEW_PREPARED,
        after={"job_id": job.id, "template_id": template_choice},
    )
    return link


async def _fill_setup(
    session: AsyncSession,
    link: CampaignJob,
    setup: TemplateSetup,
    monitoring: str,
    actor_id: str,
    *,
    approved_at: datetime | None = None,
) -> None:
    """Copy the skills, rounds and questions into an empty job of a campaign."""
    skill_ids = {skill.id: generate_id() for skill in setup.skills}
    for position, skill in enumerate(setup.skills):
        _add(
            session,
            CampaignSkill(
                id=skill_ids[skill.id],
                campaign_id=link.campaign_id,
                campaign_job_id=link.id,
                name=skill.name,
                need=skill.need,
                weight=skill.weight,
                reason=skill.reason,
                topics=skill.topics,
                proof=skill.proof,
                score_guide=skill.score_guide.model_dump(),
                position=position,
            ),
            actor_id,
        )
    now = datetime.now(UTC)
    step_ids = [generate_id() for _ in setup.rounds]
    for position, row in enumerate(setup.rounds):
        content = row.content.model_dump(mode="json") if row.content else {}
        has_content = content or row.test_questions or row.interview_questions
        _add(
            session,
            CampaignStep(
                id=step_ids[position],
                campaign_id=link.campaign_id,
                campaign_job_id=link.id,
                kind=row.kind,
                name=row.name,
                reason=row.reason,
                skill_ids=[skill_ids[skill_id] for skill_id in row.skill_ids],
                topics=row.topics,
                content=campaign_service.copy_content(content, skill_ids),
                interview_setup=(
                    row.interview_setup.model_dump(mode="json")
                    if row.interview_setup
                    else {}
                ),
                # So that AI asks before it replaces them
                edited_at=now,
                content_edited_at=now if has_content else None,
                position=position,
                minutes=row.minutes,
                weight=row.weight,
                pass_mark=row.pass_mark,
                monitoring=monitoring,
                notice_version=1,
                approved_at=approved_at,
                approved_by=actor_id if approved_at else None,
            ),
            actor_id,
        )
    # The questions point to both
    await session.flush()
    _add_questions(session, link, setup, skill_ids, step_ids, actor_id)


def _add_questions(
    session: AsyncSession,
    link: CampaignJob,
    setup: TemplateSetup,
    skill_ids: dict[str, str],
    step_ids: list[str],
    actor_id: str,
) -> None:
    for step_id, row in zip(step_ids, setup.rounds, strict=True):
        for position, test in enumerate(row.test_questions):
            _add(
                session,
                # A draft until the round is approved
                TestQuestion(
                    campaign_id=link.campaign_id,
                    campaign_job_id=link.id,
                    step_id=step_id,
                    skill_id=skill_ids[test.skill_id],
                    source=test.source,
                    position=position,
                    **question_utils.content_values(test),
                ),
                actor_id,
            )
        for position, question in enumerate(row.interview_questions):
            _add(
                session,
                InterviewQuestion(
                    campaign_id=link.campaign_id,
                    campaign_job_id=link.id,
                    step_id=step_id,
                    skill_id=skill_ids[question.skill_id],
                    asked_by=question.asked_by,
                    body=question.body,
                    follow_up=question.follow_up,
                    expected_points=question.expected_points,
                    difficulty=question.difficulty,
                    answer_seconds=question.answer_seconds,
                    source=question.source,
                    position=position,
                ),
                actor_id,
            )


def _add(session: AsyncSession, row: AuditedBase, actor_id: str) -> None:
    row.mark_created(actor_id)
    session.add(row)


def _to_decimal(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))
