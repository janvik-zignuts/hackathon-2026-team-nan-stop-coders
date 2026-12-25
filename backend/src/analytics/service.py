from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.analytics.constants import (
    MAX_DASHBOARD_ACTIONS,
    MAX_RECENT_INTERVIEWS,
    SCORE_RANGES,
)
from src.analytics.exceptions import DateOrderError
from src.analytics.schemas import (
    CampaignAnalytics,
    Dashboard,
    Funnel,
    RecentInterview,
    RoundAnalytics,
    ScoreRange,
    StepAnalytics,
    StepNumbers,
)
from src.attempts.constants import AttemptState
from src.attempts.models import Attempt
from src.auth.service import AuthContext
from src.billing import service as billing_service
from src.campaigns import service as campaign_service
from src.campaigns.constants import CampaignStatus, StepKind
from src.campaigns.models import (
    Campaign,
    CampaignJob,
    CampaignReviewer,
    CampaignStep,
)
from src.campaigns.schemas import StageCounts
from src.candidates.constants import FINAL_STAGES, ROUND_STAGES, Stage
from src.candidates.models import Application
from src.jobs.constants import CampaignJobStatus
from src.jobs.models import Job
from src.organisations.models import OrganisationSettings
from src.reports import service as report_service
from src.reports.constants import MAX_COMPUTED_APPLICATIONS
from src.reports.schemas import HomeActions
from src.reports.utils import ApplicationOverview, round_ratio
from src.reviews.models import Decision


@dataclass(frozen=True)
class AnalyticsFilter:
    """Days are in the organisation's timezone, and both ends are included."""

    from_day: date | None = None
    to_day: date | None = None
    job_id: str | None = None


def _sees_all_candidates(context: AuthContext) -> bool:
    return "candidates.read" in context.permissions


def _is_assigned(context: AuthContext) -> ColumnElement[bool]:
    return exists().where(
        CampaignReviewer.campaign_id == Campaign.id,
        CampaignReviewer.user_id == context.user.id,
        CampaignReviewer.deleted_at.is_(None),
    )


def _visible_campaigns(context: AuthContext) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [
        Campaign.organisation_id == context.organisation_id,
        Campaign.deleted_at.is_(None),
        Campaign.is_direct.is_(False),
    ]
    if "campaigns.read" not in context.permissions:
        conditions.append(_is_assigned(context))
    return conditions


async def _match_applications(
    session: AsyncSession, context: AuthContext, filters: AnalyticsFilter
) -> list[ColumnElement[bool]]:
    if filters.from_day and filters.to_day and filters.from_day > filters.to_day:
        raise DateOrderError
    conditions: list[ColumnElement[bool]] = [
        Application.organisation_id == context.organisation_id,
        Application.deleted_at.is_(None),
        Application.withdrawn_at.is_(None),
    ]
    if filters.job_id is not None:
        conditions.append(Application.job_id == filters.job_id)
    if filters.from_day or filters.to_day:
        timezone = await session.scalar(
            select(OrganisationSettings.timezone).where(
                OrganisationSettings.organisation_id == context.organisation_id,
                OrganisationSettings.deleted_at.is_(None),
            )
        )
        zone = ZoneInfo(timezone) if timezone else UTC
        if filters.from_day:
            start = datetime.combine(filters.from_day, time.min, zone)
            conditions.append(Application.created_at >= start)
        if filters.to_day:
            end = datetime.combine(filters.to_day + timedelta(days=1), time.min, zone)
            conditions.append(Application.created_at < end)
    return conditions


# Dashboard


async def read_dashboard(
    session: AsyncSession, context: AuthContext, filters: AnalyticsFilter
) -> Dashboard:
    visible = _visible_campaigns(context)
    matching = await _match_applications(session, context, filters)

    rows = await session.execute(
        select(Campaign.status, func.count()).where(*visible).group_by(Campaign.status)
    )
    campaigns = {status: number for status, number in rows}
    open_jobs = await session.scalar(
        select(func.count(CampaignJob.job_id.distinct()))
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            *visible,
            Campaign.status == CampaignStatus.PUBLISHED,
            CampaignJob.status == CampaignJobStatus.ACTIVE,
            CampaignJob.deleted_at.is_(None),
        )
    )
    people = await session.execute(
        select(
            Application.stage,
            func.count(),
            func.count().filter(Application.on_hold),
        )
        .join(Campaign, Campaign.id == Application.campaign_id)
        .where(*visible, *matching)
        .group_by(Application.stage)
    )
    stages = dict.fromkeys(StageCounts.model_fields, 0)
    on_hold = 0
    for stage, number, held in people:
        stages[stage] = number
        on_hold += held if stage not in FINAL_STAGES else 0

    actions = await report_service.list_home_actions(session, context)
    return Dashboard(
        has_campaigns=bool(campaigns),
        open_jobs=open_jobs or 0,
        open_campaigns=campaigns.get(CampaignStatus.PUBLISHED, 0),
        draft_campaigns=campaigns.get(CampaignStatus.DRAFT, 0),
        candidates=sum(stages.values()),
        on_hold=on_hold,
        stages=StageCounts(**stages),
        recent_interviews=await _list_recent_interviews(session, context, matching),
        actions=HomeActions(
            items=actions.items[:MAX_DASHBOARD_ACTIONS], total=actions.total
        ),
        credits_left=(
            await billing_service.count_credits(session, context.organisation_id)
            if _sees_all_candidates(context)
            else None
        ),
    )


async def _list_recent_interviews(
    session: AsyncSession, context: AuthContext, matching: list[ColumnElement[bool]]
) -> list[RecentInterview]:
    query = (
        select(Attempt, Application, Campaign.name, Job.title)
        .join(Application, Application.id == Attempt.application_id)
        .join(CampaignStep, CampaignStep.id == Attempt.step_id)
        .join(Campaign, Campaign.id == Application.campaign_id)
        .join(Job, Job.id == Application.job_id)
        .where(
            *matching,
            Campaign.organisation_id == context.organisation_id,
            Campaign.deleted_at.is_(None),
            CampaignStep.kind == StepKind.INTERVIEW,
            Attempt.deleted_at.is_(None),
        )
        .order_by(Attempt.started_at.desc(), Attempt.id)
        .limit(MAX_RECENT_INTERVIEWS)
    )
    # `campaigns.read` opens every campaign, but not the candidates in it
    if not _sees_all_candidates(context):
        query = query.where(_is_assigned(context))
    return [
        RecentInterview(
            application_id=application.id,
            campaign_id=application.campaign_id,
            campaign_name=campaign_name,
            job_title=job_title,
            candidate_name=application.name,
            state=AttemptState(attempt.state),
            started_at=attempt.started_at,
            submitted_at=attempt.submitted_at,
        )
        for attempt, application, campaign_name, job_title in await session.execute(
            query
        )
    ]


# One campaign


async def read_campaign_analytics(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    filters: AnalyticsFilter,
) -> CampaignAnalytics:
    campaign = await campaign_service.get_campaign(session, context, campaign_id)
    matching = await _match_applications(session, context, filters)
    applications = list(
        await session.scalars(
            select(Application)
            .where(Application.campaign_id == campaign.id, *matching)
            .order_by(Application.created_at.desc(), Application.id.desc())
            # One more than the limit is enough to see that people are missing
            .limit(MAX_COMPUTED_APPLICATIONS + 1)
        )
    )
    truncated = len(applications) > MAX_COMPUTED_APPLICATIONS
    applications = applications[:MAX_COMPUTED_APPLICATIONS]
    steps = await campaign_service.list_campaign_steps(session, [campaign.id])
    skills = await campaign_service.list_campaign_skills(session, [campaign.id])
    # Scores are calculated and never stored, so this uses the same rules as the reports
    overviews = await report_service.load_overviews(
        session, applications, steps, skills
    )
    moved_on = await _list_moved_on(
        session, [row.id for row in applications if row.stage == Stage.REJECTED]
    )
    steps_by_job = campaign_service.group_by_job(steps)

    stages = dict.fromkeys(StageCounts.model_fields, 0)
    invited = started = completed = 0
    for application in applications:
        stages[application.stage] += 1
        facts = overviews[application.id].facts
        has_started = bool(facts.attempts)
        needed = [
            step
            for step in steps_by_job.get(application.campaign_job_id, [])
            if step.id not in facts.left_out
        ]
        started += has_started
        invited += (
            has_started
            or application.id in moved_on
            or application.stage not in (Stage.APPLIED, Stage.REJECTED)
        )
        completed += has_started and all(facts.counted(step.id) for step in needed)

    job_ids = {
        link_id: job_id
        for link_id, job_id in await session.execute(
            select(CampaignJob.id, CampaignJob.job_id).where(
                CampaignJob.campaign_id == campaign.id
            )
        )
    }
    marks_hidden = not _sees_all_candidates(context)
    totals = [
        overview.score.total
        for overview in overviews.values()
        if overview.score.total is not None
    ]
    return CampaignAnalytics(
        campaign_id=campaign.id,
        has_candidates=bool(applications),
        funnel=Funnel(
            applied=len(applications),
            invited=invited,
            started=started,
            completed=completed,
            selected=stages[Stage.SELECTED],
        ),
        stages=StageCounts(**stages),
        completion_rate=round_ratio(100 * completed, invited) if invited else None,
        steps=[
            StepAnalytics(
                kind=kind,
                **_count_steps(
                    {step.id for step in steps if step.kind == kind},
                    overviews.values(),
                    marks_hidden=marks_hidden,
                ).model_dump(),
            )
            for kind in StepKind
            if any(step.kind == kind for step in steps)
        ],
        rounds=[
            RoundAnalytics(
                step_id=step.id,
                job_id=job_ids[step.campaign_job_id],
                kind=StepKind(step.kind),
                name=step.name,
                position=step.position,
                **_count_steps(
                    {step.id}, overviews.values(), marks_hidden=marks_hidden
                ).model_dump(),
            )
            for step in steps
        ],
        marks_hidden=marks_hidden,
        scored=None if marks_hidden else len(totals),
        average_score=None if marks_hidden else _average(totals),
        score_ranges=(
            []
            if marks_hidden
            else [
                ScoreRange(
                    lowest=lowest,
                    highest=highest,
                    candidates=sum(lowest <= total <= highest for total in totals),
                )
                for lowest, highest in SCORE_RANGES
            ]
        ),
        truncated=truncated,
    )


def _average(scores: list[int]) -> int | None:
    return round_ratio(sum(scores), len(scores)) if scores else None


async def _list_moved_on(
    session: AsyncSession, application_ids: Collection[str]
) -> set[str]:
    """Rejected people who had reached a step before, also without starting it."""
    if not application_ids:
        return set()
    rows = await session.scalars(
        select(Decision.application_id)
        .where(
            Decision.application_id.in_(application_ids),
            Decision.deleted_at.is_(None),
            or_(
                Decision.from_stage.in_(ROUND_STAGES),
                Decision.to_stage.in_(ROUND_STAGES),
            ),
        )
        .distinct()
    )
    return set(rows)


def _count_steps(
    step_ids: Collection[str],
    overviews: Collection[ApplicationOverview],
    *,
    marks_hidden: bool,
) -> StepNumbers:
    """How these rounds go, together."""
    results = [
        result
        for overview in overviews
        for result in overview.score.steps
        if result.step_id in step_ids
    ]
    return StepNumbers(
        started=sum(
            any(attempt.step_id in step_ids for attempt in overview.facts.attempts)
            for overview in overviews
        ),
        finished=sum(
            any(overview.facts.counted(step_id) for step_id in step_ids)
            for overview in overviews
        ),
        average_score=(
            None
            if marks_hidden
            else _average([r.score for r in results if r.score is not None])
        ),
        below_pass_mark=(
            None if marks_hidden else sum(result.below_pass_mark for result in results)
        ),
    )
