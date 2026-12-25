"""Idempotent seed script for modules, permissions and other platform master data.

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
from src.ai_usage import models as ai_usage_models  # noqa: F401
from src.assessments import models as assessments_models  # noqa: F401
from src.audit import models as audit_models  # noqa: F401
from src.auth import models as auth_models  # noqa: F401
from src.background_jobs import models as background_jobs_models  # noqa: F401
from src.billing import models as billing_models  # noqa: F401
from src.campaigns import models as campaigns_models  # noqa: F401
from src.candidate_access import models as candidate_access_models  # noqa: F401
from src.candidates import models as candidates_models  # noqa: F401
from src.database import async_session_factory
from src.files import models as files_models  # noqa: F401
from src.group_discussions.models import GdTopic
from src.interviews.models import AIInterviewer
from src.models import AuditedBase
from src.organisations.models import AccessModule, Permission
from src.reports import models as reports_models  # noqa: F401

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

# "default" means no voice is chosen yet; set a real one with the voice service
AI_INTERVIEWERS: list[dict[str, str]] = [
    {
        "role_type": "hr",
        "name": "HR interviewer",
        "avatar_key": "hr_default",
        "voice": "default",
        "instructions": (
            "Friendly and clear. Ask about background, motivation and teamwork. "
            "One question at a time."
        ),
    },
    {
        "role_type": "field",
        "name": "Field expert",
        "avatar_key": "field_default",
        "voice": "default",
        "instructions": (
            "Ask practical questions for the job's field and skills. Follow up on "
            "vague answers. Never reveal the expected answer."
        ),
    },
    {
        "role_type": "management",
        "name": "Management interviewer",
        "avatar_key": "management_default",
        "voice": "default",
        "instructions": (
            "Calm and direct. Ask about priorities, ownership and decisions."
        ),
    },
]

# (title, field); a blank field fits any job
GD_TOPICS: list[tuple[str, str]] = [
    ("Should companies let people work from home?", ""),
    ("Will AI create more jobs than it removes?", ""),
    ("Is teamwork more important than individual talent?", ""),
    ("Should customer trust matter more than quick sales?", "marketing_sales"),
    ("Should schools allow AI tools for homework?", "education"),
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


async def seed_ai_interviewers(session: AsyncSession) -> None:
    for interviewer in AI_INTERVIEWERS:
        values = dict(interviewer)
        match = {"organisation_id": None, "avatar_key": values.pop("avatar_key")}
        await get_or_create(session, AIInterviewer, match, values)


async def seed_gd_topics(session: AsyncSession) -> None:
    for title, field in GD_TOPICS:
        await get_or_create(
            session,
            GdTopic,
            {"organisation_id": None, "title": title},
            {"field": field},
        )


async def seed() -> None:
    async with async_session_factory() as session:
        await seed_modules(session)
        await seed_ai_interviewers(session)
        await seed_gd_topics(session)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
