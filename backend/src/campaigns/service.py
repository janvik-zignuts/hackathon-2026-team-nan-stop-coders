import secrets
from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import Select, and_, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.constants import AttemptState
from src.attempts.models import Attempt, SecondTry
from src.audit import service as audit_service
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.background_jobs import schemas as job_schemas
from src.background_jobs import service as job_service
from src.background_jobs.constants import JobStatus as BackgroundJobStatus
from src.background_jobs.models import BackgroundJob
from src.campaigns.constants import (
    DEFAULT_LENGTH,
    FULL_SHARE,
    NAME_MAX_LENGTH,
    NAME_MIN_LENGTH,
    PREPARE_JOB,
    REVIEWER_PERMISSIONS,
    SLUG_BYTES,
    STATUS_CHANGES,
    SUGGEST_SETUP_JOB,
    ApprovalPart,
    AuditAction,
    CampaignMessage,
    CampaignSort,
    CampaignStatus,
    CampaignTemplate,
    FirstStepAccess,
    Monitoring,
    Preparation,
    SetupStep,
    StepKind,
)
from src.campaigns.exceptions import (
    CampaignChangedError,
    CampaignClosedError,
    CampaignLockedError,
    DetailsLockedError,
    DirectSetupError,
    EditsWouldBeLostError,
    NoStepsError,
    NotDraftError,
    NotPublishedError,
    SetupFieldError,
    SetupFinalisedError,
    SetupIncompleteError,
    SetupInJobError,
    StatusChangeError,
    StepInUseError,
    SuggestionsNotAllowedError,
)
from src.campaigns.models import (
    Campaign,
    CampaignApproval,
    CampaignJob,
    CampaignReviewer,
    CampaignRule,
    CampaignSkill,
    CampaignStep,
)
from src.campaigns.schemas import (
    ApprovalRead,
    CampaignJobDetail,
    CampaignListItem,
    CampaignNotice,
    CampaignProgress,
    CampaignRead,
    CampaignSetup,
    CampaignUpdate,
    JobPick,
    JobSetup,
    MissingItem,
    PersonRead,
    ReviewerOption,
    RuleRead,
    RulesUpdate,
    ScoreGuide,
    SkillInput,
    SkillRead,
    SkillsUpdate,
    StageCounts,
    StepInput,
    StepNotice,
    StepRead,
    StepsUpdate,
)
from src.campaigns.utils import (
    build_data_notice,
    build_monitoring_notice,
    build_public_url,
    create_qr_svg,
    describe_rules,
    find_blocked_word,
    today_in,
)
from src.candidates.constants import (
    FINAL_STAGES,
    ROUND_STAGES,
    CandidateSource,
    Stage,
)
from src.candidates.models import Application
from src.exceptions import NotFoundError
from src.jobs import service as campaign_job_service
from src.jobs.constants import CampaignJobStatus, JobMessage, JobStatus
from src.jobs.exceptions import JobNotPickableError, JobNotReadyError
from src.jobs.models import Job
from src.jobs.schemas import CampaignJobInput, JobCount
from src.jobs.service import LinkedJob
from src.messages.constants import MessageTemplate
from src.models import AuditedBase, generate_id
from src.organisations.constants import MembershipStatus
from src.organisations.models import (
    Membership,
    MembershipModule,
    MembershipRole,
    Organisation,
    OrganisationRole,
    OrganisationSettings,
    Permission,
    RolePermission,
)
from src.pagination import PaginationParams, fetch_page
from src.proctoring import utils as proctoring_utils
from src.questions.models import InterviewQuestion, TestQuestion
from src.reviews.models import StepLeftOut
from src.rounds import utils as round_utils
from src.rounds.constants import KIND_NAMES, QUESTION_KINDS

# Lookups that other modules use


async def get_campaign(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    *,
    for_update: bool = False,
) -> Campaign:
    """Find a campaign this person can see. Anything else gives the same 404.

    Without `campaigns.read`, only campaigns the person is assigned to are found.
    """
    query = select(Campaign).where(
        Campaign.id == campaign_id,
        Campaign.organisation_id == context.organisation_id,
        Campaign.deleted_at.is_(None),
    )
    if "campaigns.read" not in context.permissions:
        query = query.where(
            exists().where(
                CampaignReviewer.campaign_id == Campaign.id,
                CampaignReviewer.user_id == context.user.id,
                CampaignReviewer.deleted_at.is_(None),
            )
        )
    if for_update:
        query = query.with_for_update()
    campaign = await session.scalar(query)
    if campaign is None:
        raise NotFoundError
    return campaign


async def list_job_skills(
    session: AsyncSession, campaign_job_id: str
) -> list[CampaignSkill]:
    """The skills of one job of a campaign, in order."""
    rows = await session.scalars(
        select(CampaignSkill)
        .where(
            CampaignSkill.campaign_job_id == campaign_job_id,
            CampaignSkill.deleted_at.is_(None),
        )
        .order_by(CampaignSkill.position, CampaignSkill.created_at)
    )
    return list(rows)


async def list_job_steps(
    session: AsyncSession, campaign_job_id: str
) -> list[CampaignStep]:
    """The rounds of one job, in the order candidates take them."""
    rows = await session.scalars(
        select(CampaignStep)
        .where(
            CampaignStep.campaign_job_id == campaign_job_id,
            CampaignStep.deleted_at.is_(None),
        )
        .order_by(CampaignStep.position)
    )
    return list(rows)


async def list_campaign_skills(
    session: AsyncSession, campaign_ids: Collection[str]
) -> list[CampaignSkill]:
    """The skills of every job of these campaigns."""
    rows = await session.scalars(
        select(CampaignSkill)
        .join(CampaignJob, CampaignJob.id == CampaignSkill.campaign_job_id)
        .where(
            CampaignSkill.campaign_id.in_(campaign_ids),
            CampaignSkill.deleted_at.is_(None),
            CampaignJob.deleted_at.is_(None),
        )
        .order_by(
            CampaignJob.position,
            CampaignJob.id,
            CampaignSkill.position,
            CampaignSkill.created_at,
        )
    )
    return list(rows)


async def list_campaign_steps(
    session: AsyncSession, campaign_ids: Collection[str]
) -> list[CampaignStep]:
    """The hiring steps of every job of these campaigns."""
    rows = await session.scalars(
        select(CampaignStep)
        .join(CampaignJob, CampaignJob.id == CampaignStep.campaign_job_id)
        .where(
            CampaignStep.campaign_id.in_(campaign_ids),
            CampaignStep.deleted_at.is_(None),
            CampaignJob.deleted_at.is_(None),
        )
        .order_by(CampaignJob.position, CampaignJob.id, CampaignStep.position)
    )
    return list(rows)


def group_by_job[T: (CampaignStep, CampaignSkill, CampaignApproval)](
    rows: Iterable[T],
) -> dict[str | None, list[T]]:
    """The rows of each campaign job, by its ID."""
    groups: dict[str | None, list[T]] = {}
    for row in rows:
        groups.setdefault(row.campaign_job_id, []).append(row)
    return groups


async def get_rule(session: AsyncSession, campaign_id: str) -> CampaignRule | None:
    return await session.scalar(
        select(CampaignRule).where(
            CampaignRule.campaign_id == campaign_id, CampaignRule.deleted_at.is_(None)
        )
    )


async def is_reviewer(session: AsyncSession, campaign_id: str, user_id: str) -> bool:
    """Whether this person is assigned to rate the campaign's candidates."""
    row = await session.scalar(
        select(CampaignReviewer.id).where(
            CampaignReviewer.campaign_id == campaign_id,
            CampaignReviewer.user_id == user_id,
            CampaignReviewer.deleted_at.is_(None),
        )
    )
    return row is not None


def touch_campaign(campaign: Campaign, actor_id: str | None) -> None:
    """Record a change to the campaign or any part of its setup.

    The time is set here and not by the database, so it can be returned after the
    commit without another query, and a change of a skill counts as a change too.
    """
    campaign.updated_at = datetime.now(UTC)
    campaign.mark_updated(actor_id)


def check_not_changed(campaign: Campaign, updated_at: datetime) -> None:
    """Refuse a save that is based on an older version. Load with `for_update`."""
    if campaign.updated_at != updated_at:
        raise CampaignChangedError


async def prepare_setup_change(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    *,
    job_id: str | None,
    updated_at: datetime | None,
    allow_finalised: bool = False,
) -> tuple[Campaign, LinkedJob]:
    """Lock the campaign for a change of the skills, steps or questions of one job.

    Refused in a normal campaign, which only has a copy of the job's setup. Also when
    someone else saved first, when it is closed or finalised, and once the first person
    joined. Does not commit.
    """
    campaign = await prepare_change(
        session, context, campaign_id, updated_at=updated_at
    )
    if not campaign.is_direct:
        raise SetupInJobError
    linked = await campaign_job_service.find_job(session, campaign.id, job_id)
    if linked.link.scoring_locked_at is not None:
        raise CampaignLockedError
    if (
        linked.link.finalised_at is not None
        and not allow_finalised
        # A published job has its own checks, and could not be reopened
        and not await must_stay_complete(session, campaign, linked.link)
    ):
        raise SetupFinalisedError
    return campaign, linked


async def must_stay_complete(
    session: AsyncSession, campaign: Campaign, link: CampaignJob
) -> bool:
    """Whether people can be in the steps of this job, so none of them may break."""
    if campaign.is_direct:
        # Nobody can apply on their own, so it can be reopened until someone is in it
        return await campaign_job_service.has_applications(session, link.id)
    return campaign.status != CampaignStatus.DRAFT and (
        link.status == CampaignJobStatus.ACTIVE
        or await campaign_job_service.has_applications(session, link.id)
    )


async def remove_approval(
    session: AsyncSession,
    campaign_id: str,
    campaign_job_id: str | None,
    part: ApprovalPart,
    actor_id: str | None,
) -> None:
    """The one rule for edits: a changed part must be approved again.

    `campaign_job_id` is None for the rules, which all jobs share.
    """
    approval = await _get_approval(session, campaign_id, campaign_job_id, part)
    if approval is not None:
        approval.mark_deleted(actor_id)


async def add_approval(
    session: AsyncSession,
    campaign: Campaign,
    campaign_job_id: str | None,
    part: ApprovalPart,
    actor_id: str,
) -> bool:
    """Approve one part. False when it already was: the first approval stays."""
    if await _get_approval(session, campaign.id, campaign_job_id, part) is not None:
        return False
    approval = CampaignApproval(
        campaign_id=campaign.id,
        campaign_job_id=campaign_job_id,
        part=part,
        approved_by=actor_id,
        approved_at=datetime.now(UTC),
    )
    _add(session, approval, actor_id)
    return True


async def describe_job(
    session: AsyncSession, campaign: Campaign, job: Job
) -> dict[str, object]:
    """What AI reads about a job. Never anything about a candidate."""
    industry = job.industry or await session.scalar(
        select(Organisation.industry).where(Organisation.id == campaign.organisation_id)
    )
    return {
        "industry": industry or "",
        "title": job.title,
        "description": job.description,
        "must_have_requirements": job.requirements,
        "years_of_experience": {
            "from": None if job.experience_min is None else float(job.experience_min),
            "to": None if job.experience_max is None else float(job.experience_max),
        },
        "kind_of_campaign": campaign.template,
    }


async def is_approved(
    session: AsyncSession, link: CampaignJob, part: ApprovalPart
) -> bool:
    approval = await _get_approval(session, link.campaign_id, link.id, part)
    return approval is not None


async def reopen_round(
    session: AsyncSession,
    campaign: Campaign,
    link: CampaignJob,
    step: CampaignStep,
    actor_id: str,
) -> None:
    """A person changed the content of a round, so it must be approved again.

    A published round keeps its approval, because people can already take it.
    """
    step.content_edited_at = datetime.now(UTC)
    step.mark_updated(actor_id)
    if not await must_stay_complete(session, campaign, link):
        step.approved_at = step.approved_by = None


async def apply_skill_changes(
    session: AsyncSession,
    campaign: Campaign,
    link: CampaignJob,
    *,
    changed_ids: Collection[str],
    removed_ids: Collection[str],
    actor_id: str | None,
) -> None:
    """Only the rounds that use a changed skill need approval again.

    The plan itself needs it only when it no longer fits the skills, for example when a
    must-have skill is in no round.
    """
    is_live = await must_stay_complete(session, campaign, link)
    steps = await list_job_steps(session, link.id)
    affected = set(changed_ids) | set(removed_ids)
    for step in steps:
        if not affected & set(step.skill_ids):
            continue
        step.skill_ids = [row for row in step.skill_ids if row not in removed_ids]
        if not is_live:
            step.approved_at = step.approved_by = None
        step.mark_updated(actor_id)
    await session.flush()
    if round_utils.find_plan_problems(steps, await list_job_skills(session, link.id)):
        await remove_approval(
            session, campaign.id, link.id, ApprovalPart.STEPS, actor_id
        )


async def remove_round_content(
    session: AsyncSession, step_ids: Collection[str], actor_id: str | None
) -> None:
    """Remove the questions of rounds that are removed or written again."""
    if not step_ids:
        return
    for question in (TestQuestion, InterviewQuestion):
        await session.execute(
            update(question)
            .where(question.step_id.in_(step_ids), question.deleted_at.is_(None))
            .values(
                deleted_at=datetime.now(UTC), deleted_by=actor_id, updated_by=actor_id
            )
            .execution_options(synchronize_session=False)
        )


async def list_background_jobs(
    session: AsyncSession,
    organisation_id: str,
    kind: str,
    subject_ids: Collection[str],
) -> dict[str, BackgroundJob]:
    """The latest background job of this kind for each subject."""
    rows = await session.scalars(
        select(BackgroundJob)
        .distinct(BackgroundJob.subject_id)
        .where(
            BackgroundJob.kind == kind,
            BackgroundJob.subject_id.in_(subject_ids),
            BackgroundJob.organisation_id == organisation_id,
            BackgroundJob.deleted_at.is_(None),
        )
        .order_by(BackgroundJob.subject_id, BackgroundJob.created_at.desc())
    )
    return {job.subject_id: job for job in rows}


# Shared parts of this module


async def prepare_change(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    *,
    updated_at: datetime | None = None,
) -> Campaign:
    """Lock the campaign for a change that is still possible after someone started."""
    campaign = await get_campaign(session, context, campaign_id, for_update=True)
    if updated_at is not None:
        check_not_changed(campaign, updated_at)
    if campaign.status == CampaignStatus.CLOSED:
        raise CampaignClosedError
    return campaign


async def _get_approval(
    session: AsyncSession,
    campaign_id: str,
    campaign_job_id: str | None,
    part: ApprovalPart,
) -> CampaignApproval | None:
    return await session.scalar(
        select(CampaignApproval).where(
            CampaignApproval.campaign_id == campaign_id,
            CampaignApproval.campaign_job_id.is_not_distinct_from(campaign_job_id),
            CampaignApproval.part == part,
            CampaignApproval.deleted_at.is_(None),
        )
    )


async def _get_settings(
    session: AsyncSession, organisation_id: str
) -> OrganisationSettings:
    settings = await session.scalar(
        select(OrganisationSettings).where(
            OrganisationSettings.organisation_id == organisation_id,
            OrganisationSettings.deleted_at.is_(None),
        )
    )
    if settings is None:
        raise NotFoundError
    return settings


def _record(
    session: AsyncSession,
    context: AuthContext,
    campaign: Campaign,
    action: AuditAction,
    *,
    before: dict[str, object] | None = None,
    after: dict[str, object] | None = None,
) -> None:
    audit_service.record_event(
        session,
        action=action,
        entity_type=Campaign.__tablename__,
        entity_id=campaign.id,
        organisation_id=campaign.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        before=before,
        after=after,
    )


def _add(session: AsyncSession, row: AuditedBase, actor_id: str) -> None:
    row.mark_created(actor_id)
    session.add(row)


def _shares_error(total: int) -> str:
    return f"The shares add up to {total}%. Make them {FULL_SHARE}%."


async def _has_applications(session: AsyncSession, campaign_id: str) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    Application.campaign_id == campaign_id,
                    Application.deleted_at.is_(None),
                )
            )
        )
    )


# List and details


async def list_campaigns(
    session: AsyncSession,
    context: AuthContext,
    *,
    page: PaginationParams,
    search: str | None,
    status: CampaignStatus | None,
    sort: CampaignSort,
) -> tuple[list[CampaignListItem], int]:
    candidate_count = (
        select(func.count())
        .select_from(Application)
        .where(
            Application.campaign_id == Campaign.id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
        )
        .correlate(Campaign)
        .scalar_subquery()
    )
    query = select(Campaign, candidate_count.label("candidate_count")).where(
        Campaign.organisation_id == context.organisation_id,
        Campaign.deleted_at.is_(None),
        Campaign.is_direct.is_(False),
    )
    if "campaigns.read" not in context.permissions:
        query = query.where(
            exists().where(
                CampaignReviewer.campaign_id == Campaign.id,
                CampaignReviewer.user_id == context.user.id,
                CampaignReviewer.deleted_at.is_(None),
            )
        )
    if search:
        query = query.where(Campaign.name.icontains(search, autoescape=True))
    if status is not None:
        query = query.where(Campaign.status == status)
    if sort == CampaignSort.END_DATE:
        query = query.order_by(Campaign.closes_on.asc().nulls_last())
    query = query.order_by(Campaign.created_at.desc(), Campaign.id)

    rows, total = await fetch_page(session, query, page)
    jobs = await campaign_job_service.list_campaign_jobs(
        session, [campaign.id for campaign, _ in rows]
    )
    items = [
        CampaignListItem(
            id=campaign.id,
            name=campaign.name,
            template=CampaignTemplate(campaign.template),
            jobs=[
                campaign_job_service.read_brief(linked)
                for linked in jobs.get(campaign.id, [])
            ],
            openings=_count_openings(jobs.get(campaign.id, [])),
            opens_on=campaign.opens_on,
            closes_on=campaign.closes_on,
            status=CampaignStatus(campaign.status),
            setup_step=campaign.setup_step,
            candidate_count=count,
            created_at=campaign.created_at,
        )
        for campaign, count in rows
    ]
    return items, total


def _count_openings(jobs: Sequence[LinkedJob]) -> int:
    return sum(linked.openings for linked in jobs if linked.is_active)


async def read_campaign(
    session: AsyncSession, context: AuthContext, campaign: Campaign
) -> CampaignRead:
    """The campaign as this person may see it."""
    steps = group_by_job(await list_campaign_steps(session, [campaign.id]))
    rule = await get_rule(session, campaign.id)
    jobs = await campaign_job_service.list_jobs_of(session, campaign.id)
    setup = None
    if "campaigns.update" in context.permissions:
        setup = await _read_setup(session, campaign, jobs, steps, rule)
    details = campaign_job_service.read_campaign_jobs(jobs)
    return CampaignRead(
        id=campaign.id,
        name=campaign.name,
        template=CampaignTemplate(campaign.template),
        description=campaign.description,
        jobs=[
            CampaignJobDetail(
                **detail.model_dump(),
                steps=[
                    StepRead.model_validate(step)
                    for step in steps.get(linked.link.id, [])
                ],
            )
            for linked, detail in zip(jobs, details, strict=True)
        ],
        openings=_count_openings(jobs),
        opens_on=campaign.opens_on,
        closes_on=campaign.closes_on,
        registration_enabled=campaign.registration_enabled,
        status=CampaignStatus(campaign.status),
        created_at=campaign.created_at,
        rules_in_words=describe_rules(rule),
        setup=setup,
    )


async def _read_setup(
    session: AsyncSession,
    campaign: Campaign,
    jobs: Sequence[LinkedJob],
    steps: Mapping[str | None, Sequence[CampaignStep]],
    rule: CampaignRule | None,
) -> CampaignSetup:
    skills = group_by_job(await list_campaign_skills(session, [campaign.id]))
    approvals: dict[str | None, list[ApprovalRead]] = {}
    for approval, name in await session.execute(
        select(CampaignApproval, AppUser.name)
        .join(AppUser, AppUser.id == CampaignApproval.approved_by)
        .where(
            CampaignApproval.campaign_id == campaign.id,
            CampaignApproval.deleted_at.is_(None),
        )
        .order_by(CampaignApproval.approved_at)
    ):
        approvals.setdefault(approval.campaign_job_id, []).append(
            ApprovalRead(
                part=ApprovalPart(approval.part),
                approved_by=PersonRead(id=approval.approved_by, name=name),
                approved_at=approval.approved_at,
            )
        )
    suggestion_jobs = await list_background_jobs(
        session,
        campaign.organisation_id,
        SUGGEST_SETUP_JOB,
        [linked.link.id for linked in jobs],
    )
    preparing_jobs = await list_background_jobs(
        session,
        campaign.organisation_id,
        PREPARE_JOB,
        [linked.link.id for linked in jobs],
    )
    reviewers = await session.execute(
        select(AppUser.id, AppUser.name)
        .join(CampaignReviewer, CampaignReviewer.user_id == AppUser.id)
        .join(Membership, Membership.user_id == AppUser.id)
        .where(
            CampaignReviewer.campaign_id == campaign.id,
            CampaignReviewer.deleted_at.is_(None),
            AppUser.deleted_at.is_(None),
            Membership.organisation_id == campaign.organisation_id,
            Membership.status == MembershipStatus.ACTIVE,
            Membership.deleted_at.is_(None),
        )
        .order_by(func.lower(AppUser.name), AppUser.id)
    )
    setup_times: dict[str, datetime] = {}
    if campaign.status == CampaignStatus.DRAFT and not campaign.is_direct:
        setup_times = await campaign_job_service.list_setup_times(
            session,
            [
                linked.job.id
                for linked in jobs
                if linked.link.scoring_locked_at is None
                and linked.job.status != JobStatus.CLOSED
            ],
        )
    monitored = next((step for rows in steps.values() for step in rows), None)
    return CampaignSetup(
        setup_step=campaign.setup_step,
        first_step_access=FirstStepAccess(campaign.first_step_access),
        jobs=[
            JobSetup(
                job_id=linked.job.id,
                skills=[
                    SkillRead.model_validate(skill)
                    for skill in skills.get(linked.link.id, [])
                ],
                approvals=approvals.get(linked.link.id, []),
                is_locked=linked.link.scoring_locked_at is not None,
                suggestions_simulated=linked.link.suggestions_simulated,
                suggestion_job=(
                    job_schemas.JobRead.model_validate(job)
                    if (job := suggestion_jobs.get(linked.link.id)) is not None
                    else None
                ),
                finalised_at=linked.link.finalised_at,
                can_update_from_opening=(
                    linked.job.id in setup_times
                    and setup_times[linked.job.id] != linked.link.finalised_at
                ),
                preparation=await _read_preparation(
                    session, linked, preparing_jobs.get(linked.link.id)
                ),
            )
            for linked in jobs
        ],
        rules=RuleRead.model_validate(rule) if rule is not None else RuleRead(),
        rules_approval=next(iter(approvals.get(None, [])), None),
        monitoring=Monitoring(monitored.monitoring) if monitored else None,
        reviewers=[PersonRead(id=user_id, name=name) for user_id, name in reviewers],
        public_slug=campaign.public_slug,
        public_url=(
            build_public_url(campaign.public_slug) if campaign.public_slug else None
        ),
        published_at=campaign.published_at,
        closed_at=campaign.closed_at,
        has_applications=await _has_applications(session, campaign.id),
        updated_at=campaign.updated_at,
    )


async def _read_preparation(
    session: AsyncSession, linked: LinkedJob, job: BackgroundJob | None
) -> Preparation:
    if (
        linked.link.finalised_at is not None
        or linked.link.scoring_locked_at is not None
    ):
        return Preparation.READY
    if job is None:
        return Preparation.NONE
    if job.status in (BackgroundJobStatus.QUEUED, BackgroundJobStatus.RUNNING):
        return Preparation.WORKING
    if job.status == BackgroundJobStatus.FAILED:
        return Preparation.FAILED
    # A person may have changed something since then
    missing = await find_missing_setup(session, linked)
    return Preparation.NONE if missing else Preparation.READY


# Create and edit


async def create_campaign(session: AsyncSession, context: AuthContext) -> Campaign:
    actor_id = context.user.id
    settings = await _get_settings(session, context.organisation_id)
    today = today_in(settings.timezone)
    campaign = Campaign(
        id=generate_id(),
        organisation_id=context.organisation_id,
        template=CampaignTemplate.BLANK,
        name="",
        description="",
        registration_enabled=True,
        opens_on=today,
        closes_on=today + DEFAULT_LENGTH,
        status=CampaignStatus.DRAFT,
        setup_step=0,
        first_step_access=FirstStepAccess.OPEN,
    )
    _add(session, campaign, actor_id)
    touch_campaign(campaign, actor_id)
    await session.flush()
    _add(
        session,
        CampaignRule(campaign_id=campaign.id, degrees=[], locations=[]),
        actor_id,
    )
    _record(
        session,
        context,
        campaign,
        AuditAction.CAMPAIGN_CREATED,
    )
    await session.commit()
    return campaign


async def create_direct_setup(
    session: AsyncSession, context: AuthContext, job: Job
) -> Campaign:
    """An empty, hidden campaign for people added to a job without one.

    The caller holds the lock of the job, so it never gets two. Does not commit.
    """
    actor_id = context.user.id
    campaign = Campaign(
        id=generate_id(),
        organisation_id=job.organisation_id,
        template=CampaignTemplate.BLANK,
        # Candidates see it in their emails
        name=job.title[:NAME_MAX_LENGTH],
        description="",
        is_direct=True,
        registration_enabled=False,
        status=CampaignStatus.DRAFT,
        setup_step=0,
        first_step_access=FirstStepAccess.APPROVAL,
    )
    _add(session, campaign, actor_id)
    touch_campaign(campaign, actor_id)
    await session.flush()
    link = CampaignJob(
        id=generate_id(),
        organisation_id=job.organisation_id,
        campaign_id=campaign.id,
        job_id=job.id,
        openings=None,
        status=CampaignJobStatus.ACTIVE,
        position=0,
    )
    _add(session, link, actor_id)
    rule = CampaignRule(campaign_id=campaign.id, degrees=[], locations=[])
    _add(session, rule, actor_id)
    await session.flush()
    _record(
        session,
        context,
        campaign,
        AuditAction.CAMPAIGN_CREATED,
        after={"is_direct": True, "job_id": job.id},
    )
    return campaign


async def open_direct_setup(
    session: AsyncSession, context: AuthContext, campaign: Campaign
) -> None:
    """Finalising is publishing here: there is no link and no date. No commit."""
    campaign.status = CampaignStatus.PUBLISHED
    campaign.published_at = datetime.now(UTC)
    await campaign_job_service.activate_jobs(session, campaign.id, context.user.id)
    touch_campaign(campaign, context.user.id)
    _record(
        session,
        context,
        campaign,
        AuditAction.CAMPAIGN_PUBLISHED,
        before={"status": CampaignStatus.DRAFT},
        after={"status": CampaignStatus.PUBLISHED},
    )


def reopen_direct_setup(campaign: Campaign, actor_id: str) -> None:
    """Reopened before anyone was in it, so it is a draft again. No commit."""
    campaign.status = CampaignStatus.DRAFT
    campaign.published_at = None
    touch_campaign(campaign, actor_id)


async def _check_direct_change(
    session: AsyncSession, campaign: Campaign, data: CampaignUpdate, details: set[str]
) -> None:
    """The setup of one job keeps that job, and has no name, dates or link."""
    if details:
        raise DirectSetupError
    if data.jobs is None:
        return
    current = await campaign_job_service.list_jobs_of(session, campaign.id)
    if [item.job_id for item in data.jobs] != [row.job.id for row in current] or any(
        item.status != CampaignJobStatus.ACTIVE for item in data.jobs
    ):
        raise DirectSetupError


async def update_campaign(
    session: AsyncSession, context: AuthContext, campaign_id: str, data: CampaignUpdate
) -> Campaign:
    """Save the details and jobs. A draft can be incomplete; publishing checks it."""
    campaign = await get_campaign(session, context, campaign_id, for_update=True)
    check_not_changed(campaign, data.updated_at)
    changes = {
        name: value
        for name, value in data.model_dump(
            exclude_unset=True, exclude={"updated_at", "jobs"}
        ).items()
        if getattr(campaign, name) != value
    }
    # The setup screen is only a bookmark, so it can always be saved
    details = changes.keys() - {"setup_step"}
    if (details or data.jobs is not None) and campaign.status == CampaignStatus.CLOSED:
        raise CampaignClosedError
    if campaign.is_direct:
        await _check_direct_change(session, campaign, data, details)
    if details and campaign.status != CampaignStatus.DRAFT:
        await _check_published_details(session, campaign, changes)
    if changes:
        for name, value in changes.items():
            setattr(campaign, name, value)
    if data.jobs is not None:
        await _save_jobs(session, campaign, data.jobs, context.user.id)
    if changes or data.jobs is not None:
        touch_campaign(campaign, context.user.id)
    await session.commit()
    return campaign


async def _save_jobs(
    session: AsyncSession,
    campaign: Campaign,
    items: Sequence[CampaignJobInput],
    actor_id: str,
) -> None:
    """Save the jobs, and keep the setup of each one with it."""
    before = await campaign_job_service.list_jobs_of(session, campaign.id)
    active_ids = {linked.link.id for linked in before if linked.is_active}
    removed = await campaign_job_service.save_campaign_jobs(
        session, campaign, items, actor_id
    )
    await _remove_job_setups(session, [row.link.id for row in removed], actor_id)
    jobs = await campaign_job_service.list_jobs_of(session, campaign.id)
    if campaign.status == CampaignStatus.DRAFT:
        return
    active = [linked for linked in jobs if linked.is_active]
    if not active:
        raise SetupFieldError("body.jobs", JobMessage.NONE)
    missing: list[MissingItem] = []
    for linked in active:
        missing += _find_missing_details(linked)
        # The setup of the others is checked whenever it changes
        if linked.link.id not in active_ids:
            missing += await _find_publish_problems(session, campaign, linked)
    if missing:
        raise SetupIncompleteError(data=missing_data(missing))


def read_needs(job: Job) -> tuple[object, ...]:
    """What AI bases the skills and questions on. A corrected title is not a new job."""
    return (
        job.description,
        tuple(job.requirements),
        job.experience_min,
        job.experience_max,
    )


async def get_monitoring(session: AsyncSession, campaign_id: str) -> str:
    steps = await list_campaign_steps(session, [campaign_id])
    return steps[0].monitoring if steps else Monitoring.SCREEN


async def _remove_job_setups(
    session: AsyncSession, campaign_job_ids: Collection[str], actor_id: str
) -> None:
    """Remove the setup of jobs that left the campaign, or that get a new one."""
    if not campaign_job_ids:
        return
    now = datetime.now(UTC)
    for model in (
        TestQuestion,
        InterviewQuestion,
        CampaignSkill,
        CampaignStep,
        CampaignApproval,
    ):
        await session.execute(
            update(model)
            .where(
                model.campaign_job_id.in_(campaign_job_ids),
                model.deleted_at.is_(None),
            )
            .values(deleted_at=now, deleted_by=actor_id, updated_by=actor_id)
            .execution_options(synchronize_session=False)
        )


async def _check_published_details(
    session: AsyncSession, campaign: Campaign, changes: dict[str, object]
) -> None:
    """After publishing, details must stay complete and fair to people who applied."""
    if "name" in changes and await _has_applications(session, campaign.id):
        raise DetailsLockedError
    name = changes.get("name", campaign.name)
    if len(str(name)) < NAME_MIN_LENGTH:
        raise SetupFieldError("body.name", CampaignMessage.NAME_MISSING)
    if not changes.keys() & {"opens_on", "closes_on"}:
        return
    opens_on = changes.get("opens_on", campaign.opens_on)
    closes_on = changes.get("closes_on", campaign.closes_on)
    if not isinstance(opens_on, date):
        raise SetupFieldError("body.opens_on", CampaignMessage.DATES_MISSING)
    if not isinstance(closes_on, date):
        raise SetupFieldError("body.closes_on", CampaignMessage.DATES_MISSING)
    if closes_on < opens_on:
        raise SetupFieldError("body.closes_on", CampaignMessage.CLOSES_BEFORE_OPENING)
    if "closes_on" in changes:
        settings = await _get_settings(session, campaign.organisation_id)
        if closes_on < today_in(settings.timezone):
            raise SetupFieldError("body.closes_on", CampaignMessage.CLOSES_IN_PAST)


async def request_suggestions(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    *,
    replace_edits: bool,
) -> BackgroundJob:
    """Queue the AI's skills. A skill that is suggested again keeps its rounds."""
    campaign, linked = await prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )
    if not await can_suggest(session, campaign, linked.link):
        raise SuggestionsNotAllowedError
    problems = campaign_job_service.find_problems(linked.job)
    if problems:
        raise SetupFieldError("jobs", f"{problems[0]}.")
    skills = await list_job_skills(session, linked.link.id)
    # Only a person leaves a name there
    if not replace_edits and any(skill.updated_by for skill in skills):
        raise EditsWouldBeLostError
    job = await job_service.add_job(
        session,
        kind=SUGGEST_SETUP_JOB,
        subject_type=CampaignJob.__tablename__,
        subject_id=linked.link.id,
        organisation_id=campaign.organisation_id,
        actor_id=context.user.id,
    )
    await session.commit()
    return job


async def request_preparation(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    *,
    replace_edits: bool,
) -> BackgroundJob:
    """Queue everything a job still needs before its final review.

    What is complete already stays. The person who asks is saved as the one who approved.
    """
    campaign, linked = await prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )
    if not await can_suggest(session, campaign, linked.link):
        raise SuggestionsNotAllowedError
    problems = campaign_job_service.find_problems(linked.job)
    if problems:
        raise SetupFieldError("jobs", f"{problems[0]}.")
    if not replace_edits:
        # AI writes incomplete rounds again, and replaces a plan that cannot work
        skills = await list_job_skills(session, linked.link.id)
        steps = await list_job_steps(session, linked.link.id)
        is_replaced = bool(
            round_utils.find_plan_problems(steps, skills)
            or round_utils.find_run_problems(steps)
        )
        incomplete = await find_round_problems(session, linked.link.id, steps, skills)
        if any(
            (step.edited_at or step.content_edited_at)
            and (is_replaced or incomplete[step.id])
            for step in steps
        ):
            raise EditsWouldBeLostError
    job = await job_service.add_job(
        session,
        kind=PREPARE_JOB,
        subject_type=CampaignJob.__tablename__,
        subject_id=linked.link.id,
        organisation_id=campaign.organisation_id,
        actor_id=context.user.id,
    )
    await session.commit()
    return job


async def can_suggest(
    session: AsyncSession, campaign: Campaign, link: CampaignJob
) -> bool:
    """Never for a job that people can be in with the current setup."""
    return (
        campaign.status != CampaignStatus.CLOSED
        and link.scoring_locked_at is None
        and link.finalised_at is None
        and not await must_stay_complete(session, campaign, link)
    )


# Skills, rules and steps


async def save_skills(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    data: SkillsUpdate,
) -> Campaign:
    actor_id = context.user.id
    campaign, linked = await prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=data.updated_at
    )
    link = linked.link
    saved = {skill.id: skill for skill in await list_job_skills(session, link.id)}
    _check_skills(data.skills, saved.keys())
    before = [_skill_values(skill) for skill in saved.values()]
    old_content = {skill.id: _skill_content(skill) for skill in saved.values()}

    kept_ids = {row.id for row in data.skills if row.id is not None}
    removed = [skill for skill in saved.values() if skill.id not in kept_ids]
    await remove_skills(session, removed, actor_id)
    # A free name for each renamed skill first, so that two skills can swap names
    for row in data.skills:
        if row.id and saved[row.id].name.lower() != row.name.lower():
            saved[row.id].name = row.id
    # Removed and old names must be free before the new ones are saved
    await session.flush()

    after: list[CampaignSkill] = []
    for position, row in enumerate(data.skills):
        skill = saved[row.id] if row.id else None
        if skill is None:
            skill = CampaignSkill(
                id=generate_id(),
                campaign_id=campaign.id,
                campaign_job_id=link.id,
                reason="",
                topics=[],
                score_guide=ScoreGuide().model_dump(),
            )
            _add(session, skill, actor_id)
        else:
            skill.mark_updated(actor_id)
        skill.name = row.name
        skill.need = row.need
        skill.weight = row.weight
        skill.position = position
        if row.topics is not None:
            skill.topics = row.topics
        if row.proof is not None:
            skill.proof = row.proof
        if row.score_guide is not None:
            skill.score_guide = row.score_guide.model_dump()
        after.append(skill)
    await session.flush()

    if [_skill_values(skill) for skill in after] != before:
        await remove_approval(
            session, campaign.id, link.id, ApprovalPart.SKILLS, actor_id
        )
        await apply_skill_changes(
            session,
            campaign,
            link,
            changed_ids={
                skill.id
                for skill in after
                if skill.id in old_content
                and _skill_content(skill) != old_content[skill.id]
            },
            removed_ids={skill.id for skill in removed},
            actor_id=actor_id,
        )
    await _check_published_setup(session, campaign, linked)
    await campaign_job_service.copy_setup_skills(session, linked.job, after, actor_id)
    touch_campaign(campaign, actor_id)
    await session.commit()
    return campaign


def _skill_values(skill: CampaignSkill) -> tuple[object, ...]:
    """What a person approves. A difference removes the approval."""
    return skill.id, str(skill.need), skill.weight, _skill_content(skill)


def _skill_content(skill: CampaignSkill) -> tuple[object, ...]:
    """What the content of a round is based on."""
    guide = ScoreGuide.model_validate(skill.score_guide or {})
    proof = str(skill.proof) if skill.proof else None
    return skill.name, tuple(skill.topics), proof, guide


def _check_skills(skills: Sequence[SkillInput], saved_ids: Collection[str]) -> None:
    names: set[str] = set()
    used_ids: set[str] = set()
    for index, row in enumerate(skills):
        field = f"body.skills.{index}"
        if row.id is not None:
            if row.id not in saved_ids:
                raise SetupFieldError(f"{field}.id", CampaignMessage.SKILL_UNKNOWN)
            if row.id in used_ids:
                raise SetupFieldError(f"{field}.id", CampaignMessage.SKILL_REPEATED)
            used_ids.add(row.id)
        if find_blocked_word(row.name) is not None:
            raise SetupFieldError(f"{field}.name", CampaignMessage.BLOCKED_SKILL)
        if row.name.lower() in names:
            raise SetupFieldError(f"{field}.name", CampaignMessage.SKILL_REPEATED)
        names.add(row.name.lower())


async def remove_skills(
    session: AsyncSession, skills: Sequence[CampaignSkill], actor_id: str | None
) -> None:
    """Remove skills together with the questions that are scored on them."""
    if not skills:
        return
    now = datetime.now(UTC)
    for question in (TestQuestion, InterviewQuestion):
        await session.execute(
            update(question)
            .where(
                question.skill_id.in_([skill.id for skill in skills]),
                question.deleted_at.is_(None),
            )
            .values(deleted_at=now, deleted_by=actor_id, updated_by=actor_id)
            .execution_options(synchronize_session=False)
        )
    for skill in skills:
        skill.mark_deleted(actor_id)
    # A new skill may get the name of a removed one
    await session.flush()


async def save_rules(
    session: AsyncSession, context: AuthContext, campaign_id: str, data: RulesUpdate
) -> Campaign:
    """Save who can apply. Still possible after someone has started."""
    actor_id = context.user.id
    campaign = await prepare_change(
        session, context, campaign_id, updated_at=data.updated_at
    )
    rule = await get_rule(session, campaign.id)
    if rule is None:
        rule = CampaignRule(
            id=generate_id(), campaign_id=campaign.id, degrees=[], locations=[]
        )
        _add(session, rule, actor_id)
    changes = {
        name: value
        for name, value in data.model_dump(exclude={"updated_at"}).items()
        if getattr(rule, name) != value
    }
    if changes:
        for name, value in changes.items():
            setattr(rule, name, value)
        rule.mark_updated(actor_id)
        await remove_approval(session, campaign.id, None, ApprovalPart.RULES, actor_id)
        await session.flush()
        if campaign.status != CampaignStatus.DRAFT:
            # Imported here, because candidates imports this module
            from src.candidates import service as candidate_service

            await candidate_service.recheck_rules(session, campaign)
    # The person has just written them, so a second click would add nothing
    await add_approval(session, campaign, None, ApprovalPart.RULES, actor_id)
    touch_campaign(campaign, actor_id)
    await session.commit()
    return campaign


async def save_steps(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    data: StepsUpdate,
) -> Campaign:
    actor_id = context.user.id
    campaign, linked = await prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=data.updated_at
    )
    link = linked.link
    saved = await list_job_steps(session, link.id)
    skills = await list_job_skills(session, link.id)
    matches = _match_steps(data.steps, saved, {skill.id for skill in skills})
    before = [_step_values(step) for step in saved]
    # One choice for the whole campaign, so a new round gets it too
    monitoring = await get_monitoring(session, campaign.id)
    is_live = await must_stay_complete(session, campaign, link)

    after: list[CampaignStep] = []
    emptied: list[str] = []
    for position, (row, step) in enumerate(zip(data.steps, matches, strict=True)):
        if step is None:
            step = CampaignStep(
                id=generate_id(),
                campaign_id=campaign.id,
                campaign_job_id=link.id,
                kind=row.kind,
                name=KIND_NAMES[row.kind],
                reason="",
                skill_ids=[],
                topics=[],
                content={},
                interview_setup=round_utils.new_interview_setup(row.kind),
                edited_at=datetime.now(UTC),
                position=position,
                minutes=row.minutes,
                weight=row.weight,
                pass_mark=row.pass_mark,
                monitoring=monitoring,
                notice_version=1,
            )
            _add(session, step, actor_id)
        elif step.kind != row.kind:
            await _check_step_unused(session, step)
            emptied.append(step.id)
            step.kind = row.kind
            step.content = {}
            step.interview_setup = round_utils.new_interview_setup(row.kind)
            step.content_edited_at = None
            step.reason = ""
        old = _step_values(step)
        old_content = _step_content(step)
        if row.name is not None:
            step.name = row.name
        if row.skill_ids is not None:
            step.skill_ids = list(dict.fromkeys(row.skill_ids))
        if row.topics is not None:
            step.topics = row.topics
        step.position = position
        step.minutes = row.minutes
        step.weight = FULL_SHARE if len(data.steps) == 1 else row.weight
        step.pass_mark = row.pass_mark
        if step.id in emptied or (_step_content(step) != old_content and not is_live):
            step.approved_at = step.approved_by = None
        if step.id in emptied or _step_values(step) != old:
            step.edited_at = datetime.now(UTC)
            step.mark_updated(actor_id)
        after.append(step)
    kept_ids = {step.id for step in after}
    for step in saved:
        if step.id not in kept_ids:
            await _check_step_unused(session, step)
            emptied.append(step.id)
            step.mark_deleted(actor_id)
    await remove_round_content(session, emptied, actor_id)
    await session.flush()

    if [_step_values(step) for step in after] != before:
        await remove_approval(
            session, campaign.id, link.id, ApprovalPart.STEPS, actor_id
        )
    await _check_published_setup(session, campaign, linked)
    touch_campaign(campaign, actor_id)
    await session.commit()
    return campaign


def _match_steps(
    rows: Sequence[StepInput], saved: Sequence[CampaignStep], skill_ids: Collection[str]
) -> list[CampaignStep | None]:
    """The saved round of each sent one, or None for a new round."""
    by_id = {step.id: step for step in saved}
    used = {row.id for row in rows if row.id is not None}
    matches: list[CampaignStep | None] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        field = f"body.steps.{index}"
        for number, skill_id in enumerate(row.skill_ids or []):
            if skill_id not in skill_ids:
                raise SetupFieldError(
                    f"{field}.skill_ids.{number}", CampaignMessage.SKILL_UNKNOWN
                )
        if row.id is not None:
            if row.id not in by_id:
                raise SetupFieldError(f"{field}.id", CampaignMessage.STEP_UNKNOWN)
            if row.id in seen:
                raise SetupFieldError(f"{field}.id", CampaignMessage.STEP_REPEATED)
            seen.add(row.id)
            matches.append(by_id[row.id])
            continue
        # A client that sends neither ID nor name means the saved round of this kind
        same_kind = [step for step in saved if step.kind == row.kind]
        if row.name is None and len(same_kind) == 1 and same_kind[0].id not in used:
            used.add(same_kind[0].id)
            matches.append(same_kind[0])
        else:
            matches.append(None)
    return matches


def _step_content(step: CampaignStep) -> tuple[object, ...]:
    """What the content of a round is based on."""
    return str(step.kind), step.name, tuple(step.skill_ids), tuple(step.topics)


def _step_values(step: CampaignStep) -> tuple[object, ...]:
    """What a person approves in the plan. A difference removes the approval."""
    return (
        step.id,
        step.position,
        step.minutes,
        step.weight,
        step.pass_mark,
        _step_content(step),
    )


async def _check_step_unused(session: AsyncSession, step: CampaignStep) -> None:
    """Nobody may be left waiting at a step that no longer exists."""
    in_use = await session.scalar(
        select(
            exists().where(
                Application.campaign_job_id == step.campaign_job_id,
                Application.current_step_id == step.id,
                Application.stage.not_in(FINAL_STAGES),
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
        )
    )
    if in_use:
        raise StepInUseError


# Approvals


async def _prepare_approval(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    part: ApprovalPart,
    *,
    updated_at: datetime | None,
) -> tuple[Campaign, LinkedJob | None]:
    """Lock the campaign. All jobs share the rules, so these have no job."""
    if part == ApprovalPart.RULES:
        campaign = await prepare_change(
            session, context, campaign_id, updated_at=updated_at
        )
        return campaign, None
    return await prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=updated_at
    )


def _approval_details(
    part: ApprovalPart, linked: LinkedJob | None
) -> dict[str, object]:
    return {"part": part, "job_id": linked.job.id if linked else None}


async def approve_part(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    part: ApprovalPart,
    *,
    updated_at: datetime | None,
) -> Campaign:
    campaign, linked = await _prepare_approval(
        session, context, campaign_id, job_id, part, updated_at=updated_at
    )
    link_id = linked.link.id if linked else None
    if link_id is not None and part == ApprovalPart.SKILLS:
        weights = [row.weight for row in await list_job_skills(session, link_id)]
        _check_shares(part, weights, CampaignMessage.SKILLS_MISSING)
    elif link_id is not None:
        problems = round_utils.find_plan_problems(
            await list_job_steps(session, link_id),
            await list_job_skills(session, link_id),
        )
        if problems:
            raise SetupFieldError(part, f"{problems[0]}.")

    if await add_approval(session, campaign, link_id, part, context.user.id):
        _record(
            session,
            context,
            campaign,
            AuditAction.PART_APPROVED,
            after=_approval_details(part, linked),
        )
        touch_campaign(campaign, context.user.id)
    await session.commit()
    return campaign


def _check_shares(part: ApprovalPart, weights: Sequence[int], empty: str) -> None:
    if not weights:
        raise SetupFieldError(part, empty)
    if sum(weights) != FULL_SHARE:
        raise SetupFieldError(part, _shares_error(sum(weights)))


async def reopen_part(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    part: ApprovalPart,
) -> Campaign:
    campaign, linked = await _prepare_approval(
        session, context, campaign_id, job_id, part, updated_at=None
    )
    link_id = linked.link.id if linked else None
    if await _get_approval(session, campaign.id, link_id, part) is not None:
        await remove_approval(session, campaign.id, link_id, part, context.user.id)
        _record(
            session,
            context,
            campaign,
            AuditAction.APPROVAL_REMOVED,
            before=_approval_details(part, linked),
        )
        touch_campaign(campaign, context.user.id)
    await session.commit()
    return campaign


# Monitoring and reviewers


async def set_monitoring(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    monitoring: Monitoring,
) -> Campaign:
    """Set the same choice for every step of every job.

    People who start later read a new notice.
    """
    campaign = await prepare_change(session, context, campaign_id)
    steps = await list_campaign_steps(session, [campaign.id])
    if not steps:
        raise NoStepsError
    before = steps[0].monitoring
    changed = [step for step in steps if step.monitoring != monitoring]
    for step in changed:
        step.monitoring = monitoring
        step.notice_version += 1
        step.mark_updated(context.user.id)
    if changed:
        _record(
            session,
            context,
            campaign,
            AuditAction.MONITORING_CHANGED,
            before={"monitoring": before},
            after={"monitoring": monitoring},
        )
        touch_campaign(campaign, context.user.id)
    await session.commit()
    return campaign


async def read_notice(
    session: AsyncSession, context: AuthContext, campaign_id: str, job_id: str | None
) -> CampaignNotice:
    """The exact words that candidates read before applying and before each step."""
    campaign = await get_campaign(session, context, campaign_id)
    linked = await campaign_job_service.find_job(session, campaign.id, job_id)
    settings = await _get_settings(session, campaign.organisation_id)
    steps = await list_job_steps(session, linked.link.id)
    organisation_name = context.organisation.name if context.organisation else ""
    return CampaignNotice(
        data_notice=build_data_notice(
            organisation_name=organisation_name,
            retention_days=settings.retention_days,
            has_interview=any(step.kind == StepKind.INTERVIEW for step in steps),
        ),
        steps=[
            StepNotice(
                step_id=step.id,
                kind=StepKind(step.kind),
                notice=build_monitoring_notice(
                    kind=StepKind(step.kind),
                    monitoring=Monitoring(step.monitoring),
                    version=step.notice_version,
                    has_camera_checks=proctoring_utils.is_ticked_in_round(
                        step.interview_setup
                    ),
                ),
            )
            for step in steps
        ],
    )


def _reviewer_memberships(organisation_id: str) -> Select[tuple[str]]:
    """The owner, and memberships whose roles allow rating while the module is on."""
    by_role = (
        select(MembershipRole.membership_id)
        .join(OrganisationRole, OrganisationRole.id == MembershipRole.role_id)
        .join(RolePermission, RolePermission.role_id == OrganisationRole.id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .outerjoin(
            MembershipModule,
            and_(
                MembershipModule.module_id == Permission.module_id,
                MembershipModule.membership_id == MembershipRole.membership_id,
                MembershipModule.deleted_at.is_(None),
            ),
        )
        .where(
            MembershipRole.organisation_id == organisation_id,
            MembershipRole.deleted_at.is_(None),
            OrganisationRole.deleted_at.is_(None),
            RolePermission.deleted_at.is_(None),
            Permission.deleted_at.is_(None),
            Permission.code.in_(REVIEWER_PERMISSIONS),
            MembershipModule.is_enabled.is_not(False),
        )
    )
    return select(Membership.id).where(
        Membership.organisation_id == organisation_id,
        or_(Membership.is_owner, Membership.id.in_(by_role)),
    )


async def list_reviewer_options(
    session: AsyncSession, organisation_id: str
) -> list[ReviewerOption]:
    """Active teammates who can be chosen to rate candidates."""
    rows = await session.execute(
        select(AppUser.id, AppUser.name, OrganisationRole.name)
        .join(Membership, Membership.user_id == AppUser.id)
        # The owner may have no role
        .outerjoin(
            MembershipRole,
            and_(
                MembershipRole.membership_id == Membership.id,
                MembershipRole.deleted_at.is_(None),
            ),
        )
        .outerjoin(
            OrganisationRole,
            and_(
                OrganisationRole.id == MembershipRole.role_id,
                OrganisationRole.deleted_at.is_(None),
            ),
        )
        .where(
            Membership.organisation_id == organisation_id,
            Membership.status == MembershipStatus.ACTIVE,
            Membership.deleted_at.is_(None),
            Membership.id.in_(_reviewer_memberships(organisation_id)),
            AppUser.is_active.is_(True),
            AppUser.deleted_at.is_(None),
        )
        .order_by(func.lower(AppUser.name), AppUser.id, OrganisationRole.name)
    )
    options: dict[str, ReviewerOption] = {}
    for user_id, name, role in rows:
        option = options.setdefault(
            user_id, ReviewerOption(id=user_id, name=name, roles=[])
        )
        if role is not None:
            option.roles.append(role)
    return list(options.values())


async def read_reviewer_options(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> list[ReviewerOption]:
    campaign = await get_campaign(session, context, campaign_id)
    return await list_reviewer_options(session, campaign.organisation_id)


async def set_reviewers(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    user_ids: Collection[str],
) -> Campaign:
    """Replace who can rate. Possible in every status, because reviews go on."""
    campaign = await get_campaign(session, context, campaign_id, for_update=True)
    wanted = set(user_ids)
    options = await list_reviewer_options(session, campaign.organisation_id)
    if wanted - {option.id for option in options}:
        raise SetupFieldError("body.user_ids", CampaignMessage.REVIEWER_UNKNOWN)
    saved = {
        row.user_id: row
        for row in await session.scalars(
            select(CampaignReviewer).where(
                CampaignReviewer.campaign_id == campaign.id,
                CampaignReviewer.deleted_at.is_(None),
            )
        )
    }
    if wanted != saved.keys():
        for user_id in saved.keys() - wanted:
            saved[user_id].mark_deleted(context.user.id)
        for user_id in wanted - saved.keys():
            _add(
                session,
                CampaignReviewer(campaign_id=campaign.id, user_id=user_id),
                context.user.id,
            )
        _record(
            session,
            context,
            campaign,
            AuditAction.REVIEWERS_CHANGED,
            before={"user_ids": sorted(saved)},
            after={"user_ids": sorted(wanted)},
        )
        touch_campaign(campaign, context.user.id)
    await session.commit()
    return campaign


# Publish


async def find_missing(session: AsyncSession, campaign: Campaign) -> list[MissingItem]:
    """Everything that still blocks publishing, each with the screen that fixes it."""
    missing: list[MissingItem] = []
    if campaign.is_direct:
        # No link, no dates and no rules, only the job
        for linked in await campaign_job_service.list_jobs_of(session, campaign.id):
            missing += await _find_publish_problems(session, campaign, linked)
        return missing

    def add(step: SetupStep, text: str) -> None:
        missing.append(MissingItem(step=step, job_id=None, text=text))

    settings = await _get_settings(session, campaign.organisation_id)
    if len(campaign.name.strip()) < NAME_MIN_LENGTH:
        add(SetupStep.JOB, "Add a campaign name")
    jobs = [
        linked
        for linked in await campaign_job_service.list_jobs_of(session, campaign.id)
        if linked.is_active
    ]
    if not jobs:
        add(SetupStep.JOB, "Add at least one job")
    if campaign.opens_on is None or campaign.closes_on is None:
        add(SetupStep.JOB, "Add the opening and closing dates")
    elif campaign.closes_on < campaign.opens_on:
        add(SetupStep.JOB, "Choose a closing date after the opening date")
    elif campaign.closes_on < today_in(settings.timezone):
        add(SetupStep.JOB, "Choose a closing date that has not passed")
    rule = await get_rule(session, campaign.id)
    if (
        # Without a rule everyone can apply, and there is nothing to approve
        describe_rules(rule)
        and await _get_approval(session, campaign.id, None, ApprovalPart.RULES) is None
    ):
        add(SetupStep.SUGGESTIONS, "Approve who can apply")

    # An inactive job can wait until it is made active
    for linked in jobs:
        missing += await _find_publish_problems(session, campaign, linked)
    return missing


def _missing_for(linked: LinkedJob, step: SetupStep, text: str) -> MissingItem:
    title = linked.job.title.strip() or "New job"
    return MissingItem(step=step, job_id=linked.job.id, text=f"{title}: {text}")


def _find_missing_details(linked: LinkedJob) -> list[MissingItem]:
    return [
        _missing_for(linked, SetupStep.JOB, problem)
        for problem in campaign_job_service.find_problems(linked.job)
    ]


async def _find_publish_problems(
    session: AsyncSession, campaign: Campaign, linked: LinkedJob
) -> list[MissingItem]:
    """What stops one job from being opened to candidates."""
    if linked.link.finalised_at is not None:
        missing = _find_missing_details(linked)
    elif not campaign.is_direct:
        # Prepared in the campaign itself, before jobs had their own setup
        return [
            _missing_for(
                linked,
                SetupStep.JOB,
                "Finish the setup of this job in Openings, then update it here",
            )
        ]
    else:
        missing = await find_missing_setup(session, linked) or [
            _missing_for(linked, SetupStep.REVIEW, "Finalise this job")
        ]
    return missing + await find_run_problems(session, linked)


async def find_run_problems(
    session: AsyncSession, linked: LinkedJob
) -> list[MissingItem]:
    """The rounds that candidates cannot take on Verviq today."""
    steps = await list_job_steps(session, linked.link.id)
    return [
        _missing_for(linked, SetupStep.ROUNDS, problem)
        for problem in round_utils.find_run_problems(steps)
    ]


async def find_missing_setup(
    session: AsyncSession, linked: LinkedJob
) -> list[MissingItem]:
    """Everything that still blocks finalising one job, in the order of the screens."""
    link_id = linked.link.id
    skills = await list_job_skills(session, link_id)
    steps = await list_job_steps(session, link_id)
    approved = await _list_approved_parts(session, link_id)
    missing = _find_missing_details(linked)

    total = sum(skill.weight for skill in skills)
    if not skills:
        missing.append(
            _missing_for(linked, SetupStep.SUGGESTIONS, "Add at least one skill")
        )
    elif total != FULL_SHARE:
        text = f"Make the shares of the skills {FULL_SHARE}%"
        missing.append(_missing_for(linked, SetupStep.SUGGESTIONS, text))
    elif ApprovalPart.SKILLS not in approved:
        missing.append(
            _missing_for(linked, SetupStep.SUGGESTIONS, "Approve the skills")
        )

    plan_problems = round_utils.find_plan_problems(steps, skills)
    if not plan_problems and ApprovalPart.STEPS not in approved:
        plan_problems = ["Approve the rounds"]
    missing += [
        _missing_for(linked, SetupStep.ROUNDS, problem) for problem in plan_problems
    ]

    round_problems = await find_round_problems(session, link_id, steps, skills)
    for step in steps:
        problems = round_problems[step.id]
        if not problems and step.approved_at is None:
            problems = ["Approve this round"]
        name = round_utils.quote_name(step)
        missing += [
            _missing_for(linked, SetupStep.QUESTIONS, f"{name}: {problem}")
            for problem in problems
        ]
    return missing


async def find_round_problems(
    session: AsyncSession,
    campaign_job_id: str,
    steps: Sequence[CampaignStep],
    skills: Sequence[CampaignSkill],
) -> dict[str, list[str]]:
    """What the content of each round still needs, by the ID of the round."""
    scored: dict[str, set[str]] = {step.id: set() for step in steps}
    for question in (TestQuestion, InterviewQuestion):
        rows = await session.execute(
            select(question.step_id, question.skill_id)
            .where(
                question.campaign_job_id == campaign_job_id,
                question.step_id.in_(scored),
                question.deleted_at.is_(None),
            )
            .distinct()
        )
        for step_id, skill_id in rows:
            scored[step_id].add(skill_id)
    asked_by: dict[str | None, list[str]] = {}
    for step_id, role in await session.execute(
        select(InterviewQuestion.step_id, InterviewQuestion.asked_by).where(
            InterviewQuestion.campaign_job_id == campaign_job_id,
            InterviewQuestion.step_id.in_(scored),
            InterviewQuestion.deleted_at.is_(None),
        )
    ):
        asked_by.setdefault(step_id, []).append(role)
    problems: dict[str, list[str]] = {}
    for step in steps:
        if step.kind not in QUESTION_KINDS:
            problems[step.id] = round_utils.find_content_problems(step, skills)
        elif not scored[step.id]:
            problems[step.id] = ["Add at least one question"]
        else:
            problems[step.id] = round_utils.find_uncovered(
                step, skills, scored[step.id]
            ) + round_utils.find_interviewer_problems(step, asked_by.get(step.id, []))
    return problems


async def _list_approved_parts(session: AsyncSession, campaign_job_id: str) -> set[str]:
    return set(
        await session.scalars(
            select(CampaignApproval.part).where(
                CampaignApproval.campaign_job_id == campaign_job_id,
                CampaignApproval.deleted_at.is_(None),
            )
        )
    )


async def _find_missing_content(
    session: AsyncSession, linked: LinkedJob
) -> list[MissingItem]:
    """What a candidate of a published job would miss after an edit."""
    missing: list[MissingItem] = []

    def add(step: SetupStep, text: str) -> None:
        missing.append(_missing_for(linked, step, text))

    skills = await list_job_skills(session, linked.link.id)
    steps = await list_job_steps(session, linked.link.id)
    if not skills:
        add(SetupStep.SUGGESTIONS, "Add at least one skill")
    elif sum(skill.weight for skill in skills) != FULL_SHARE:
        add(SetupStep.SUGGESTIONS, f"Make the shares of the skills {FULL_SHARE}%")
    if not steps:
        add(SetupStep.ROUNDS, "Add at least one round")
    elif sum(step.weight for step in steps) != FULL_SHARE:
        add(SetupStep.ROUNDS, f"Make the shares of the rounds {FULL_SHARE}%")
    for problem in round_utils.find_run_problems(steps):
        add(SetupStep.ROUNDS, problem)

    step_ids = [step.id for step in steps]
    tests = {
        step_id: (total, approved)
        for step_id, total, approved in await session.execute(
            select(
                TestQuestion.step_id,
                func.count(),
                func.count(TestQuestion.approved_at),
            )
            .where(
                TestQuestion.step_id.in_(step_ids), TestQuestion.deleted_at.is_(None)
            )
            .group_by(TestQuestion.step_id)
        )
    }
    interviews = set(
        await session.scalars(
            select(InterviewQuestion.step_id)
            .where(
                InterviewQuestion.step_id.in_(step_ids),
                InterviewQuestion.deleted_at.is_(None),
            )
            .distinct()
        )
    )
    for step in steps:
        name = round_utils.quote_name(step)
        if step.kind == StepKind.TEST:
            total, approved = tests.get(step.id, (0, 0))
            drafts = total - approved
            if total == 0:
                add(SetupStep.QUESTIONS, f"Add at least one question to {name}")
            elif drafts:
                noun = "question" if drafts == 1 else "questions"
                add(
                    SetupStep.QUESTIONS, f"Approve or discard {drafts} {noun} of {name}"
                )
        elif step.kind == StepKind.INTERVIEW:
            if step.id not in interviews:
                add(SetupStep.QUESTIONS, f"Add at least one question to {name}")
        else:
            for problem in round_utils.find_content_problems(step, skills):
                add(SetupStep.QUESTIONS, f"{name}: {problem}")
    return missing


def missing_data(missing: Sequence[MissingItem]) -> dict[str, object]:
    return {"missing": [item.model_dump(mode="json") for item in missing]}


async def _check_published_setup(
    session: AsyncSession, campaign: Campaign, linked: LinkedJob
) -> None:
    """Refuse an edit that leaves people of a published campaign with a broken step."""
    if not await must_stay_complete(session, campaign, linked.link):
        return
    missing = await _find_missing_content(session, linked)
    if missing:
        raise SetupIncompleteError(data=missing_data(missing))


async def read_missing(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> list[MissingItem]:
    campaign = await get_campaign(session, context, campaign_id)
    # Nothing blocks publishing once it is published
    if campaign.status != CampaignStatus.DRAFT:
        return []
    return await find_missing(session, campaign)


async def publish_campaign(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> Campaign:
    """Open the campaign. Every active job must be finalised and able to run."""
    # The lock keeps the setup unchanged between the check and the commit
    campaign = await get_campaign(session, context, campaign_id, for_update=True)
    if campaign.status != CampaignStatus.DRAFT:
        raise NotDraftError
    if campaign.is_direct:
        raise DirectSetupError(CampaignMessage.DIRECT_PUBLISH)
    missing = await find_missing(session, campaign)
    if missing:
        things = "thing" if len(missing) == 1 else "things"
        raise SetupIncompleteError(
            f"{len(missing)} {things} left before you can publish.",
            data=missing_data(missing),
        )
    campaign.status = CampaignStatus.PUBLISHED
    campaign.public_slug = secrets.token_urlsafe(SLUG_BYTES)
    campaign.published_at = datetime.now(UTC)
    await campaign_job_service.activate_jobs(session, campaign.id, context.user.id)
    touch_campaign(campaign, context.user.id)
    _record(
        session,
        context,
        campaign,
        AuditAction.CAMPAIGN_PUBLISHED,
        before={"status": CampaignStatus.DRAFT},
        after={"status": CampaignStatus.PUBLISHED},
    )
    await session.commit()
    return campaign


async def change_status(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    status: CampaignStatus,
) -> Campaign:
    """Pause, resume or close."""
    campaign = await get_campaign(session, context, campaign_id, for_update=True)
    before = CampaignStatus(campaign.status)
    if status not in STATUS_CHANGES[before]:
        raise StatusChangeError
    now = datetime.now(UTC)
    campaign.status = status
    if status == CampaignStatus.CLOSED:
        campaign.closed_at = now
    touch_campaign(campaign, context.user.id)
    _record(
        session,
        context,
        campaign,
        AuditAction.CAMPAIGN_STATUS_CHANGED,
        before={"status": before},
        after={"status": status},
    )
    # Only a paused campaign can become published here
    if status == CampaignStatus.PUBLISHED:
        await _tell_open_again(session, campaign, resumed_at=now, context=context)
    await session.commit()
    return campaign


async def _tell_open_again(
    session: AsyncSession,
    campaign: Campaign,
    *,
    resumed_at: datetime,
    context: AuthContext,
) -> None:
    """Write to people who can start or continue a step now that hiring goes on."""
    # Imported here, because messages imports modules that import this one
    from src.messages import service as message_service

    submitted = exists().where(
        Attempt.application_id == Application.id,
        Attempt.step_id == CampaignStep.id,
        Attempt.state == AttemptState.SUBMITTED,
        Attempt.deleted_at.is_(None),
    )
    unfinished = exists().where(
        Attempt.application_id == Application.id,
        Attempt.step_id == CampaignStep.id,
        Attempt.state != AttemptState.SUBMITTED,
        Attempt.deleted_at.is_(None),
    )
    second_try = exists().where(
        SecondTry.application_id == Application.id,
        SecondTry.step_id == CampaignStep.id,
        SecondTry.used_at.is_(None),
        SecondTry.deleted_at.is_(None),
    )
    left_out = exists().where(
        StepLeftOut.application_id == Application.id,
        StepLeftOut.step_id == CampaignStep.id,
        StepLeftOut.deleted_at.is_(None),
    )
    applications = await session.scalars(
        select(Application)
        .join(
            CampaignStep,
            and_(
                CampaignStep.campaign_job_id == Application.campaign_job_id,
                CampaignStep.id == Application.current_step_id,
                CampaignStep.deleted_at.is_(None),
            ),
        )
        .where(
            Application.campaign_id == campaign.id,
            Application.stage.in_(ROUND_STAGES),
            Application.on_hold.is_(False),
            Application.withdrawn_at.is_(None),
            Application.deleted_at.is_(None),
            ~left_out,
            or_(~submitted, unfinished, second_try),
        )
        .order_by(Application.id)
    )
    for application in applications.all():
        await message_service.queue_message(
            session,
            application=application,
            template=MessageTemplate.CAMPAIGN_OPEN_AGAIN,
            dedupe_key=(
                f"{MessageTemplate.CAMPAIGN_OPEN_AGAIN}:{application.id}:"
                f"{resumed_at.isoformat()}"
            ),
            actor_id=context.user.id,
        )


# Jobs that are picked from the openings


async def _find_source(
    session: AsyncSession, context: AuthContext, job_id: str
) -> tuple[Job, CampaignJob]:
    """Lock a job that is ready, and return it with its setup. Call it first of all.

    Everyone locks the job before a campaign, so two people never wait for each other.
    """
    job = await campaign_job_service.load_job(
        session, context.organisation_id, job_id, lock=True
    )
    if job.status == JobStatus.CLOSED:
        raise JobNotPickableError
    source = await campaign_job_service.find_ready_setup(session, job)
    if source is None or source.finalised_at is None:
        raise JobNotReadyError
    return job, source


async def _prepare_pick(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    updated_at: datetime,
) -> Campaign:
    campaign = await prepare_change(
        session, context, campaign_id, updated_at=updated_at
    )
    if campaign.is_direct:
        raise DirectSetupError
    return campaign


async def add_from_opening(
    session: AsyncSession, context: AuthContext, campaign_id: str, data: JobPick
) -> Campaign:
    """Add a job with its whole setup, so nobody has to review it again."""
    actor_id = context.user.id
    job, source = await _find_source(session, context, data.job_id)
    campaign = await _prepare_pick(session, context, campaign_id, data.updated_at)
    link = await campaign_job_service.link_job(session, campaign, job, actor_id)
    await _copy_from_job(session, campaign, source, link, actor_id)
    await _suggest_rule(session, campaign, source, actor_id)
    if campaign.status != CampaignStatus.DRAFT:
        missing = await _find_publish_problems(
            session, campaign, LinkedJob(link=link, job=job)
        )
        if missing:
            raise SetupIncompleteError(data=missing_data(missing))
        await campaign_job_service.activate_jobs(session, campaign.id, actor_id)
    _record(
        session,
        context,
        campaign,
        AuditAction.JOB_PICKED,
        after={"job_id": job.id},
    )
    touch_campaign(campaign, actor_id)
    await session.commit()
    return campaign


async def update_from_opening(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str,
    updated_at: datetime,
) -> Campaign:
    """Replace the setup of a job in a draft with the one the job has now."""
    actor_id = context.user.id
    job, source = await _find_source(session, context, job_id)
    campaign = await _prepare_pick(session, context, campaign_id, updated_at)
    linked = await campaign_job_service.find_job(session, campaign.id, job.id)
    if campaign.status != CampaignStatus.DRAFT:
        raise NotDraftError
    if linked.link.scoring_locked_at is not None:
        raise CampaignLockedError
    await _copy_from_job(session, campaign, source, linked.link, actor_id)
    _record(
        session,
        context,
        campaign,
        AuditAction.JOB_UPDATED_FROM_OPENING,
        after={"job_id": job.id},
    )
    touch_campaign(campaign, actor_id)
    await session.commit()
    return campaign


async def _copy_from_job(
    session: AsyncSession,
    campaign: Campaign,
    source: CampaignJob,
    link: CampaignJob,
    actor_id: str,
) -> None:
    """Give a job of a campaign its own copy of the job's setup, with the approvals."""
    # One choice for the whole campaign. Read before the old rounds are removed
    steps = await list_campaign_steps(session, [campaign.id])
    monitoring = steps[0].monitoring if steps else None
    await _remove_job_setups(session, [link.id], actor_id)
    skill_ids, step_ids = await _copy_setup(
        session, source.id, link, monitoring, actor_id
    )
    # The questions point to the skills and rounds
    await session.flush()
    await _copy_questions(session, source.id, link, skill_ids, step_ids, actor_id)
    approvals = await session.scalars(
        select(CampaignApproval).where(
            CampaignApproval.campaign_job_id == source.id,
            CampaignApproval.deleted_at.is_(None),
        )
    )
    for approval in approvals.all():
        _add(
            session,
            CampaignApproval(
                campaign_id=link.campaign_id,
                campaign_job_id=link.id,
                part=approval.part,
                approved_by=approval.approved_by,
                approved_at=approval.approved_at,
            ),
            actor_id,
        )
    link.suggestions_simulated = source.suggestions_simulated
    # The same time as in the job tells that this copy is up to date
    link.finalised_at = source.finalised_at
    link.finalised_by = source.finalised_by
    link.mark_updated(actor_id)
    await session.flush()


async def _copy_setup(
    session: AsyncSession,
    old_link_id: str,
    link: CampaignJob,
    monitoring: str | None,
    actor_id: str,
) -> tuple[dict[str, str], dict[str | None, str]]:
    """Copy the skills and rounds of a job. Returns the new ID for each old one.

    `monitoring` is the choice of the campaign. None: it has no rounds yet.
    """
    skill_ids: dict[str, str] = {}
    step_ids: dict[str | None, str] = {}
    for skill in await list_job_skills(session, old_link_id):
        skill_ids[skill.id] = generate_id()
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
                score_guide=skill.score_guide,
                position=skill.position,
            ),
            actor_id,
        )
    for step in await list_job_steps(session, old_link_id):
        step_ids[step.id] = generate_id()
        _add(
            session,
            CampaignStep(
                id=step_ids[step.id],
                campaign_id=link.campaign_id,
                campaign_job_id=link.id,
                kind=step.kind,
                name=step.name,
                reason=step.reason,
                skill_ids=[
                    skill_ids[row] for row in step.skill_ids if row in skill_ids
                ],
                topics=step.topics,
                content=copy_content(step.content, skill_ids),
                interview_setup=step.interview_setup,
                edited_at=step.edited_at,
                content_edited_at=step.content_edited_at,
                approved_at=step.approved_at,
                approved_by=step.approved_by,
                position=step.position,
                minutes=step.minutes,
                weight=step.weight,
                pass_mark=step.pass_mark,
                monitoring=monitoring or step.monitoring,
                notice_version=1,
            ),
            actor_id,
        )
    return skill_ids, step_ids


def copy_content(
    content: dict[str, Any], skill_ids: Mapping[str, str]
) -> dict[str, Any]:
    """The content of a round, with its scoring guide on the copied skills."""
    if not content:
        return {}
    criteria = [
        {**row, "skill_id": skill_ids[row["skill_id"]]}
        for row in content.get("criteria", [])
        if row["skill_id"] in skill_ids
    ]
    return {**content, "criteria": criteria}


async def _copy_questions(
    session: AsyncSession,
    old_link_id: str,
    link: CampaignJob,
    skill_ids: dict[str, str],
    step_ids: dict[str | None, str],
    actor_id: str,
) -> None:
    """Copy the questions. Test questions that a person approved stay approved."""
    test_questions = await session.scalars(
        select(TestQuestion).where(
            TestQuestion.campaign_job_id == old_link_id,
            TestQuestion.skill_id.in_(skill_ids),
            TestQuestion.step_id.in_(step_ids),
            TestQuestion.deleted_at.is_(None),
        )
    )
    for question in test_questions.all():
        _add(
            session,
            TestQuestion(
                campaign_id=link.campaign_id,
                campaign_job_id=link.id,
                skill_id=skill_ids[question.skill_id],
                step_id=step_ids[question.step_id],
                type=question.type,
                body=question.body,
                marks=question.marks,
                options=question.options,
                correct_option=question.correct_option,
                expected_points=question.expected_points,
                code=question.code,
                source=question.source,
                approved_by=question.approved_by,
                approved_at=question.approved_at,
                position=question.position,
            ),
            actor_id,
        )
    interview_questions = await session.scalars(
        select(InterviewQuestion).where(
            InterviewQuestion.campaign_job_id == old_link_id,
            InterviewQuestion.skill_id.in_(skill_ids),
            InterviewQuestion.step_id.in_(step_ids),
            InterviewQuestion.deleted_at.is_(None),
        )
    )
    for asked in interview_questions.all():
        _add(
            session,
            InterviewQuestion(
                campaign_id=link.campaign_id,
                campaign_job_id=link.id,
                skill_id=skill_ids[asked.skill_id],
                step_id=step_ids[asked.step_id],
                asked_by=asked.asked_by,
                body=asked.body,
                follow_up=asked.follow_up,
                expected_points=asked.expected_points,
                difficulty=asked.difficulty,
                answer_seconds=asked.answer_seconds,
                source=asked.source,
                position=asked.position,
            ),
            actor_id,
        )


async def _suggest_rule(
    session: AsyncSession, campaign: Campaign, source: CampaignJob, actor_id: str
) -> None:
    """Fill in who can apply with what AI read in the job. A person still approves it.

    Only in a draft where nobody chose anything yet.
    """
    if campaign.status != CampaignStatus.DRAFT:
        return
    suggested = await get_rule(session, source.campaign_id)
    rule = await get_rule(session, campaign.id)
    if suggested is None or (rule is not None and not is_empty_rule(rule)):
        return
    if await _get_approval(session, campaign.id, None, ApprovalPart.RULES) is not None:
        return
    if rule is None:
        rule = CampaignRule(id=generate_id(), campaign_id=campaign.id)
        _add(session, rule, actor_id)
    rule.degrees, rule.locations = suggested.degrees, suggested.locations
    rule.year_from, rule.year_to = suggested.year_from, suggested.year_to
    rule.min_marks = suggested.min_marks
    rule.min_experience = suggested.min_experience
    rule.mark_updated(actor_id)


def is_empty_rule(rule: CampaignRule) -> bool:
    return not (
        rule.degrees
        or rule.locations
        or any(
            value is not None
            for value in (
                rule.year_from,
                rule.year_to,
                rule.min_marks,
                rule.min_experience,
            )
        )
    )


# QR code and progress


async def read_qr(session: AsyncSession, context: AuthContext, campaign_id: str) -> str:
    campaign = await get_campaign(session, context, campaign_id)
    if campaign.public_slug is None:
        raise NotPublishedError
    return create_qr_svg(build_public_url(campaign.public_slug))


async def read_progress(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> CampaignProgress:
    campaign = await get_campaign(session, context, campaign_id)
    kinds = {step.kind for step in await list_campaign_steps(session, [campaign.id])}

    def finished(kind: StepKind):
        return exists().where(
            Attempt.application_id == Application.id,
            Attempt.step_id == CampaignStep.id,
            Attempt.state == AttemptState.SUBMITTED,
            Attempt.deleted_at.is_(None),
            CampaignStep.kind == kind,
        )

    people = (
        select(
            Application.stage,
            Application.source,
            Application.on_hold,
            finished(StepKind.TEST).label("tested"),
            finished(StepKind.INTERVIEW).label("interviewed"),
        )
        .where(
            Application.campaign_id == campaign.id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
        )
        .subquery()
    )
    # At most one row for each combination, however many people applied
    groups = await session.execute(select(*people.c, func.count()).group_by(*people.c))
    applied = tested = interviewed = on_hold = 0
    stages = dict.fromkeys(StageCounts.model_fields, 0)
    sources = dict.fromkeys(CandidateSource, 0)
    for stage, source, is_on_hold, was_tested, was_interviewed, count in groups:
        applied += count
        stages[stage] += count
        sources[CandidateSource(source)] += count
        tested += count if was_tested else 0
        interviewed += count if was_interviewed else 0
        on_hold += count if is_on_hold and stage not in FINAL_STAGES else 0
    applied_by_job = await campaign_job_service.count_applied(session, campaign.id)
    return CampaignProgress(
        applied=applied,
        tested=tested if StepKind.TEST in kinds else None,
        interviewed=interviewed if StepKind.INTERVIEW in kinds else None,
        selected=stages[Stage.SELECTED],
        on_hold=on_hold,
        stages=StageCounts(**stages),
        sources=sources,
        jobs=[
            JobCount(
                job_id=linked.job.id,
                title=linked.job.title,
                applied=applied_by_job.get(linked.job.id, 0),
            )
            for linked in await campaign_job_service.list_jobs_of(session, campaign.id)
        ],
    )
