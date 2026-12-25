"""Jobs, and which campaigns hire for them."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.campaigns.constants import CampaignStatus
from src.campaigns.exceptions import SetupFieldError
from src.campaigns.models import Campaign, CampaignJob
from src.candidates.models import Application
from src.jobs.constants import (
    DESCRIPTION_MIN_LENGTH,
    TITLE_MIN_LENGTH,
    CampaignJobStatus,
    EmploymentType,
    JobMessage,
    JobStatus,
)
from src.jobs.exceptions import JobHasApplicationsError, JobInUseError, JobSharedError
from src.jobs.models import Job
from src.jobs.schemas import CampaignJobInput, CampaignJobRead, JobBrief, JobDetails
from src.models import generate_id

# The fields that belong to the job itself, not to its place in one campaign
JOB_FIELDS = (
    "title",
    "description",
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
    fixed = await _find_shared(session, campaign_id, ids) | await _find_applied(
        session, ids
    )
    return [
        CampaignJobRead(
            **read_details(linked).model_dump(),
            status=CampaignJobStatus(linked.link.status),
            job_status=JobStatus(linked.job.status),
            can_edit=linked.job.id not in fixed,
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
    return set(rows)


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
    if job.id in applied:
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
    if in_use:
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
