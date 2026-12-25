"""Idempotent seed script for modules, permissions, plans, interviewers and topics.

Run with: python -m scripts.seed

Every insert matches on a natural key (e.g. a module or permission code), so
running this twice changes nothing. Existing rows are never overwritten, and rows
that were soft-deleted are not created again. Never insert dummy data here.

Roles and enabled modules belong to one organisation, so they are created when an
organisation joins. Organisations that joined before a starter role or one of its
permissions existed get it here. Organisations without credits get the free plan.
"""

import asyncio
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

# Every domain is imported so SQLAlchemy can resolve links between tables
from src.ai_interviewers.constants import STARTER_INTERVIEWERS, Language
from src.ai_interviewers.models import AiInterviewer
from src.attempts import models as attempt_models  # noqa: F401
from src.audit import models as audit_models  # noqa: F401
from src.auth import models as auth_models  # noqa: F401
from src.billing import service as billing_service
from src.billing.constants import STARTER_PLANS
from src.billing.models import BillingOrder, OrganisationPlan, Plan
from src.campaigns import models as campaign_models  # noqa: F401
from src.candidates import models as candidate_models  # noqa: F401
from src.database import async_session_factory
from src.discussion_topics.models import DiscussionTopic
from src.files import models as file_models  # noqa: F401
from src.jobs import models as job_models  # noqa: F401
from src.models import AuditedBase, generate_id
from src.organisations.constants import STARTER_ROLES, OrganisationStatus, RoleCode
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

# (title, category, field, background). Neutral on purpose: no politics, religion or
# caste, and nothing where a person's own background decides the answer
STARTER_TOPICS: list[tuple[str, str, str | None, str]] = [
    (
        "Should remote work be the default for technology companies?",
        "business",
        "it",
        (
            "Remote work saves travel and widens hiring. Offices can make learning "
            "and teamwork easier. Many companies now mix both."
        ),
    ),
    (
        "Is a four-day work week practical for most companies?",
        "business",
        "management",
        (
            "Some companies tried four days with the same pay and kept their output. "
            "Others found it hard to serve customers every day."
        ),
    ),
    (
        "Should companies hire for skills instead of degrees?",
        "business",
        "management",
        (
            "Several large employers removed degree requirements for some jobs. "
            "Degrees are still a quick signal when many people apply."
        ),
    ),
    (
        "Is it better to start a career in a start-up or in a large company?",
        "business",
        None,
        (
            "Start-ups often give wide responsibility early. Large companies often "
            "give training, structure and stability."
        ),
    ),
    (
        "Should customer support be handled mainly by AI?",
        "business",
        "marketing_sales",
        (
            "AI answers at once and at any hour. People handle unusual and emotional "
            "situations better."
        ),
    ),
    (
        "Are quick deliveries within minutes good for business in the long run?",
        "business",
        "commerce",
        "Fast delivery wins customers. It also adds cost, pressure and traffic.",
    ),
    (
        "Will AI create more jobs than it replaces?",
        "technology",
        None,
        (
            "Earlier technologies removed some work and created other work. How fast "
            "people can learn new skills matters."
        ),
    ),
    (
        "Should beginners use AI tools while they learn to code?",
        "technology",
        "it",
        (
            "AI tools explain and speed up work. Beginners may also skip the practice "
            "that builds understanding."
        ),
    ),
    (
        "Should companies prefer open-source software to paid products?",
        "technology",
        "it",
        (
            "Open source gives control and lower licence costs. Paid products come "
            "with support and clear responsibility."
        ),
    ),
    (
        "Are electric vehicles ready to replace petrol cars in cities?",
        "technology",
        "engineering",
        (
            "Running costs and city air speak for them. Charging, price and batteries "
            "are still questions."
        ),
    ),
    (
        "Should every app offer a way to limit its own use?",
        "technology",
        "design",
        (
            "Reminders and limits can help people. Some see them as the user's own "
            "responsibility."
        ),
    ),
    (
        "Has social media improved the way we communicate?",
        "social",
        None,
        (
            "It connects people across distance and gives many a voice. It can also "
            "shorten attention and spread wrong information."
        ),
    ),
    (
        "Should volunteering be part of every college course?",
        "social",
        "education",
        (
            "Volunteering builds experience and helps communities. When it is "
            "required, it may lose its meaning."
        ),
    ),
    (
        "Is online learning as good as classroom learning?",
        "social",
        "education",
        (
            "Online courses are flexible and cheaper. Classrooms offer contact, "
            "routine and practice together."
        ),
    ),
    (
        "Should cities close their centres to private cars?",
        "social",
        "engineering",
        (
            "Fewer cars mean cleaner air and safer streets. Shops, deliveries and "
            "people with limited mobility need good alternatives."
        ),
    ),
    (
        "Should short videos be used for serious education?",
        "current_affairs",
        "education",
        (
            "Short videos reach many people and are easy to repeat. Some subjects "
            "need more time and depth."
        ),
    ),
    (
        "Should single-use plastic be replaced everywhere?",
        "current_affairs",
        "commerce",
        (
            "Plastic waste harms nature. Replacements can cost more, and in medicine "
            "single-use products protect people."
        ),
    ),
    (
        "Are digital payments making us spend more?",
        "current_affairs",
        "commerce",
        (
            "Digital payments are quick and leave a record. Paying without cash can "
            "make spending easier to overlook."
        ),
    ),
    (
        "Is failure a better teacher than success?",
        "abstract",
        None,
        "Failure shows what to change. Success shows what works and gives confidence.",
    ),
    (
        "Does more choice make people happier?",
        "abstract",
        None,
        (
            "Choice gives freedom. Too many options can make decisions slow and leave "
            "doubts."
        ),
    ),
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
    """Add starter roles and their permissions that existing organisations lack.

    Each organisation has its own copy. One that it changed or deleted stays as it is.
    """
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
    granted: set[tuple[str, str]] = set()
    # Only a person in the organisation adds with a membership or takes access away
    changed_role_ids: set[str] = set()
    for row in await session.scalars(select(RolePermission)):
        granted.add((row.role_id, row.permission_id))
        if row.granted_by_membership_id is not None or row.deleted_at is not None:
            changed_role_ids.add(row.role_id)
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
            if (
                role is None
                or role.deleted_at is not None
                or role.id in changed_role_ids
            ):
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


async def seed_plans(session: AsyncSession) -> None:
    """Add the plans that are missing. Prices the platform admin changed stay."""
    for position, (code, name, description, price, credits, days) in enumerate(
        STARTER_PLANS
    ):
        await get_or_create(
            session,
            Plan,
            {"code": code},
            {
                "name": name,
                "description": description,
                "price_minor": price,
                "included_credits": credits,
                "valid_days": days,
                "position": position,
            },
        )


async def seed_missing_credits(session: AsyncSession) -> None:
    """Start the free plan for joined organisations that never had any credits."""
    organisation_ids = await session.scalars(
        select(Organisation.id).where(
            Organisation.deleted_at.is_(None),
            Organisation.status != OrganisationStatus.INVITED,
            Organisation.id.not_in(select(OrganisationPlan.organisation_id)),
            Organisation.id.not_in(select(BillingOrder.organisation_id)),
        )
    )
    for organisation_id in organisation_ids.all():
        await billing_service.start_credits(session, organisation_id, actor_id=None)


async def seed_ai_interviewers(session: AsyncSession) -> None:
    """Add the first interviewers once. Later changes and deletions stay."""
    if await session.scalar(select(AiInterviewer.id).limit(1)) is not None:
        return
    for name, role, voice, instructions in STARTER_INTERVIEWERS:
        details = {
            "name": name,
            "role": role,
            "voice": voice.value,
            "language": Language.ENGLISH_INDIA.value,
            "instructions": instructions,
        }
        session.add(
            AiInterviewer(
                **details, published=details, version=1, published_at=datetime.now(UTC)
            )
        )


async def seed_discussion_topics(session: AsyncSession) -> None:
    """Add Verviq's topics by title. Deleted and changed ones stay as they are."""
    known = set(
        await session.scalars(
            select(func.lower(DiscussionTopic.title)).where(
                DiscussionTopic.organisation_id.is_(None)
            )
        )
    )
    for title, category, field, description in STARTER_TOPICS:
        if title.lower() not in known:
            session.add(
                DiscussionTopic(
                    title=title,
                    category=category,
                    field=field,
                    description=description,
                    minutes=10,
                )
            )


async def seed() -> None:
    async with async_session_factory() as session:
        await seed_modules(session)
        await seed_starter_roles(session)
        await seed_plans(session)
        await seed_missing_credits(session)
        await seed_ai_interviewers(session)
        await seed_discussion_topics(session)
        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
