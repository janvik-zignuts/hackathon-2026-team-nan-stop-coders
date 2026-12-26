"""Give jobs that were made in a campaign their own hiring setup.

Since December 26, 2026 a job has its own skills, rounds and questions. Older jobs have
them only in a campaign, so people who are added to such a job directly have no rounds.
This copies them from the campaign into the job:

- Finalised in the campaign: the job is ready, and the people who wait for it join.
- Not finalised: a draft. HR approves it and does the final review.

A job without skills and rounds in any campaign is only listed. Campaigns do not change,
nobody gets an email, and a job that has a setup is skipped, so it is safe to run again.
Joining locks the rounds of the job, and reads the match with the resume again by AI.

    python -m scripts.set_up_older_jobs            # shows what would happen
    python -m scripts.set_up_older_jobs --apply    # does it
"""

import argparse
import asyncio
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

# Imports every table, so SQLAlchemy can resolve the links between them
from scripts import worker  # noqa: F401
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.campaigns import service as campaign_service
from src.campaigns.models import Campaign, CampaignJob
from src.database import async_session_factory
from src.direct_candidates import service as direct_service
from src.exceptions import AppError
from src.jobs import service as job_service
from src.jobs.constants import JobStatus
from src.jobs.models import Job
from src.jobs.service import LinkedJob
from src.organisations.models import Organisation


@dataclass(frozen=True)
class Source:
    """The copy of a job in a campaign that has the most to take over."""

    linked: LinkedJob
    campaign: Campaign
    rounds: int
    is_complete: bool


async def find_source(session: AsyncSession, job: Job) -> Source | None:
    rows = await session.execute(
        select(CampaignJob, Campaign)
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            CampaignJob.job_id == job.id,
            CampaignJob.deleted_at.is_(None),
            Campaign.organisation_id == job.organisation_id,
            Campaign.is_direct.is_(False),
            Campaign.deleted_at.is_(None),
        )
        .order_by(CampaignJob.created_at.desc())
    )
    found: list[Source] = []
    for link, campaign in rows.all():
        linked = LinkedJob(link=link, job=job)
        skills = await campaign_service.list_job_skills(session, link.id)
        steps = await campaign_service.list_job_steps(session, link.id)
        if not skills or not steps:
            continue
        is_complete = link.finalised_at is not None and not (
            await campaign_service.find_missing_setup(session, linked)
            or await campaign_service.find_run_problems(session, linked)
        )
        found.append(Source(linked, campaign, len(steps), is_complete))
    # The newest one wins when several have the same
    return max(found, key=lambda row: (row.is_complete, row.rounds), default=None)


async def copy_setup(session: AsyncSession, job: Job, source: Source) -> None:
    """Make the setup from the campaign's copy. The caller holds the job's lock."""
    link = source.linked.link
    # Whoever finalised it in the campaign stays the one who approved it
    actor_id = link.finalised_by or source.campaign.created_by or job.created_by
    actor = await session.get(AppUser, actor_id) if actor_id else None
    if actor is None:
        raise RuntimeError("nobody is saved as the person who made it")
    context = AuthContext(
        user=actor,
        organisation=await session.get_one(Organisation, job.organisation_id),
    )
    campaign = await campaign_service.create_direct_setup(session, context, job)
    linked = await job_service.find_job(session, campaign.id, job.id)
    await campaign_service.copy_from_job(session, campaign, link, linked.link, actor.id)
    if source.is_complete:
        skills = await campaign_service.list_job_skills(session, linked.link.id)
        await job_service.copy_setup_skills(session, job, skills, actor.id)
        await campaign_service.open_direct_setup(session, context, campaign)
        await direct_service.attach_waiting(session, context, linked)
        return
    linked.link.finalised_at = linked.link.finalised_by = None
    await session.flush()


async def handle(job_id: str, *, applies: bool) -> str:
    async with async_session_factory() as session:
        if not applies:
            await session.execute(text("SET TRANSACTION READ ONLY"))
        query = select(Job).where(Job.id == job_id)
        job = await session.scalar(query.with_for_update() if applies else query)
        if job is None or job.deleted_at is not None or job.status == JobStatus.CLOSED:
            return "skipped"
        if await job_service.find_setup(session, job) is not None:
            return "skipped"
        waiting = await direct_service.count_waiting(session, job)
        label = f"{job.title or 'No title'} ({job.id}), {waiting} waiting"
        source = await find_source(session, job)
        if source is None:
            print(f"BY HAND  {label}: no rounds to copy")
            return "by hand"
        if applies:
            await copy_setup(session, job, source)
            await session.commit()
        result = "READY" if source.is_complete else "DRAFT"
        print(f"{result:<8} {label}: {source.rounds} rounds")
        return result.lower()


async def main(*, applies: bool) -> None:
    async with async_session_factory() as session:
        job_ids = list(
            await session.scalars(
                select(Job.id)
                .where(Job.deleted_at.is_(None), Job.status != JobStatus.CLOSED)
                .order_by(Job.organisation_id, Job.created_at)
            )
        )
    counts: dict[str, int] = {}
    for job_id in job_ids:
        try:
            result = await handle(job_id, applies=applies)
        except (AppError, RuntimeError) as exc:
            # Nothing of this job was saved, and the others go on
            print(f"FAILED   {job_id}: {exc}")
            result = "failed"
        counts[result] = counts.get(result, 0) + 1
    print("\n" + ", ".join(f"{name}: {count}" for name, count in counts.items()))
    if not applies:
        print("Nothing was changed. Run it again with --apply to do this.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Set up jobs made in a campaign")
    parser.add_argument("--apply", action="store_true", help="Save the changes")
    asyncio.run(main(applies=parser.parse_args().apply))
