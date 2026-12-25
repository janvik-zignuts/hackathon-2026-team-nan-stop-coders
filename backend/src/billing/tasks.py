"""Run by the worker every minute, see scripts/worker.py."""

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import and_, or_, select, update

from src.auth.models import AppUser
from src.billing import service
from src.billing.constants import (
    EXPIRY_WARNING,
    LOW_CREDITS_PERCENT,
    NOTICE_BATCH,
    PackStatus,
)
from src.billing.models import OrganisationPlan
from src.billing.schemas import CreditPack, CreditSummary
from src.database import async_session_factory
from src.email import service as email_service
from src.organisations.constants import OrganisationStatus
from src.organisations.models import Membership, Organisation


async def close_expired_packs() -> None:
    """Record credits that expired. They could not be used since that moment already."""
    async with async_session_factory() as session:
        organisation_ids = list(
            await session.scalars(
                select(OrganisationPlan.organisation_id)
                .where(
                    OrganisationPlan.status == PackStatus.ACTIVE,
                    OrganisationPlan.ends_at <= datetime.now(UTC),
                    OrganisationPlan.deleted_at.is_(None),
                )
                .distinct()
                .limit(NOTICE_BATCH)
            )
        )
    for organisation_id in organisation_ids:
        async with async_session_factory() as session:
            for pack in await service.lock_expired_packs(session, organisation_id):
                service.close_expired_pack(session, pack)
            await session.commit()


async def warn_owners() -> None:
    """Email owners once when their credits run low, run out or end soon."""
    now = datetime.now(UTC)
    pack = OrganisationPlan
    has_low_credits = (
        pack.credits_left * 100 <= pack.credits_total * LOW_CREDITS_PERCENT
    )
    async with async_session_factory() as session:
        rows = await session.execute(
            select(Organisation.id, Organisation.name, AppUser.email)
            .join(pack, pack.organisation_id == Organisation.id)
            .join(
                Membership,
                and_(
                    Membership.organisation_id == Organisation.id,
                    Membership.is_owner,
                    Membership.deleted_at.is_(None),
                ),
            )
            .join(
                AppUser,
                and_(
                    AppUser.id == Membership.user_id,
                    AppUser.is_active,
                    AppUser.deleted_at.is_(None),
                ),
            )
            .where(
                Organisation.status == OrganisationStatus.ACTIVE,
                Organisation.deleted_at.is_(None),
                pack.status == PackStatus.ACTIVE,
                pack.deleted_at.is_(None),
                or_(pack.ends_at.is_(None), pack.ends_at > now),
                or_(
                    and_(pack.low_warned_at.is_(None), has_low_credits),
                    and_(pack.empty_warned_at.is_(None), pack.credits_left == 0),
                    and_(
                        pack.expiry_warned_at.is_(None),
                        pack.credits_left > 0,
                        pack.ends_at <= now + EXPIRY_WARNING,
                    ),
                ),
            )
            .distinct()
            .limit(NOTICE_BATCH)
        )
        owners = [(row[0], row[1], row[2]) for row in rows]
    for organisation_id, name, email in owners:
        await _warn_owner(organisation_id, name, email)


async def _warn_owner(organisation_id: str, name: str, email: str) -> None:
    now = datetime.now(UTC)
    async with async_session_factory() as session:
        credits = await service.read_credits(session, organisation_id)
        ending = _find_ending(credits, now)
        total = sum(pack.credits_total for pack in credits.packs)
        is_empty = credits.credits_left == 0
        is_low = credits.credits_left * 100 <= total * LOW_CREDITS_PERCENT
        new_low = new_empty = False
        packs = await session.scalars(
            select(OrganisationPlan)
            .where(OrganisationPlan.id.in_([pack.id for pack in credits.packs]))
            .order_by(OrganisationPlan.id)
            # Two workers must not send the same warning
            .with_for_update()
        )
        # Saved before the email, so a crash can lose a warning but never repeats one.
        # A pack that is low while others are full is marked too: they are used next
        new_ending = []
        for pack in packs:
            values: dict[str, datetime] = {}
            if pack.credits_left == 0 and pack.empty_warned_at is None:
                values["empty_warned_at"] = now
                new_empty = True
            if (
                pack.credits_left * 100 <= pack.credits_total * LOW_CREDITS_PERCENT
                and pack.low_warned_at is None
            ):
                values["low_warned_at"] = now
                new_low = True
            if pack.expiry_warned_at is None and pack.id in {p.id for p in ending}:
                values["expiry_warned_at"] = now
                new_ending.append(pack.id)
            if values:
                await session.execute(
                    update(OrganisationPlan)
                    .where(OrganisationPlan.id == pack.id)
                    .values(**values, updated_by=None)
                    .execution_options(synchronize_session=False)
                )
        await session.commit()

    # The session is closed first, so no connection waits for the email service
    if is_empty and new_empty:
        await email_service.send_no_credits(to=email, organisation_name=name)
    elif is_low and new_low:
        await email_service.send_low_credits(
            to=email, organisation_name=name, credits_left=credits.credits_left
        )
    soon = [pack for pack in ending if pack.id in new_ending]
    if soon:
        await email_service.send_credits_ending(
            to=email,
            organisation_name=name,
            credits=sum(pack.credits_left for pack in soon),
            ends_at=min(pack.ends_at for pack in soon if pack.ends_at),
        )


def _find_ending(credits: CreditSummary, now: datetime) -> Sequence[CreditPack]:
    return [
        pack
        for pack in credits.packs
        if pack.credits_left > 0
        and pack.ends_at is not None
        and pack.ends_at <= now + EXPIRY_WARNING
    ]
