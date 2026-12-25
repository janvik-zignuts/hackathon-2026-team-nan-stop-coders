import secrets
from collections.abc import Collection, Sequence
from datetime import UTC, date, datetime

from sqlalchemy import Select, and_, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.constants import AttemptState
from src.attempts.models import Attempt, SecondTry
from src.audit import service as audit_service
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.background_jobs import schemas as job_schemas
from src.background_jobs import service as job_service
from src.background_jobs.models import BackgroundJob
from src.campaigns.constants import (
    CAMPAIGN_TEMPLATES,
    COPY_PREFIX,
    DEFAULT_LENGTH,
    FULL_SHARE,
    NAME_MAX_LENGTH,
    NAME_MIN_LENGTH,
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
    SetupStep,
    StepKind,
)
from src.campaigns.exceptions import (
    CampaignChangedError,
    CampaignClosedError,
    CampaignLockedError,
    DetailsLockedError,
    NoStepsError,
    NotDraftError,
    NotPublishedError,
    SetupFieldError,
    SetupIncompleteError,
    StatusChangeError,
    StepInUseError,
)
from src.campaigns.models import (
    Campaign,
    CampaignApproval,
    CampaignReviewer,
    CampaignRule,
    CampaignSkill,
    CampaignStep,
)
from src.campaigns.schemas import (
    ApprovalRead,
    CampaignListItem,
    CampaignNotice,
    CampaignProgress,
    CampaignRead,
    CampaignSetup,
    CampaignUpdate,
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
from src.candidates.constants import FINAL_STAGES, CandidateSource, Stage
from src.candidates.models import Application
from src.exceptions import NotFoundError
from src.jobs import service as campaign_job_service
from src.jobs.schemas import JobCount
from src.messages.constants import MessageTemplate
from src.models import AuditedBase, generate_id
from src.organisations import service as organisation_service
from src.organisations.constants import MembershipStatus
from src.organisations.models import (
    Membership,
    MembershipModule,
    MembershipRole,
    OrganisationRole,
    OrganisationSettings,
    Permission,
    RolePermission,
)
from src.pagination import PaginationParams
from src.questions.models import InterviewQuestion, TestQuestion
from src.reviews.models import StepLeftOut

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


async def list_skills(session: AsyncSession, campaign_id: str) -> list[CampaignSkill]:
    rows = await session.scalars(
        select(CampaignSkill)
        .where(
            CampaignSkill.campaign_id == campaign_id,
            CampaignSkill.deleted_at.is_(None),
        )
        .order_by(CampaignSkill.position, CampaignSkill.created_at)
    )
    return list(rows)


async def list_steps(session: AsyncSession, campaign_id: str) -> list[CampaignStep]:
    """The hiring steps in order. The test, when there is one, comes first."""
    rows = await session.scalars(
        select(CampaignStep)
        .where(
            CampaignStep.campaign_id == campaign_id, CampaignStep.deleted_at.is_(None)
        )
        .order_by(CampaignStep.position)
    )
    return list(rows)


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
    updated_at: datetime | None,
) -> Campaign:
    """Lock the campaign for a change of its skills, steps or questions.

    Refused when someone else saved first, when the campaign is closed, and when the
    first candidate has started. Does not commit.
    """
    campaign = await _prepare_change(
        session, context, campaign_id, updated_at=updated_at
    )
    if campaign.scoring_locked_at is not None:
        raise CampaignLockedError
    return campaign


async def remove_approval(
    session: AsyncSession, campaign_id: str, part: ApprovalPart, actor_id: str | None
) -> None:
    """The one rule for edits: a changed part must be approved again."""
    approval = await _get_approval(session, campaign_id, part)
    if approval is not None:
        approval.mark_deleted(actor_id)


# Shared parts of this module


async def _prepare_change(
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
    session: AsyncSession, campaign_id: str, part: ApprovalPart
) -> CampaignApproval | None:
    return await session.scalar(
        select(CampaignApproval).where(
            CampaignApproval.campaign_id == campaign_id,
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

    rows, total = await organisation_service.fetch_page(session, query, page)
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


def _count_openings(jobs: Sequence[campaign_job_service.LinkedJob]) -> int:
    return sum(linked.openings for linked in jobs if linked.is_active)


async def read_campaign(
    session: AsyncSession, context: AuthContext, campaign: Campaign
) -> CampaignRead:
    """The campaign as this person may see it."""
    steps = await list_steps(session, campaign.id)
    rule = await get_rule(session, campaign.id)
    jobs = await campaign_job_service.list_jobs_of(session, campaign.id)
    setup = None
    if "campaigns.update" in context.permissions:
        setup = await _read_setup(session, campaign, steps, rule)
    return CampaignRead(
        id=campaign.id,
        name=campaign.name,
        template=CampaignTemplate(campaign.template),
        description=campaign.description,
        jobs=await campaign_job_service.read_campaign_jobs(session, campaign.id, jobs),
        openings=_count_openings(jobs),
        opens_on=campaign.opens_on,
        closes_on=campaign.closes_on,
        registration_enabled=campaign.registration_enabled,
        status=CampaignStatus(campaign.status),
        created_at=campaign.created_at,
        steps=[StepRead.model_validate(step) for step in steps],
        rules_in_words=describe_rules(rule),
        setup=setup,
    )


async def _read_setup(
    session: AsyncSession,
    campaign: Campaign,
    steps: Sequence[CampaignStep],
    rule: CampaignRule | None,
) -> CampaignSetup:
    skills = await list_skills(session, campaign.id)
    approvals = await session.execute(
        select(CampaignApproval, AppUser.name)
        .join(AppUser, AppUser.id == CampaignApproval.approved_by)
        .where(
            CampaignApproval.campaign_id == campaign.id,
            CampaignApproval.deleted_at.is_(None),
        )
        .order_by(CampaignApproval.approved_at)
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
    job = await session.scalar(
        select(BackgroundJob)
        .where(
            BackgroundJob.kind == SUGGEST_SETUP_JOB,
            BackgroundJob.subject_id == campaign.id,
            BackgroundJob.organisation_id == campaign.organisation_id,
            BackgroundJob.deleted_at.is_(None),
        )
        .order_by(BackgroundJob.created_at.desc())
        .limit(1)
    )
    return CampaignSetup(
        setup_step=campaign.setup_step,
        first_step_access=FirstStepAccess(campaign.first_step_access),
        skills=[SkillRead.model_validate(skill) for skill in skills],
        rules=RuleRead.model_validate(rule) if rule is not None else RuleRead(),
        approvals=[
            ApprovalRead(
                part=ApprovalPart(approval.part),
                approved_by=PersonRead(id=approval.approved_by, name=name),
                approved_at=approval.approved_at,
            )
            for approval, name in approvals
        ],
        monitoring=Monitoring(steps[0].monitoring) if steps else None,
        reviewers=[PersonRead(id=user_id, name=name) for user_id, name in reviewers],
        public_slug=campaign.public_slug,
        public_url=(
            build_public_url(campaign.public_slug) if campaign.public_slug else None
        ),
        copied_from_id=campaign.copied_from_id,
        published_at=campaign.published_at,
        closed_at=campaign.closed_at,
        is_locked=campaign.scoring_locked_at is not None,
        has_applications=await _has_applications(session, campaign.id),
        suggestions_simulated=campaign.suggestions_simulated,
        suggestion_job=(
            job_schemas.JobRead.model_validate(job) if job is not None else None
        ),
        updated_at=campaign.updated_at,
    )


# Create and edit


async def create_campaign(
    session: AsyncSession, context: AuthContext, template: CampaignTemplate
) -> Campaign:
    actor_id = context.user.id
    settings = await _get_settings(session, context.organisation_id)
    today = today_in(settings.timezone)
    defaults = next(row for row in CAMPAIGN_TEMPLATES if row.code == template)
    campaign = Campaign(
        id=generate_id(),
        organisation_id=context.organisation_id,
        template=template,
        name="",
        description="",
        registration_enabled=True,
        opens_on=today,
        closes_on=today + DEFAULT_LENGTH,
        status=CampaignStatus.DRAFT,
        setup_step=0,
        first_step_access=FirstStepAccess.OPEN,
        suggestions_simulated=False,
    )
    _add(session, campaign, actor_id)
    touch_campaign(campaign, actor_id)
    await session.flush()
    for position, step in enumerate(defaults.steps):
        _add(
            session,
            CampaignStep(
                campaign_id=campaign.id,
                kind=step.kind,
                position=position,
                minutes=step.minutes,
                weight=step.weight,
                pass_mark=step.pass_mark,
                monitoring=Monitoring.SCREEN,
                notice_version=1,
            ),
            actor_id,
        )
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
        after={"template": template},
    )
    await session.commit()
    return campaign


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
    if details and campaign.status != CampaignStatus.DRAFT:
        await _check_published_details(session, campaign, changes)
    if changes:
        for name, value in changes.items():
            setattr(campaign, name, value)
    if data.jobs is not None:
        await campaign_job_service.save_campaign_jobs(
            session, campaign, data.jobs, context.user.id
        )
    if changes or data.jobs is not None:
        touch_campaign(campaign, context.user.id)
    await session.commit()
    return campaign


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
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> BackgroundJob:
    """Queue the AI suggestions. They replace the skills, rules, steps and questions."""
    campaign = await prepare_setup_change(
        session, context, campaign_id, updated_at=None
    )
    # People may already have applied to a published campaign with the current setup
    if campaign.status != CampaignStatus.DRAFT:
        raise NotDraftError
    problems = campaign_job_service.find_problems(
        await campaign_job_service.list_jobs_of(session, campaign.id)
    )
    if problems:
        raise SetupFieldError("jobs", f"{problems[0]}.")
    job = await job_service.add_job(
        session,
        kind=SUGGEST_SETUP_JOB,
        subject_type=Campaign.__tablename__,
        subject_id=campaign.id,
        organisation_id=campaign.organisation_id,
        actor_id=context.user.id,
    )
    await session.commit()
    return job


# Skills, rules and steps


async def save_skills(
    session: AsyncSession, context: AuthContext, campaign_id: str, data: SkillsUpdate
) -> Campaign:
    actor_id = context.user.id
    campaign = await prepare_setup_change(
        session, context, campaign_id, updated_at=data.updated_at
    )
    saved = {skill.id: skill for skill in await list_skills(session, campaign.id)}
    _check_skills(data.skills, saved.keys())
    before = [_skill_values(skill) for skill in saved.values()]

    kept_ids = {row.id for row in data.skills if row.id is not None}
    removed = [skill for skill in saved.values() if skill.id not in kept_ids]
    await _remove_skills(session, removed, actor_id)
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
                reason="",
                score_guide=ScoreGuide().model_dump(),
            )
            _add(session, skill, actor_id)
        else:
            skill.mark_updated(actor_id)
        skill.name = row.name
        skill.need = row.need
        skill.weight = row.weight
        skill.position = position
        if row.score_guide is not None:
            skill.score_guide = row.score_guide.model_dump()
        after.append(skill)
    await session.flush()

    if [_skill_values(skill) for skill in after] != before:
        await remove_approval(session, campaign.id, ApprovalPart.SKILLS, actor_id)
    await _check_published_setup(session, campaign)
    touch_campaign(campaign, actor_id)
    await session.commit()
    return campaign


def _skill_values(skill: CampaignSkill) -> tuple[object, ...]:
    """What a person approves. A difference removes the approval."""
    guide = ScoreGuide.model_validate(skill.score_guide or {})
    return skill.id, skill.name, str(skill.need), skill.weight, guide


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


async def _remove_skills(
    session: AsyncSession, skills: Sequence[CampaignSkill], actor_id: str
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


async def save_rules(
    session: AsyncSession, context: AuthContext, campaign_id: str, data: RulesUpdate
) -> Campaign:
    """Save who can apply. Still possible after someone has started."""
    actor_id = context.user.id
    campaign = await _prepare_change(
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
        await remove_approval(session, campaign.id, ApprovalPart.RULES, actor_id)
        await session.flush()
        if campaign.status != CampaignStatus.DRAFT:
            # Imported here, because candidates imports this module
            from src.candidates import service as candidate_service

            await candidate_service.recheck_rules(session, campaign)
    touch_campaign(campaign, actor_id)
    await session.commit()
    return campaign


async def save_steps(
    session: AsyncSession, context: AuthContext, campaign_id: str, data: StepsUpdate
) -> Campaign:
    actor_id = context.user.id
    campaign = await prepare_setup_change(
        session, context, campaign_id, updated_at=data.updated_at
    )
    saved = {step.kind: step for step in await list_steps(session, campaign.id)}
    before = {_step_values(step) for step in saved.values()}
    # One choice for the whole campaign, so a new step gets it too
    monitoring = next(
        (step.monitoring for step in saved.values()), str(Monitoring.SCREEN)
    )

    wanted = sorted(data.steps, key=lambda step: step.kind != StepKind.TEST)
    after: list[CampaignStep] = []
    for position, row in enumerate(wanted):
        step = saved.get(row.kind)
        if step is None:
            step = CampaignStep(
                id=generate_id(),
                campaign_id=campaign.id,
                kind=row.kind,
                monitoring=monitoring,
                notice_version=1,
            )
            _add(session, step, actor_id)
        else:
            step.mark_updated(actor_id)
        step.position = position
        step.minutes = row.minutes
        step.weight = FULL_SHARE if len(wanted) == 1 else row.weight
        step.pass_mark = row.pass_mark
        after.append(step)
    kinds = {row.kind for row in wanted}
    for step in saved.values():
        if step.kind not in kinds:
            await _check_step_unused(session, step)
            step.mark_deleted(actor_id)
    await session.flush()

    if {_step_values(step) for step in after} != before:
        await remove_approval(session, campaign.id, ApprovalPart.STEPS, actor_id)
    await _check_published_setup(session, campaign)
    touch_campaign(campaign, actor_id)
    await session.commit()
    return campaign


def _step_values(step: CampaignStep) -> tuple[object, ...]:
    """What a person approves. A difference removes the approval."""
    return str(step.kind), step.minutes, step.weight, step.pass_mark


async def _check_step_unused(session: AsyncSession, step: CampaignStep) -> None:
    """Nobody may be left waiting at a step that no longer exists."""
    in_use = await session.scalar(
        select(
            exists().where(
                Application.campaign_id == step.campaign_id,
                Application.stage == step.kind,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
        )
    )
    if in_use:
        raise StepInUseError


# Approvals


async def approve_part(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    part: ApprovalPart,
    *,
    updated_at: datetime | None,
) -> Campaign:
    prepare = _prepare_change if part == ApprovalPart.RULES else prepare_setup_change
    campaign = await prepare(session, context, campaign_id, updated_at=updated_at)
    if part == ApprovalPart.SKILLS:
        weights = [row.weight for row in await list_skills(session, campaign.id)]
        _check_shares(part, weights, CampaignMessage.SKILLS_MISSING)
    elif part == ApprovalPart.STEPS:
        weights = [row.weight for row in await list_steps(session, campaign.id)]
        _check_shares(part, weights, CampaignMessage.STEPS_MISSING)

    # A second click keeps the first approval
    if await _get_approval(session, campaign.id, part) is None:
        approval = CampaignApproval(
            campaign_id=campaign.id,
            part=part,
            approved_by=context.user.id,
            approved_at=datetime.now(UTC),
        )
        _add(session, approval, context.user.id)
        _record(
            session,
            context,
            campaign,
            AuditAction.PART_APPROVED,
            after={"part": part},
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
    session: AsyncSession, context: AuthContext, campaign_id: str, part: ApprovalPart
) -> Campaign:
    prepare = _prepare_change if part == ApprovalPart.RULES else prepare_setup_change
    campaign = await prepare(session, context, campaign_id, updated_at=None)
    if await _get_approval(session, campaign.id, part) is not None:
        await remove_approval(session, campaign.id, part, context.user.id)
        _record(
            session,
            context,
            campaign,
            AuditAction.APPROVAL_REMOVED,
            before={"part": part},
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
    """Set the same choice for every step. People who start later read a new notice."""
    campaign = await _prepare_change(session, context, campaign_id)
    steps = await list_steps(session, campaign.id)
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
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> CampaignNotice:
    """The exact words that candidates read before applying and before each step."""
    campaign = await get_campaign(session, context, campaign_id)
    settings = await _get_settings(session, campaign.organisation_id)
    steps = await list_steps(session, campaign.id)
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
                ),
            )
            for step in steps
        ],
    )


def _reviewer_memberships(organisation_id: str) -> Select[tuple[str]]:
    """Memberships whose roles allow rating, unless the module is off for the person."""
    return (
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


async def list_reviewer_options(
    session: AsyncSession, organisation_id: str
) -> list[ReviewerOption]:
    """Active teammates who can be chosen to rate candidates."""
    rows = await session.execute(
        select(AppUser.id, AppUser.name, OrganisationRole.name)
        .join(Membership, Membership.user_id == AppUser.id)
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .join(OrganisationRole, OrganisationRole.id == MembershipRole.role_id)
        .where(
            Membership.organisation_id == organisation_id,
            Membership.status == MembershipStatus.ACTIVE,
            Membership.deleted_at.is_(None),
            Membership.id.in_(_reviewer_memberships(organisation_id)),
            AppUser.is_active.is_(True),
            AppUser.deleted_at.is_(None),
            MembershipRole.deleted_at.is_(None),
            OrganisationRole.deleted_at.is_(None),
        )
        .order_by(func.lower(AppUser.name), AppUser.id, OrganisationRole.name)
    )
    options: dict[str, ReviewerOption] = {}
    for user_id, name, role in rows:
        option = options.setdefault(
            user_id, ReviewerOption(id=user_id, name=name, roles=[])
        )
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

    def add(step: SetupStep, text: str) -> None:
        missing.append(MissingItem(step=step, text=text))

    settings = await _get_settings(session, campaign.organisation_id)
    if len(campaign.name.strip()) < NAME_MIN_LENGTH:
        add(SetupStep.JOB, "Add a campaign name")
    jobs = await campaign_job_service.list_jobs_of(session, campaign.id)
    for problem in campaign_job_service.find_problems(jobs):
        add(SetupStep.JOB, problem)
    if campaign.opens_on is None or campaign.closes_on is None:
        add(SetupStep.JOB, "Add the opening and closing dates")
    elif campaign.closes_on < campaign.opens_on:
        add(SetupStep.JOB, "Choose a closing date after the opening date")
    elif campaign.closes_on < today_in(settings.timezone):
        add(SetupStep.JOB, "Choose a closing date that has not passed")

    approved = set(
        await session.scalars(
            select(CampaignApproval.part).where(
                CampaignApproval.campaign_id == campaign.id,
                CampaignApproval.deleted_at.is_(None),
            )
        )
    )
    if ApprovalPart.SKILLS not in approved:
        add(SetupStep.SUGGESTIONS, "Approve the skills")
    if ApprovalPart.RULES not in approved:
        add(SetupStep.SUGGESTIONS, "Approve who can apply")
    if ApprovalPart.STEPS not in approved:
        add(SetupStep.SUGGESTIONS, "Approve what candidates will do")
    return missing + await _find_missing_content(session, campaign)


async def _find_missing_content(
    session: AsyncSession, campaign: Campaign
) -> list[MissingItem]:
    """What a candidate would miss: skills, steps and questions."""
    missing: list[MissingItem] = []

    def add(step: SetupStep, text: str) -> None:
        missing.append(MissingItem(step=step, text=text))

    skills = await list_skills(session, campaign.id)
    steps = await list_steps(session, campaign.id)
    if not skills:
        add(SetupStep.SUGGESTIONS, "Add at least one skill")
    elif sum(skill.weight for skill in skills) != FULL_SHARE:
        add(SetupStep.SUGGESTIONS, f"Make the shares of the skills {FULL_SHARE}%")
    if not steps:
        add(SetupStep.SUGGESTIONS, "Add an online test or an AI interview")
    elif sum(step.weight for step in steps) != FULL_SHARE:
        add(SetupStep.SUGGESTIONS, f"Make the shares of the steps {FULL_SHARE}%")

    kinds = {step.kind for step in steps}
    if StepKind.TEST in kinds:
        total, approved = (
            await session.execute(
                select(func.count(), func.count(TestQuestion.approved_at)).where(
                    TestQuestion.campaign_id == campaign.id,
                    TestQuestion.deleted_at.is_(None),
                )
            )
        ).one()
        drafts = total - approved
        if total == 0:
            add(SetupStep.QUESTIONS, "Add at least one question to the online test")
        elif drafts:
            noun = "question" if drafts == 1 else "questions"
            add(SetupStep.QUESTIONS, f"Approve or discard {drafts} {noun}")
    if StepKind.INTERVIEW in kinds:
        has_question = await session.scalar(
            select(
                exists().where(
                    InterviewQuestion.campaign_id == campaign.id,
                    InterviewQuestion.deleted_at.is_(None),
                )
            )
        )
        if not has_question:
            add(SetupStep.QUESTIONS, "Add at least one interview question")
    return missing


def _missing_data(missing: Sequence[MissingItem]) -> dict[str, object]:
    return {"missing": [item.model_dump(mode="json") for item in missing]}


async def _check_published_setup(session: AsyncSession, campaign: Campaign) -> None:
    """Refuse an edit that leaves people of a published campaign with a broken step."""
    if campaign.status == CampaignStatus.DRAFT:
        return
    missing = await _find_missing_content(session, campaign)
    if missing:
        raise SetupIncompleteError(data=_missing_data(missing))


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
    """Open the campaign. This also approves its interview questions."""
    # The lock keeps the setup unchanged between the check and the commit
    campaign = await get_campaign(session, context, campaign_id, for_update=True)
    if campaign.status != CampaignStatus.DRAFT:
        raise NotDraftError
    missing = await find_missing(session, campaign)
    if missing:
        things = "thing" if len(missing) == 1 else "things"
        raise SetupIncompleteError(
            f"{len(missing)} {things} left before you can publish.",
            data=_missing_data(missing),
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
                CampaignStep.campaign_id == Application.campaign_id,
                # The stage has the same name as the kind of step
                CampaignStep.kind == Application.stage,
                CampaignStep.deleted_at.is_(None),
            ),
        )
        .where(
            Application.campaign_id == campaign.id,
            Application.stage.in_([Stage.TEST, Stage.INTERVIEW]),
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


# Copy


async def copy_campaign(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> Campaign:
    """Make a new draft with the same setup. Candidates and approvals are not copied."""
    actor_id = context.user.id
    source = await get_campaign(session, context, campaign_id)
    settings = await _get_settings(session, source.organisation_id)
    today = today_in(settings.timezone)
    campaign = Campaign(
        id=generate_id(),
        organisation_id=source.organisation_id,
        template=source.template,
        name=f"{COPY_PREFIX}{source.name}"[:NAME_MAX_LENGTH] if source.name else "",
        description=source.description,
        registration_enabled=True,
        opens_on=today,
        closes_on=today + DEFAULT_LENGTH,
        status=CampaignStatus.DRAFT,
        setup_step=0,
        first_step_access=source.first_step_access,
        copied_from_id=source.id,
        suggestions_simulated=source.suggestions_simulated,
    )
    _add(session, campaign, actor_id)
    touch_campaign(campaign, actor_id)
    # The other rows point to the campaign, and the questions to the skills
    await session.flush()
    campaign_job_service.copy_campaign_jobs(
        session,
        await campaign_job_service.list_jobs_of(session, source.id),
        campaign,
        actor_id,
    )
    skill_ids = await _copy_setup(session, source, campaign, actor_id)
    await session.flush()
    await _copy_questions(session, source, campaign, skill_ids, actor_id)
    await _copy_reviewers(session, source, campaign, actor_id)
    _record(
        session,
        context,
        campaign,
        AuditAction.CAMPAIGN_COPIED,
        after={"copied_from_id": source.id},
    )
    await session.commit()
    return campaign


async def _copy_setup(
    session: AsyncSession, source: Campaign, campaign: Campaign, actor_id: str
) -> dict[str, str]:
    """Copy skills, rules and steps. Returns the new skill ID for each old one."""
    skill_ids: dict[str, str] = {}
    for skill in await list_skills(session, source.id):
        skill_ids[skill.id] = generate_id()
        _add(
            session,
            CampaignSkill(
                id=skill_ids[skill.id],
                campaign_id=campaign.id,
                name=skill.name,
                need=skill.need,
                weight=skill.weight,
                reason=skill.reason,
                score_guide=skill.score_guide,
                position=skill.position,
            ),
            actor_id,
        )
    for step in await list_steps(session, source.id):
        _add(
            session,
            CampaignStep(
                campaign_id=campaign.id,
                kind=step.kind,
                position=step.position,
                minutes=step.minutes,
                weight=step.weight,
                pass_mark=step.pass_mark,
                monitoring=step.monitoring,
                notice_version=1,
            ),
            actor_id,
        )
    rule = await get_rule(session, source.id)
    _add(
        session,
        CampaignRule(
            campaign_id=campaign.id,
            degrees=rule.degrees if rule else [],
            year_from=rule.year_from if rule else None,
            year_to=rule.year_to if rule else None,
            min_marks=rule.min_marks if rule else None,
            min_experience=rule.min_experience if rule else None,
            locations=rule.locations if rule else [],
        ),
        actor_id,
    )
    return skill_ids


async def _copy_questions(
    session: AsyncSession,
    source: Campaign,
    campaign: Campaign,
    skill_ids: dict[str, str],
    actor_id: str,
) -> None:
    """Copy the questions. Test questions that a person approved stay approved."""
    test_questions = await session.scalars(
        select(TestQuestion).where(
            TestQuestion.campaign_id == source.id,
            TestQuestion.skill_id.in_(skill_ids),
            TestQuestion.deleted_at.is_(None),
        )
    )
    for question in test_questions.all():
        _add(
            session,
            TestQuestion(
                campaign_id=campaign.id,
                skill_id=skill_ids[question.skill_id],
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
            InterviewQuestion.campaign_id == source.id,
            InterviewQuestion.skill_id.in_(skill_ids),
            InterviewQuestion.deleted_at.is_(None),
        )
    )
    for question in interview_questions.all():
        _add(
            session,
            InterviewQuestion(
                campaign_id=campaign.id,
                skill_id=skill_ids[question.skill_id],
                asked_by=question.asked_by,
                body=question.body,
                follow_up=question.follow_up,
                expected_points=question.expected_points,
                source=question.source,
                position=question.position,
            ),
            actor_id,
        )


async def _copy_reviewers(
    session: AsyncSession, source: Campaign, campaign: Campaign, actor_id: str
) -> None:
    """Copy the reviewers who can still rate today."""
    options = await list_reviewer_options(session, source.organisation_id)
    user_ids = await session.scalars(
        select(CampaignReviewer.user_id).where(
            CampaignReviewer.campaign_id == source.id,
            CampaignReviewer.user_id.in_([option.id for option in options]),
            CampaignReviewer.deleted_at.is_(None),
        )
    )
    for user_id in user_ids.all():
        _add(
            session,
            CampaignReviewer(campaign_id=campaign.id, user_id=user_id),
            actor_id,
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
    kinds = {step.kind for step in await list_steps(session, campaign.id)}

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
