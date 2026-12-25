"""Jobs, and which campaigns hire for them."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.campaigns.constants import CampaignStatus, SkillNeed
from src.campaigns.exceptions import SetupFieldError
from src.campaigns.models import Campaign, CampaignJob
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
    JobHasApplicationsError,
    JobInCampaignError,
    JobInUseError,
    JobNotFoundError,
    JobSharedError,
    TooManyJobsError,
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


async def read_campaign_jobs(
    session: AsyncSession, campaign_id: str, jobs: Sequence[LinkedJob]
) -> list[CampaignJobRead]:
    ids = [linked.job.id for linked in jobs]
    shared = await _find_shared(session, campaign_id, ids)
    fixed = shared | await _find_applied(session, ids)
    return [
        CampaignJobRead(
            **read_details(linked).model_dump(),
            status=CampaignJobStatus(linked.link.status),
            job_status=JobStatus(linked.job.status),
            can_edit=linked.job.id not in fixed,
            can_edit_title=linked.job.id not in shared,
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


async def _find_shared(
    session: AsyncSession, campaign_id: str, job_ids: Collection[str]
) -> set[str]:
    """Which of these jobs another campaign uses too."""
    if not job_ids:
        return set()
    rows = await session.scalars(
        select(CampaignJob.job_id)
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            CampaignJob.job_id.in_(job_ids),
            CampaignJob.campaign_id != campaign_id,
            CampaignJob.deleted_at.is_(None),
            Campaign.deleted_at.is_(None),
        )
    )
    return set(rows)


async def _find_applied(session: AsyncSession, job_ids: Collection[str]) -> set[str]:
    """Which of these jobs someone applied for, in any campaign."""
    if not job_ids:
        return set()
    rows = await session.scalars(
        select(Application.job_id)
        .where(Application.job_id.in_(job_ids), Application.deleted_at.is_(None))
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
    """Replace the jobs of a campaign and return the removed ones. Does not commit.

    The caller holds the lock of the campaign, so nobody can apply in the meantime. It
    also checks the setup of the jobs.
    """
    current = {
        linked.job.id: linked for linked in await list_jobs_of(session, campaign.id)
    }
    known = await _lock_jobs(session, campaign, items)
    shared = await _find_shared(session, campaign.id, known)
    applied = await _find_applied(session, known)
    kept: set[str] = set()
    for position, item in enumerate(items):
        field = f"body.jobs.{position}"
        if item.job_id is None:
            job = _create_job(session, campaign, item, actor_id)
            # Before the link, which points to it
            await session.flush()
        else:
            job = known[item.job_id]
            if job.status == JobStatus.CLOSED and job.id not in current:
                raise SetupFieldError(f"{field}.job_id", JobMessage.JOB_CLOSED)
            _change_job(job, item, field, shared, applied, actor_id)
        if (
            campaign.status != CampaignStatus.DRAFT
            and item.status == CampaignJobStatus.ACTIVE
            and job.status == JobStatus.DRAFT
        ):
            job.status = JobStatus.ACTIVE
        kept.add(job.id)
        _save_link(
            session, campaign, current.get(job.id), job, item, position, actor_id
        )
    removed = [linked for key, linked in current.items() if key not in kept]
    await _remove_links(session, removed, actor_id)
    await session.flush()
    return removed


async def add_job_to_campaign(
    session: AsyncSession, campaign: Campaign, item: CampaignJobInput, actor_id: str
) -> LinkedJob:
    """Add one new job after the others. The caller holds the lock of the campaign."""
    current = await list_jobs_of(session, campaign.id)
    if len(current) >= MAX_CAMPAIGN_JOBS:
        raise TooManyJobsError
    job = _create_job(session, campaign, item, actor_id)
    # Before the link, which points to it
    await session.flush()
    link = CampaignJob(
        organisation_id=campaign.organisation_id,
        campaign_id=campaign.id,
        job_id=job.id,
        openings=item.openings,
        status=item.status,
        position=max((linked.link.position for linked in current), default=-1) + 1,
    )
    link.mark_created(actor_id)
    session.add(link)
    await session.flush()
    return LinkedJob(link, job)


async def _lock_jobs(
    session: AsyncSession, campaign: Campaign, items: Sequence[CampaignJobInput]
) -> dict[str, Job]:
    """Load the jobs that already exist. Two campaigns can change the same one."""
    ids = [item.job_id for item in items if item.job_id is not None]
    rows = await session.scalars(
        select(Job)
        .where(
            Job.id.in_(ids),
            Job.organisation_id == campaign.organisation_id,
            Job.deleted_at.is_(None),
        )
        # Always in the same order, so two saves never wait for each other
        .order_by(Job.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    known = {job.id: job for job in rows}
    seen: set[str] = set()
    for position, item in enumerate(items):
        if item.job_id is None:
            continue
        if item.job_id not in known:
            raise SetupFieldError(f"body.jobs.{position}.job_id", JobMessage.NOT_FOUND)
        if item.job_id in seen:
            raise SetupFieldError(f"body.jobs.{position}.job_id", JobMessage.REPEATED)
        seen.add(item.job_id)
    return known


def _create_job(
    session: AsyncSession, campaign: Campaign, item: CampaignJobInput, actor_id: str
) -> Job:
    job = Job(
        organisation_id=campaign.organisation_id,
        **item.model_dump(include=set(JOB_FIELDS)),
        openings=item.openings,
        status=JobStatus.DRAFT,
    )
    job.mark_created(actor_id)
    session.add(job)
    return job


def _change_job(
    job: Job,
    item: CampaignJobInput,
    field: str,
    shared: Collection[str],
    applied: Collection[str],
    actor_id: str,
) -> None:
    """Save the details that were sent and are different."""
    changes = {
        name: value
        for name, value in item.model_dump(
            include=set(JOB_FIELDS), exclude_unset=True
        ).items()
        if getattr(job, name) != value
    }
    if not changes:
        return
    # The title does not change what anyone is measured on
    if job.id in applied and changes.keys() != {"title"}:
        raise JobHasApplicationsError
    if job.id in shared:
        raise JobSharedError
    for name, value in changes.items():
        setattr(job, name, value)
    low, high = job.experience_min, job.experience_max
    if low is not None and high is not None and high < low:
        raise SetupFieldError(f"{field}.experience_max", JobMessage.EXPERIENCE_ORDER)
    job.mark_updated(actor_id)


def _save_link(
    session: AsyncSession,
    campaign: Campaign,
    linked: LinkedJob | None,
    job: Job,
    item: CampaignJobInput,
    position: int,
    actor_id: str,
) -> None:
    if linked is None:
        link = CampaignJob(
            organisation_id=campaign.organisation_id,
            campaign_id=campaign.id,
            job_id=job.id,
            # A job from another campaign keeps its own openings when none are sent
            openings=item.openings if "openings" in item.model_fields_set else None,
            status=item.status,
            position=position,
        )
        link.mark_created(actor_id)
        session.add(link)
        return
    changes: dict[str, object] = {"position": position}
    changes |= item.model_dump(include={"openings", "status"}, exclude_unset=True)
    if any(getattr(linked.link, name) != value for name, value in changes.items()):
        for name, value in changes.items():
            setattr(linked.link, name, value)
        linked.link.mark_updated(actor_id)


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


def copy_campaign_jobs(
    session: AsyncSession, jobs: Sequence[LinkedJob], campaign: Campaign, actor_id: str
) -> dict[str, CampaignJob]:
    """Use the same jobs in another campaign. Closed and inactive ones are left out.

    Returns the new campaign job for the ID of each old one.
    """
    links: dict[str, CampaignJob] = {}
    open_jobs = [
        linked
        for linked in jobs
        if linked.is_active and linked.job.status != JobStatus.CLOSED
    ]
    for position, linked in enumerate(open_jobs):
        link = CampaignJob(
            id=generate_id(),
            organisation_id=campaign.organisation_id,
            campaign_id=campaign.id,
            job_id=linked.job.id,
            openings=linked.link.openings,
            status=CampaignJobStatus.ACTIVE,
            position=position,
            suggestions_simulated=linked.link.suggestions_simulated,
        )
        link.mark_created(actor_id)
        session.add(link)
        links[linked.link.id] = link
    return links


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


def _list_item(job: Job, skill_count: int, active: int) -> JobListItem:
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
        created_at=job.created_at,
    )


async def list_jobs(
    session: AsyncSession,
    context: AuthContext,
    *,
    page: PaginationParams,
    search: str | None,
    status: JobStatus | None,
) -> tuple[list[JobListItem], int]:
    """Every job of the organisation, from campaigns and created on its own."""
    query = select(
        Job,
        _skill_count().label("skill_count"),
        _active_application_count().label("active"),
    ).where(Job.organisation_id == context.organisation_id, Job.deleted_at.is_(None))
    if search:
        query = query.where(Job.title.icontains(search, autoescape=True))
    if status is not None:
        query = query.where(Job.status == status)
    query = query.order_by(Job.created_at.desc(), Job.id)
    rows, total = await organisation_service.fetch_page(session, query, page)
    return [_list_item(job, skills, active) for job, skills, active in rows], total


async def _load_job(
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
    job = await _load_job(session, context.organisation_id, job_id)
    skills = await _list_skills(session, job.id)
    active = await session.scalar(
        select(_active_application_count()).select_from(Job).where(Job.id == job.id)
    )
    campaigns = await session.scalar(
        select(func.count()).select_from(_in_campaign(job.id).subquery())
    )
    has_applications = await session.scalar(
        select(
            exists().where(
                Application.job_id == job.id, Application.deleted_at.is_(None)
            )
        )
    )
    item = _list_item(job, len(skills), active or 0)
    return JobRead(
        **item.model_dump(),
        description=job.description,
        industry=job.industry,
        requirements=job.requirements,
        skills=[JobSkillRead.model_validate(skill) for skill in skills],
        campaign_count=campaigns or 0,
        can_edit_details=not campaigns and not has_applications,
    )


def _save_skills(
    session: AsyncSession,
    job: Job,
    current: Sequence[JobSkill],
    wanted: Sequence[JobSkillInput],
    actor_id: str,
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
    """Status, openings and skills can always change. The details only while no
    campaign uses the job and nobody has applied, like in a campaign."""
    job = await _load_job(session, context.organisation_id, job_id, lock=True)
    before = _snapshot(job)
    sent = data.model_dump(exclude_unset=True, exclude={"skills"})
    details = {
        name: value
        for name, value in sent.items()
        if name in JOB_FIELDS and getattr(job, name) != value
    }
    if details:
        if await session.scalar(select(_in_campaign(job.id).exists())):
            raise JobInCampaignError
        if await session.scalar(
            select(
                exists().where(
                    Application.job_id == job.id, Application.deleted_at.is_(None)
                )
            )
        ):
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
