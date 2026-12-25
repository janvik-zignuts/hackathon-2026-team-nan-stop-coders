"""Idempotent seed script for access modules, permissions and the free plan.

Run with: python -m scripts.seed

Every insert matches on a natural key (e.g. a module or permission code), so
running this twice changes nothing. Existing rows are never overwritten, and rows
that were soft-deleted are not created again. Never insert dummy data here.

Roles and enabled modules belong to one organisation, so they are created when an
organisation joins. Organisations that joined before a starter role or one of its
permissions existed get it here. Organisations without a plan get the free one.
"""

import asyncio
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Every domain is imported so SQLAlchemy can resolve links between tables
from src.audit import models as audit_models  # noqa: F401
from src.auth import models as auth_models  # noqa: F401
from src.billing.constants import FREE_PLAN_CODE, FREE_PLAN_LIMITS, PlanStatus
from src.billing.models import OrganisationPlan, Plan
from src.database import async_session_factory
from src.models import AuditedBase, generate_id
from src.organisations.constants import STARTER_ROLES, RoleCode
from src.organisations.models import (
    AccessModule,
    Organisation,
    OrganisationRole,
    Permission,
    RolePermission,
)

# (code, name, is_core, actions), in menu order
MODULES: list[tuple[str, str, bool, tuple[str, ...]]] = [
    ("dashboard", "Dashboard", True, ("read",)),
    ("campaigns", "Jobs", False, ("read", "create", "update", "delete")),
    (
        "candidates",
        "Candidates",
        False,
        ("read", "create", "update", "delete", "invite", "review"),
    ),
    (
        "templates",
        "Templates",
        False,
        ("read", "create", "update", "delete", "approve"),
    ),
    ("interviews", "AI interviews", False, ("read",)),
    ("practicals", "Practical assessments", False, ("read",)),
    ("group_discussions", "Group discussions", False, ("read", "create", "manage")),
    ("reports", "Reports", False, ("read", "create", "decide")),
    ("team", "Team", True, ("read", "invite", "update", "manage_roles")),
    ("settings", "Settings", True, ("read", "update")),
]


async def get_or_create[ModelT: AuditedBase](
    session: AsyncSession,
    model: type[ModelT],
    match: dict[str, Any],
    values: dict[str, Any],
) -> ModelT:
    query = select(model).filter_by(**match).limit(1)
    row = (await session.execute(query)).scalar_one_or_none()
    if row is None:
        row = model(**match, **values)
        session.add(row)
        await session.flush()
    return row


async def seed_modules(session: AsyncSession) -> None:
    for position, (code, name, is_core, actions) in enumerate(MODULES, start=1):
        module = await get_or_create(
            session,
            AccessModule,
            {"code": code},
            {"name": name, "is_core": is_core, "position": position},
        )
        for action in actions:
            await get_or_create(
                session,
                Permission,
                {"code": f"{code}.{action}"},
                {"module_id": module.id},
            )


async def seed_starter_roles(session: AsyncSession) -> None:
    """Add starter roles and their permissions that existing organisations lack."""
    permissions = {
        row.code: row.id
        for row in await session.scalars(
            select(Permission).where(Permission.deleted_at.is_(None))
        )
    }
    organisation_ids = list(
        await session.scalars(
            select(Organisation.id).where(Organisation.deleted_at.is_(None))
        )
    )
    # Deleted rows count too, so access that was taken away is not given again
    granted = {
        (role_id, permission_id)
        for role_id, permission_id in await session.execute(
            select(RolePermission.role_id, RolePermission.permission_id)
        )
    }
    roles = list(await session.scalars(select(OrganisationRole)))
    for organisation_id in organisation_ids:
        own = [role for role in roles if role.organisation_id == organisation_id]
        by_code = {role.code: role for role in own if role.code}
        names = {role.name.lower() for role in own if role.deleted_at is None}
        wanted = [
            (by_code.get(RoleCode.ORGANISATION_ADMIN), frozenset(permissions)),
        ]
        for code, name, description, codes in STARTER_ROLES:
            role = by_code.get(code)
            # A custom role may already use the name
            if role is None and name.lower() not in names:
                role = OrganisationRole(
                    id=generate_id(),
                    organisation_id=organisation_id,
                    code=code,
                    name=name,
                    description=description,
                    is_system=True,
                )
                session.add(role)
                await session.flush()
            wanted.append((role, codes))
        for role, codes in wanted:
            if role is None or role.deleted_at is not None:
                continue
            for code in codes:
                if (role.id, permissions[code]) not in granted:
                    session.add(
                        RolePermission(
                            organisation_id=organisation_id,
                            role_id=role.id,
                            permission_id=permissions[code],
                        )
                    )


async def seed_free_plan(session: AsyncSession) -> None:
    """Add the free plan, and put organisations on it that have no active plan."""
    plan = await get_or_create(
        session,
        Plan,
        {"code": FREE_PLAN_CODE},
        {
            "name": "Free",
            "description": "The plan every organisation starts on",
            "limits": FREE_PLAN_LIMITS,
        },
    )
    with_plan = select(OrganisationPlan.organisation_id).where(
        OrganisationPlan.status == PlanStatus.ACTIVE,
        OrganisationPlan.deleted_at.is_(None),
    )
    without_plan = await session.scalars(
        select(Organisation.id).where(
            Organisation.deleted_at.is_(None), Organisation.id.not_in(with_plan)
        )
    )
    for organisation_id in without_plan.all():
        session.add(OrganisationPlan(organisation_id=organisation_id, plan_id=plan.id))


async def seed() -> None:
    async with async_session_factory() as session:
        await seed_modules(session)
        await seed_starter_roles(session)
        await seed_free_plan(session)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
