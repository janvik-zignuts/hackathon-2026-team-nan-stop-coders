"""Jobs, and which campaigns hire for them."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, and_, exists, func, not_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.models import Attempt
from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.campaigns.constants import NAME_MAX_LENGTH, CampaignStatus, SkillNeed
from src.campaigns.exceptions import SetupFieldError
from src.campaigns.models import Campaign, CampaignJob, CampaignSkill
from src.candidates import utils as candidate_utils
from src.candidates.constants import FINAL_STAGES
from src.candidates.models import Application
from src.jobs.constants import (
    DESCRIPTION_MIN_LENGTH,
    MAX_CAMPAIGN_JOBS,
    SKILL_WEIGHTS,
    TITLE_MIN_LENGTH,
    AuditAction,
    CampaignJobStatus,
    EmploymentType,
    JobMessage,
    JobStatus,
)
from src.jobs.exceptions import (
    JobAlreadyAddedError,
    JobHasApplicationsError,
    JobInUseError,
    JobNotFoundError,
)
from src.jobs.models import Job, JobSkill
from src.jobs.schemas import (
    CampaignJobInput,
    CampaignJobRead,
    JobBrief,
    JobCreate,
    JobDetails,
    JobListItem,
    JobRead,
    JobSkillInput,
    JobSkillRead,
    JobUpdate,
)
from src.models import generate_id
from src.organisations import service as organisation_service
from src.pagination import PaginationParams

# The fields that belong to the job itself, not to its place in one campaign
JOB_FIELDS = (
    "title",
    "description",
    "industry",
    "requirements",
    "department",
    "employment_type",
    "experience_min",
    "experience_max",
)


@dataclass
class LinkedJob:
    """A job of a campaign."""

    link: CampaignJob
    job: Job

    @property
    def openings(self) -> int:
        return self.link.openings or self.job.openings

    @property
    def is_active(self) -> bool:
        return self.link.status == CampaignJobStatus.ACTIVE


async def list_campaign_jobs(
    session: AsyncSession, campaign_ids: Collection[str]
) -> dict[str, list[LinkedJob]]:
    """The jobs of each campaign, in order. Campaigns without a job are left out."""
    if not campaign_ids:
        return {}
    rows = await session.execute(
        select(CampaignJob, Job)
        .join(Job, Job.id == CampaignJob.job_id)
        .where(
            CampaignJob.campaign_id.in_(campaign_ids),
            CampaignJob.deleted_at.is_(None),
            Job.deleted_at.is_(None),
        )
        .order_by(CampaignJob.position, CampaignJob.created_at, CampaignJob.id)
    )
    jobs: dict[str, list[LinkedJob]] = {}
    for link, job in rows:
        jobs.setdefault(link.campaign_id, []).append(LinkedJob(link, job))
    return jobs


async def list_jobs_of(session: AsyncSession, campaign_id: str) -> list[LinkedJob]:
    return (await list_campaign_jobs(session, [campaign_id])).get(campaign_id, [])


async def choose_job(
    session: AsyncSession, campaign_id: str, job_id: str | None
) -> LinkedJob:
    """The job a person is added to. It can be left out when there is only one."""
    active = [
        linked
        for linked in await list_jobs_of(session, campaign_id)
        if linked.is_active and job_id in (None, linked.job.id)
    ]
    if len(active) != 1:
        raise SetupFieldError("body.job_id", JobMessage.CHOOSE)
    return active[0]


async def find_job(
    session: AsyncSession, campaign_id: str, job_id: str | None
) -> LinkedJob:
    """The job whose setup is meant, also an inactive one."""
    found = [
        linked
        for linked in await list_jobs_of(session, campaign_id)
        if job_id in (None, linked.job.id)
    ]
    if len(found) != 1:
        message = JobMessage.CHOOSE if found or job_id else JobMessage.NONE
        raise SetupFieldError("query.job_id", message)
    return found[0]


async def lock_setup(session: AsyncSession, campaign_job_ids: Collection[str]) -> None:
    """Make the setup read only from the first application or invite. Does not commit.

    It stays locked when that person leaves again. The database refuses changes too.
    """
    await session.execute(
        update(CampaignJob)
        .where(
            CampaignJob.id.in_(campaign_job_ids),
            CampaignJob.scoring_locked_at.is_(None),
        )
        .values(scoring_locked_at=datetime.now(UTC), updated_by=None)
        .execution_options(synchronize_session=False)
    )


async def has_applications(session: AsyncSession, campaign_job_id: str) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    Application.campaign_job_id == campaign_job_id,
                    Application.deleted_at.is_(None),
                )
            )
        )
    )


# Reading


def _to_float(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def read_brief(linked: LinkedJob) -> JobBrief:
    return JobBrief(job_id=linked.job.id, title=linked.job.title)


def read_details(linked: LinkedJob) -> JobDetails:
    job = linked.job
    return JobDetails(
        job_id=job.id,
        title=job.title,
        description=job.description,
        industry=job.industry,
        requirements=job.requirements,
        department=job.department,
        employment_type=(
            EmploymentType(job.employment_type) if job.employment_type else None
        ),
        experience_min=_to_float(job.experience_min),
        experience_max=_to_float(job.experience_max),
        openings=linked.openings,
    )


def read_campaign_jobs(jobs: Sequence[LinkedJob]) -> list[CampaignJobRead]:
    return [
        CampaignJobRead(
            **read_details(linked).model_dump(),
            status=CampaignJobStatus(linked.link.status),
            job_status=JobStatus(linked.job.status),
        )
        for linked in jobs
    ]


def find_problems(job: Job) -> list[str]:
    """What the details of a job still need before people can apply."""
    problems = []
    if len(job.title.strip()) < TITLE_MIN_LENGTH:
        problems.append("Add a job title")
    if len(job.description.strip()) < DESCRIPTION_MIN_LENGTH:
        problems.append("Add a job description of at least two sentences")
    return problems


# Saving


def _in_process() -> ColumnElement[bool]:
    """Someone who only waits for the job's setup is not measured on anything yet."""
    return or_(
        Application.campaign_id.is_not(None),
        exists().where(
            Attempt.application_id == Application.id, Attempt.deleted_at.is_(None)
        ),
    )


async def _touch_setups(
    session: AsyncSession, job: Job, actor_id: str, *, is_renamed: bool
) -> None:
    """The job changed, so open screens of its setup must load it again. No commit."""
    campaigns = await session.scalars(
        select(Campaign)
        .join(CampaignJob, CampaignJob.campaign_id == Campaign.id)
        .where(
            CampaignJob.job_id == job.id,
            CampaignJob.deleted_at.is_(None),
            Campaign.is_direct.is_(True),
            Campaign.deleted_at.is_(None),
        )
    )
    for campaign in campaigns:
        if is_renamed:
            # Named like the job, which candidates see in emails
            campaign.name = job.title[:NAME_MAX_LENGTH]
        campaign.updated_at = datetime.now(UTC)
        campaign.mark_updated(actor_id)


async def _find_applied(session: AsyncSession, job_ids: Collection[str]) -> set[str]:
    """Which of these jobs someone is in the process of, in any campaign."""
    if not job_ids:
        return set()
    rows = await session.scalars(
        select(Application.job_id)
        .where(
            Application.job_id.in_(job_ids),
            Application.deleted_at.is_(None),
            _in_process(),
        )
        .distinct()
    )
    # A setup stays locked when that person is gone
    locked = await session.scalars(
        select(CampaignJob.job_id).where(
            CampaignJob.job_id.in_(job_ids),
            CampaignJob.scoring_locked_at.is_not(None),
            CampaignJob.deleted_at.is_(None),
        )
    )
    return {*rows, *locked}


async def save_campaign_jobs(
    session: AsyncSession,
    campaign: Campaign,
    items: Sequence[CampaignJobInput],
    actor_id: str,
) -> list[LinkedJob]:
    """Order, change or remove the jobs of a campaign. Does not commit.

    Returns the removed ones. A job is added with `link_job`, and its details change only
    in the job itself. The caller holds the lock of the campaign, so nobody can apply in
    the meantime. It also checks the setup of the jobs.
    """
    current = {
        linked.job.id: linked for linked in await list_jobs_of(session, campaign.id)
    }
    kept: set[str] = set()
    for position, item in enumerate(items):
        field = f"body.jobs.{position}.job_id"
        if item.job_id in kept:
            raise SetupFieldError(field, JobMessage.REPEATED)
        if item.job_id not in current:
            raise SetupFieldError(field, JobMessage.PICK)
        kept.add(item.job_id)
        _change_link(current[item.job_id], item, position, actor_id)
    removed = [linked for key, linked in current.items() if key not in kept]
    await _remove_links(session, removed, actor_id)
    if campaign.status != CampaignStatus.DRAFT:
        await activate_jobs(session, campaign.id, actor_id)
    await session.flush()
    return removed


def _change_link(
    linked: LinkedJob, item: CampaignJobInput, position: int, actor_id: str
) -> None:
    changes: dict[str, object] = {"position": position}
    changes |= item.model_dump(include={"openings", "status"}, exclude_unset=True)
    if any(getattr(linked.link, name) != value for name, value in changes.items()):
        for name, value in changes.items():
            setattr(linked.link, name, value)
        linked.link.mark_updated(actor_id)


async def link_job(
    session: AsyncSession, campaign: Campaign, job: Job, actor_id: str
) -> CampaignJob:
    """Add a job at the end of a campaign, still without a setup. Does not commit."""
    current = await list_jobs_of(session, campaign.id)
    if any(linked.job.id == job.id for linked in current):
        raise JobAlreadyAddedError
    if len(current) >= MAX_CAMPAIGN_JOBS:
        raise SetupFieldError("body.job_id", JobMessage.TOO_MANY)
    link = CampaignJob(
        id=generate_id(),
        organisation_id=campaign.organisation_id,
        campaign_id=campaign.id,
        job_id=job.id,
        # Empty: the openings of the job
        openings=None,
        status=CampaignJobStatus.ACTIVE,
        position=max((linked.link.position for linked in current), default=-1) + 1,
    )
    link.mark_created(actor_id)
    session.add(link)
    await session.flush()
    return link


# The setup of a job: a hidden campaign that holds its skills, rounds and questions


# Finalised. While it is paused, people still join, and nobody can start a round
READY_STATUSES = (CampaignStatus.PUBLISHED, CampaignStatus.PAUSED)


def is_setup() -> ColumnElement[bool]:
    """`campaign_job` rows that are a job's own setup.

    Older hidden campaigns hold one interview of a template, which is named there. A
    closed setup is over, so the job can get a new one.
    """
    return and_(
        CampaignJob.deleted_at.is_(None),
        CampaignJob.source_template_id.is_(None),
        CampaignJob.source_template_code.is_(None),
        Campaign.is_direct.is_(True),
        Campaign.deleted_at.is_(None),
        Campaign.status != CampaignStatus.CLOSED,
    )


def _is_ready() -> ColumnElement[bool]:
    """Whether a campaign can pick the job: it is set up completely, and not closed."""
    return and_(
        Job.status != JobStatus.CLOSED,
        select(CampaignJob.id)
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            CampaignJob.job_id == Job.id,
            CampaignJob.finalised_at.is_not(None),
            is_setup(),
            Campaign.status.in_(READY_STATUSES),
        )
        .correlate(Job)
        .exists(),
    )


async def find_setup(
    session: AsyncSession, job: Job
) -> tuple[CampaignJob, Campaign] | None:
    row = (
        await session.execute(
            select(CampaignJob, Campaign)
            .join(Campaign, Campaign.id == CampaignJob.campaign_id)
            .where(
                CampaignJob.job_id == job.id,
                Campaign.organisation_id == job.organisation_id,
                is_setup(),
            )
            .order_by(CampaignJob.created_at)
            .limit(1)
        )
    ).one_or_none()
    return None if row is None else (row[0], row[1])


async def find_ready_setup(session: AsyncSession, job: Job) -> CampaignJob | None:
    """The finished setup of the job, or None while it is still being prepared.

    The caller holds a lock of the job, so it is not finalised at this moment.
    """
    found = await find_setup(session, job)
    if found is None:
        return None
    link, campaign = found
    # Waits for someone who reopens or closes it now, and reads the status again
    await session.refresh(campaign, with_for_update={"read": True, "key_share": True})
    return link if campaign.status in READY_STATUSES else None


async def list_setup_times(
    session: AsyncSession, job_ids: Collection[str]
) -> dict[str, datetime]:
    """When the setup of each job that is ready was finalised."""
    rows = await session.execute(
        select(CampaignJob.job_id, CampaignJob.finalised_at)
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            CampaignJob.job_id.in_(job_ids),
            CampaignJob.finalised_at.is_not(None),
            is_setup(),
            Campaign.status.in_(READY_STATUSES),
        )
    )
    return {job_id: finalised_at for job_id, finalised_at in rows}


async def _remove_links(
    session: AsyncSession, removed: Sequence[LinkedJob], actor_id: str
) -> None:
    """Take jobs out of the campaign. The jobs themselves stay."""
    if not removed:
        return
    in_use = await session.scalar(
        select(
            exists().where(
                Application.campaign_job_id.in_([linked.link.id for linked in removed]),
                Application.deleted_at.is_(None),
            )
        )
    )
    if in_use or any(linked.link.scoring_locked_at for linked in removed):
        raise JobInUseError
    for linked in removed:
        linked.link.mark_deleted(actor_id)


async def activate_jobs(session: AsyncSession, campaign_id: str, actor_id: str) -> None:
    """A published campaign makes its active jobs active. Does not commit."""
    for linked in await list_jobs_of(session, campaign_id):
        if linked.is_active and linked.job.status == JobStatus.DRAFT:
            linked.job.status = JobStatus.ACTIVE
            linked.job.mark_updated(actor_id)


async def count_applied(session: AsyncSession, campaign_id: str) -> dict[str, int]:
    """How many people applied for each job of a campaign."""
    rows = await session.execute(
        select(Application.job_id, func.count())
        .where(
            Application.campaign_id == campaign_id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
        )
        .group_by(Application.job_id)
    )
    return {job_id: count for job_id, count in rows}


# --- Jobs on their own, for people added without a campaign ---


def _active_application_count():
    return (
        select(func.count())
        .select_from(Application)
        .where(
            Application.job_id == Job.id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
            Application.stage.not_in(FINAL_STAGES),
        )
        .correlate(Job)
        .scalar_subquery()
    )


def _skill_count():
    return (
        select(func.count())
        .select_from(JobSkill)
        .where(JobSkill.job_id == Job.id, JobSkill.deleted_at.is_(None))
        .correlate(Job)
        .scalar_subquery()
    )


def _in_campaign(job_id: str):
    """A campaign that is not deleted lists the job."""
    return (
        select(CampaignJob.id)
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            CampaignJob.job_id == job_id,
            CampaignJob.deleted_at.is_(None),
            Campaign.deleted_at.is_(None),
            Campaign.is_direct.is_(False),
        )
    )


def _list_item(job: Job, skill_count: int, active: int, is_ready: bool) -> JobListItem:
    return JobListItem(
        id=job.id,
        title=job.title,
        department=job.department,
        employment_type=job.employment_type,
        experience_min=job.experience_min,
        experience_max=job.experience_max,
        openings=job.openings,
        status=JobStatus(job.status),
        skill_count=skill_count,
        active_applications=active,
        is_ready=is_ready,
        created_at=job.created_at,
    )


async def list_jobs(
    session: AsyncSession,
    context: AuthContext,
    *,
    page: PaginationParams,
    search: str | None,
    status: JobStatus | None,
    is_ready: bool | None,
) -> tuple[list[JobListItem], int]:
    """Every job of the organisation."""
    query = select(
        Job,
        _skill_count().label("skill_count"),
        _active_application_count().label("active"),
        _is_ready().label("is_ready"),
    ).where(Job.organisation_id == context.organisation_id, Job.deleted_at.is_(None))
    if search:
        query = query.where(Job.title.icontains(search, autoescape=True))
    if status is not None:
        query = query.where(Job.status == status)
    if is_ready is not None:
        query = query.where(_is_ready() if is_ready else not_(_is_ready()))
    query = query.order_by(Job.created_at.desc(), Job.id)
    rows, total = await organisation_service.fetch_page(session, query, page)
    return [_list_item(*row) for row in rows], total


async def load_job(
    session: AsyncSession, organisation_id: str, job_id: str, *, lock: bool = False
) -> Job:
    query = select(Job).where(
        Job.id == job_id,
        Job.organisation_id == organisation_id,
        Job.deleted_at.is_(None),
    )
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    job = await session.scalar(query)
    if job is None:
        raise JobNotFoundError
    return job


async def _list_skills(session: AsyncSession, job_id: str) -> list[JobSkill]:
    rows = await session.scalars(
        select(JobSkill)
        .where(JobSkill.job_id == job_id, JobSkill.deleted_at.is_(None))
        .order_by(JobSkill.position, JobSkill.created_at)
    )
    return list(rows)


async def list_wanted_skills(
    session: AsyncSession, job_id: str
) -> list[dict[str, str]]:
    """The skills the team chose for the job itself, for AI to start from."""
    return [
        {"name": skill.name, "need": skill.need}
        for skill in await _list_skills(session, job_id)
    ]


async def get_job(session: AsyncSession, context: AuthContext, job_id: str) -> JobRead:
    job = await load_job(session, context.organisation_id, job_id)
    skills = await _list_skills(session, job.id)
    active = await session.scalar(
        select(_active_application_count()).select_from(Job).where(Job.id == job.id)
    )
    campaigns = await session.scalar(
        select(func.count()).select_from(_in_campaign(job.id).subquery())
    )
    link, campaign = await find_setup(session, job) or (None, None)
    is_ready = (
        campaign is not None
        and campaign.status in READY_STATUSES
        and job.status != JobStatus.CLOSED
    )
    item = _list_item(job, len(skills), active or 0, is_ready)
    return JobRead(
        **item.model_dump(),
        description=job.description,
        industry=job.industry,
        requirements=job.requirements,
        skills=[JobSkillRead.model_validate(skill) for skill in skills],
        campaign_count=campaigns or 0,
        can_edit_details=not await _find_applied(session, [job.id]),
        setup_campaign_id=campaign.id if campaign else None,
        finalised_at=link.finalised_at if link else None,
    )


def _save_skills(
    session: AsyncSession,
    job: Job,
    current: Sequence[JobSkill],
    wanted: Sequence[JobSkillInput],
    actor_id: str | None,
) -> bool:
    """Make the job's skills the wanted list. Return whether anything changed."""
    by_name = {skill.name.casefold(): skill for skill in current}
    changed = False
    for position, item in enumerate(wanted):
        skill = by_name.pop(item.name.casefold(), None)
        if skill is None:
            skill = JobSkill(
                organisation_id=job.organisation_id,
                job_id=job.id,
                name=item.name,
                need=item.need,
                position=position,
            )
            skill.mark_created(actor_id)
            session.add(skill)
            changed = True
        elif (skill.name, skill.need, skill.position) != (
            item.name,
            item.need,
            position,
        ):
            skill.name, skill.need, skill.position = item.name, item.need, position
            skill.mark_updated(actor_id)
            changed = True
    for skill in by_name.values():
        skill.mark_deleted(actor_id)
        changed = True
    return changed


def _audit(
    session: AsyncSession,
    context: AuthContext,
    job: Job,
    action: AuditAction,
    before: dict | None,
    after: dict | None,
) -> None:
    audit_service.record_event(
        session,
        action=action,
        entity_type=Job.__tablename__,
        entity_id=job.id,
        organisation_id=job.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        before=before,
        after=after,
    )


def _snapshot(job: Job) -> dict:
    return {
        "title": job.title,
        "industry": job.industry,
        "status": job.status,
        "openings": job.openings,
        "employment_type": job.employment_type,
        "experience_min": None
        if job.experience_min is None
        else str(job.experience_min),
        "experience_max": None
        if job.experience_max is None
        else str(job.experience_max),
    }


async def create_job(
    session: AsyncSession, context: AuthContext, data: JobCreate
) -> JobRead:
    job = Job(
        organisation_id=context.organisation_id,
        **data.model_dump(include=set(JOB_FIELDS)),
        openings=data.openings,
        status=data.status,
    )
    job.mark_created(context.user.id)
    session.add(job)
    await session.flush()
    _save_skills(session, job, [], data.skills, context.user.id)
    after = _snapshot(job) | {"skills": [item.name for item in data.skills]}
    _audit(session, context, job, AuditAction.JOB_CREATED, None, after)
    await session.commit()
    return await get_job(session, context, job.id)


async def update_job(
    session: AsyncSession, context: AuthContext, job_id: str, data: JobUpdate
) -> JobRead:
    """Title, status, openings and skills can always change. The other details until
    the first application or invite, in any campaign. Campaigns show a change at once."""
    job = await load_job(session, context.organisation_id, job_id, lock=True)
    before = _snapshot(job)
    sent = data.model_dump(exclude_unset=True, exclude={"skills"})
    details = {
        name: value
        for name, value in sent.items()
        if name in JOB_FIELDS and getattr(job, name) != value
    }
    # The title does not change what anyone is measured on
    if details.keys() - {"title"} and await _find_applied(session, [job.id]):
        raise JobHasApplicationsError
    changes = {
        **details,
        **{
            name: sent[name]
            for name in ("openings", "status")
            if name in sent and getattr(job, name) != sent[name]
        },
    }
    for name, value in changes.items():
        setattr(job, name, value)
    if details:
        await _touch_setups(
            session, job, context.user.id, is_renamed="title" in details
        )
    low, high = job.experience_min, job.experience_max
    if low is not None and high is not None and high < low:
        raise SetupFieldError("body.experience_max", JobMessage.EXPERIENCE_ORDER)
    skills_changed = False
    if data.skills is not None:
        current = await _list_skills(session, job.id)
        skills_changed = _save_skills(
            session, job, current, data.skills, context.user.id
        )
    if changes or skills_changed:
        job.mark_updated(context.user.id)
        after = _snapshot(job)
        if skills_changed:
            after["skills"] = [item.name for item in data.skills or []]
        _audit(session, context, job, AuditAction.JOB_UPDATED, before, after)
    await session.commit()
    return await get_job(session, context, job.id)


async def copy_setup_skills(
    session: AsyncSession,
    job: Job,
    skills: Sequence[CampaignSkill],
    actor_id: str | None,
) -> None:
    """Give the job the skills of its setup, so nobody enters them twice.

    They are matched with the resumes of people who wait for the setup. No commit.
    """
    wanted = [
        JobSkillInput.model_construct(name=skill.name, need=SkillNeed(skill.need))
        for skill in skills
    ]
    current = await _list_skills(session, job.id)
    if _save_skills(session, job, current, wanted, actor_id):
        await session.flush()


async def list_skills_to_match(
    session: AsyncSession, organisation_id: str, job_id: str
) -> list[candidate_utils.SkillToMatch]:
    """The job's own skills, for matching the resume of a person added directly."""
    rows = await session.scalars(
        select(JobSkill)
        .where(
            JobSkill.organisation_id == organisation_id,
            JobSkill.job_id == job_id,
            JobSkill.deleted_at.is_(None),
        )
        .order_by(JobSkill.position, JobSkill.created_at)
    )
    return [
        candidate_utils.SkillToMatch(
            id=skill.id,
            name=skill.name,
            weight=SKILL_WEIGHTS.get(skill.need, SKILL_WEIGHTS[SkillNeed.REQUIRED]),
        )
        for skill in rows
    ]
