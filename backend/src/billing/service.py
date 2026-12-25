from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.billing.constants import FREE_PLAN_CODE, PlanLimit, PlanStatus
from src.billing.models import OrganisationPlan, Plan
from src.billing.schemas import PlanRead
from src.organisations.exceptions import NotSetUpError


async def give_free_plan(
    session: AsyncSession, organisation_id: str, *, actor_id: str | None
) -> None:
    """Put a new organisation on the free plan. The caller commits."""
    plan_id = await session.scalar(
        select(Plan.id).where(Plan.code == FREE_PLAN_CODE, Plan.deleted_at.is_(None))
    )
    if plan_id is None:
        raise NotSetUpError
    row = OrganisationPlan(
        organisation_id=organisation_id, plan_id=plan_id, status=PlanStatus.ACTIVE
    )
    row.mark_created(actor_id)
    session.add(row)


async def get_plan(session: AsyncSession, organisation_id: str) -> PlanRead | None:
    plan = await session.scalar(
        select(Plan)
        .join(OrganisationPlan, OrganisationPlan.plan_id == Plan.id)
        .where(
            OrganisationPlan.organisation_id == organisation_id,
            OrganisationPlan.status == PlanStatus.ACTIVE,
            OrganisationPlan.deleted_at.is_(None),
            Plan.deleted_at.is_(None),
        )
    )
    return PlanRead.model_validate(plan) if plan else None


async def lock_limit(
    session: AsyncSession, organisation_id: str, limit: PlanLimit
) -> int | None:
    """The plan's limit, or None for no limit. Count the current use after this call.

    The organisation's plan stays locked until the caller commits, so two requests at the
    same moment cannot both take the last one.
    """
    row = await session.scalar(
        select(OrganisationPlan)
        .where(
            OrganisationPlan.organisation_id == organisation_id,
            OrganisationPlan.status == PlanStatus.ACTIVE,
            OrganisationPlan.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if row is None:
        return None
    limits = await session.scalar(select(Plan.limits).where(Plan.id == row.plan_id))
    return limits.get(limit) if limits else None
