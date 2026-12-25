"""Idempotent seed script for access modules and permissions.

Run with: python -m scripts.seed

Every insert matches on a natural key (e.g. a module or permission code), so
running this twice changes nothing. Existing rows are never overwritten, and rows
that were soft-deleted are not created again. Never insert dummy data here.

Roles and enabled modules belong to one organisation, so they are created when an
organisation joins, not here.
"""

import asyncio
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Every domain is imported so SQLAlchemy can resolve links between tables
from src.audit import models as audit_models  # noqa: F401
from src.auth import models as auth_models  # noqa: F401
from src.database import async_session_factory
from src.models import AuditedBase
from src.organisations.models import AccessModule, Permission

# (code, name, is_core, actions), in menu order
MODULES: list[tuple[str, str, bool, tuple[str, ...]]] = [
    ("dashboard", "Dashboard", True, ("read",)),
    ("campaigns", "Jobs", False, ("read", "create", "update", "delete")),
    (
        "candidates",
        "Candidates",
        False,
        ("read", "create", "update", "delete", "invite"),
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


async def seed() -> None:
    async with async_session_factory() as session:
        await seed_modules(session)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
