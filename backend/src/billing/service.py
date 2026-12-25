from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import (
    ColumnElement,
    Date,
    and_,
    cast,
    exists,
    func,
    literal,
    not_,
    null,
    or_,
    select,
    true,
    union_all,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.models import AppUser
from src.auth.utils import build_link, create_link_token, hash_token
from src.billing.config import billing_settings
from src.billing.constants import (
    BUSINESS_TIMEZONE,
    CHECKOUT_LIFETIME,
    CHECKOUT_LINK_PATH,
    CREDIT_NOTE_PREFIX,
    CURRENCY,
    FREE_PLAN_CODE,
    INVOICE_PREFIX,
    STATES,
    AuditAction,
    CreditKind,
    InvoiceKind,
    OrderStatus,
    OrderTerms,
    PackStatus,
    PaymentMethod,
    PaymentResult,
    PaymentStatus,
)
from src.billing.exceptions import (
    AlreadyRefundedError,
    AmountNoteNeededError,
    CheckoutNotValidError,
    FreePlanFixedError,
    FreePlanUsedError,
    NoPackError,
    NotEnoughCreditsError,
    OrderBeingCheckedError,
    OrderNotOpenError,
    PlanCodeInUseError,
    PlanNotAvailableError,
    ReferenceUsedError,
    RefundReferenceNeededError,
    RefundRefusedError,
    RefundTooHighError,
)
from src.billing.models import (
    BillingOrder,
    BillingProfile,
    CreditTransaction,
    FailedPayment,
    Invoice,
    OrganisationPlan,
    Payment,
    Plan,
)
from src.billing.schemas import (
    AdminOrder,
    AdminPlan,
    BillingDetails,
    BillingOverview,
    CheckoutRead,
    CreditAdjustment,
    CreditPack,
    CreditSummary,
    CreditTransactionRead,
    InvoiceItem,
    InvoiceParty,
    InvoiceRead,
    OrderRead,
    PaymentAccount,
    PaymentCreate,
    PaymentDetails,
    PaymentRead,
    PlanCreate,
    PlanGrant,
    PlanRead,
    PlanUpdate,
    PublicPlan,
    RefundCreate,
    StateOption,
)
from src.billing.utils import (
    calculate_tax,
    create_reference,
    format_invoice_number,
    invoice_series,
    split_tax,
    today,
)
from src.candidates.models import Application
from src.exceptions import NotFoundError
from src.models import AuditedBase, generate_id
from src.organisations.constants import OrganisationStatus
from src.organisations.exceptions import NotSetUpError
from src.organisations.models import Organisation
from src.pagination import PaginationParams, fetch_page
from src.razorpay import client as razorpay_client
from src.razorpay.config import razorpay_settings
from src.razorpay.exceptions import RazorpayRefusedError
from src.razorpay.schemas import RazorpayPayment, RazorpayRefund

# Actor of a person who pays with a private link, before anyone has a login
CUSTOMER_ACTOR = "customer"
# Actor of what Razorpay reports
RAZORPAY_ACTOR = "razorpay"

# Shared helpers


def _record(
    session: AsyncSession,
    *,
    actor: AppUser | None,
    organisation_id: str | None,
    action: AuditAction,
    entity: AuditedBase,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    actor_label: str = CUSTOMER_ACTOR,
) -> None:
    audit_service.record_event(
        session,
        action=action,
        entity_type=entity.__tablename__,
        entity_id=entity.id,
        organisation_id=organisation_id,
        actor_id=actor.id if actor else None,
        actor_label=actor.name if actor else actor_label,
        before=before,
        after=after,
    )


async def _lock_organisation(
    session: AsyncSession, organisation_id: str
) -> Organisation:
    """Every change of orders and credits takes this lock first, one at a time.

    key_share lets others still add rows that point to the organisation.
    """
    organisation = await session.scalar(
        select(Organisation)
        .where(Organisation.id == organisation_id, Organisation.deleted_at.is_(None))
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    if organisation is None:
        raise NotFoundError
    return organisation


# Plans


async def _find_plan(session: AsyncSession, code: str, *, public_only: bool) -> Plan:
    query = select(Plan).where(
        Plan.code == code, Plan.is_active, Plan.deleted_at.is_(None)
    )
    if public_only:
        query = query.where(Plan.is_public)
    plan = await session.scalar(query)
    if plan is None:
        if code == FREE_PLAN_CODE:
            raise NotSetUpError
        raise PlanNotAvailableError
    return plan


async def list_public_plans(session: AsyncSession) -> list[PublicPlan]:
    plans = await session.scalars(
        select(Plan)
        .where(Plan.is_public, Plan.is_active, Plan.deleted_at.is_(None))
        .order_by(Plan.position, Plan.price_minor, Plan.code)
    )
    percent = billing_settings.gst_percent
    items = []
    for plan in plans:
        tax = calculate_tax(plan.price_minor, percent)
        items.append(
            PublicPlan(
                **PlanRead.model_validate(plan).model_dump(),
                tax_percent=percent,
                tax_minor=tax,
                total_minor=plan.price_minor + tax,
            )
        )
    return items


async def list_plans(session: AsyncSession) -> list[AdminPlan]:
    in_use = (
        select(func.count(OrganisationPlan.organisation_id.distinct()))
        .join(Organisation, Organisation.id == OrganisationPlan.organisation_id)
        .where(
            OrganisationPlan.plan_id == Plan.id,
            Organisation.deleted_at.is_(None),
            *_is_running(datetime.now(UTC)),
        )
        .correlate(Plan)
        .scalar_subquery()
    )
    rows = await session.execute(
        select(Plan, in_use)
        .where(Plan.deleted_at.is_(None))
        .order_by(Plan.position, Plan.price_minor, Plan.code)
    )
    return [_admin_plan(plan, count) for plan, count in rows]


def _admin_plan(plan: Plan, active_organisations: int) -> AdminPlan:
    return AdminPlan(
        **PlanRead.model_validate(plan).model_dump(),
        id=plan.id,
        is_public=plan.is_public,
        is_active=plan.is_active,
        position=plan.position,
        active_organisations=active_organisations,
    )


async def _read_plan(session: AsyncSession, plan_id: str) -> AdminPlan:
    return next(plan for plan in await list_plans(session) if plan.id == plan_id)


async def create_plan(
    session: AsyncSession, actor: AppUser, data: PlanCreate
) -> AdminPlan:
    plan = Plan(id=generate_id(), currency=CURRENCY, **data.model_dump())
    plan.mark_created(actor.id)
    session.add(plan)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise PlanCodeInUseError from exc
    _record(
        session,
        actor=actor,
        organisation_id=None,
        action=AuditAction.PLAN_CREATED,
        entity=plan,
        after=data.model_dump(),
    )
    await session.commit()
    return await _read_plan(session, plan.id)


async def update_plan(
    session: AsyncSession, actor: AppUser, plan_id: str, data: PlanUpdate
) -> AdminPlan:
    """Orders and packs hold a copy, so only new purchases change."""
    plan = await session.scalar(
        select(Plan)
        .where(Plan.id == plan_id, Plan.deleted_at.is_(None))
        .with_for_update(key_share=True)
    )
    if plan is None:
        raise NotFoundError
    changes = data.model_dump(exclude_unset=True)
    if plan.code == FREE_PLAN_CODE and (
        changes.get("price_minor", 0) != 0
        or not changes.get("is_public", True)
        or not changes.get("is_active", True)
    ):
        raise FreePlanFixedError
    if changes:
        before = {name: getattr(plan, name) for name in changes}
        for name, value in changes.items():
            setattr(plan, name, value)
        plan.mark_updated(actor.id)
        _record(
            session,
            actor=actor,
            organisation_id=None,
            action=AuditAction.PLAN_UPDATED,
            entity=plan,
            before=before,
            after=changes,
        )
        await session.commit()
    return await _read_plan(session, plan_id)


async def get_plan(session: AsyncSession, organisation_id: str) -> PlanRead | None:
    """The plan of the newest running pack."""
    plan = await session.scalar(
        select(Plan)
        .join(OrganisationPlan, OrganisationPlan.plan_id == Plan.id)
        .where(
            OrganisationPlan.organisation_id == organisation_id,
            *_is_running(datetime.now(UTC)),
        )
        .order_by(OrganisationPlan.starts_at.desc(), OrganisationPlan.id)
        .limit(1)
    )
    return PlanRead.model_validate(plan) if plan else None


# Credits


def _is_running(now: datetime) -> tuple[ColumnElement[bool], ...]:
    return (
        OrganisationPlan.status == PackStatus.ACTIVE,
        OrganisationPlan.deleted_at.is_(None),
        or_(OrganisationPlan.ends_at.is_(None), OrganisationPlan.ends_at > now),
    )


def _is_overdue(day: date) -> ColumnElement[bool]:
    return and_(
        BillingOrder.status == OrderStatus.AWAITING_PAYMENT,
        BillingOrder.terms == OrderTerms.PAY_LATER,
        BillingOrder.due_on < day,
    )


async def _list_usable_packs(
    session: AsyncSession, organisation_id: str
) -> list[OrganisationPlan]:
    """Running packs whose payment is not overdue. The one that ends first comes first."""
    packs = await session.scalars(
        select(OrganisationPlan)
        .outerjoin(BillingOrder, BillingOrder.id == OrganisationPlan.order_id)
        .where(
            OrganisationPlan.organisation_id == organisation_id,
            *_is_running(datetime.now(UTC)),
            or_(OrganisationPlan.order_id.is_(None), not_(_is_overdue_safe())),
        )
        .order_by(
            OrganisationPlan.ends_at.asc().nulls_last(),
            OrganisationPlan.starts_at,
            OrganisationPlan.id,
        )
        .execution_options(populate_existing=True)
    )
    return list(packs)


def _is_overdue_safe() -> ColumnElement[bool]:
    # An empty due date would make the comparison null, which is neither true nor false
    return func.coalesce(_is_overdue(today()), False)


async def count_credits(session: AsyncSession, organisation_id: str) -> int:
    """Credits that can be used now."""
    return sum(
        pack.credits_left for pack in await _list_usable_packs(session, organisation_id)
    )


def _add_transaction(
    session: AsyncSession,
    pack: OrganisationPlan,
    *,
    kind: CreditKind,
    amount: int,
    actor_id: str | None,
    application_id: str | None = None,
    reason: str = "",
) -> None:
    """Change a pack together with its history, so the two always match."""
    pack.credits_left += amount
    pack.mark_updated(actor_id)
    row = CreditTransaction(
        organisation_id=pack.organisation_id,
        organisation_plan_id=pack.id,
        kind=kind,
        amount=amount,
        application_id=application_id,
        reason=reason,
    )
    row.mark_created(actor_id)
    session.add(row)


async def _add_pack(
    session: AsyncSession,
    organisation_id: str,
    *,
    plan_id: str,
    order_id: str | None,
    credits: int,
    valid_days: int | None,
    actor_id: str | None,
) -> None:
    now = datetime.now(UTC)
    pack = OrganisationPlan(
        id=generate_id(),
        organisation_id=organisation_id,
        plan_id=plan_id,
        order_id=order_id,
        status=PackStatus.ACTIVE,
        credits_total=credits,
        credits_left=0,
        starts_at=now,
        ends_at=now + timedelta(days=valid_days) if valid_days else None,
    )
    pack.mark_created(actor_id)
    session.add(pack)
    # The pack must exist in the database before its history
    await session.flush()
    _add_transaction(
        session, pack, kind=CreditKind.ADDED, amount=credits, actor_id=actor_id
    )


async def _has_used_free_plan(session: AsyncSession, organisation_id: str) -> bool:
    row = await session.scalar(
        select(OrganisationPlan.id)
        .join(Plan, Plan.id == OrganisationPlan.plan_id)
        .where(
            OrganisationPlan.organisation_id == organisation_id,
            Plan.code == FREE_PLAN_CODE,
        )
        .limit(1)
    )
    return row is not None


async def _start_free_plan(
    session: AsyncSession, organisation_id: str, *, actor_id: str | None
) -> None:
    if await _has_used_free_plan(session, organisation_id):
        raise FreePlanUsedError
    plan = await _find_plan(session, FREE_PLAN_CODE, public_only=False)
    await _add_pack(
        session,
        organisation_id,
        plan_id=plan.id,
        order_id=None,
        credits=plan.included_credits,
        valid_days=plan.valid_days,
        actor_id=actor_id,
    )


async def _start_order(
    session: AsyncSession, order: BillingOrder, *, actor_id: str | None
) -> None:
    """Add the credits of an order once."""
    exists = await session.scalar(
        select(OrganisationPlan.id).where(OrganisationPlan.order_id == order.id)
    )
    if exists is None:
        await _add_pack(
            session,
            order.organisation_id,
            plan_id=order.plan_id,
            order_id=order.id,
            credits=order.credits,
            valid_days=order.valid_days,
            actor_id=actor_id,
        )


async def start_credits(
    session: AsyncSession, organisation_id: str, *, actor_id: str | None
) -> None:
    """Called when the owner sets a password, so no day is lost before that.

    Without any open or paid order the organisation starts on the free plan. An order
    that still waits for payment gives nothing yet. The caller commits.
    """
    orders = list(
        await session.scalars(
            select(BillingOrder).where(
                BillingOrder.organisation_id == organisation_id,
                BillingOrder.status.in_(
                    (OrderStatus.AWAITING_PAYMENT, OrderStatus.PAID)
                ),
                BillingOrder.deleted_at.is_(None),
            )
        )
    )
    for order in orders:
        if order.status == OrderStatus.PAID or order.terms == OrderTerms.PAY_LATER:
            await _start_order(session, order, actor_id=actor_id)
    # Organisations invited before plans could be chosen already have the free one
    if not orders and not await _has_used_free_plan(session, organisation_id):
        await _start_free_plan(session, organisation_id, actor_id=actor_id)


async def _has_paid_interview(session: AsyncSession, application_id: str) -> bool:
    row = await session.scalar(
        select(CreditTransaction.id).where(
            CreditTransaction.application_id == application_id
        )
    )
    return row is not None


async def can_start_interview(
    session: AsyncSession, organisation_id: str, application_id: str
) -> bool:
    """Whether a credit is left, or this candidate already used one.

    The credits stay locked until the caller commits, so two candidates who start at
    the same moment cannot both take the last one.
    """
    if await _has_paid_interview(session, application_id):
        return True
    await _lock_organisation(session, organisation_id)
    return await count_credits(session, organisation_id) > 0


async def use_credit(
    session: AsyncSession, organisation_id: str, application_id: str
) -> None:
    """Take one credit for a candidate's first interview. The caller commits."""
    if await _has_paid_interview(session, application_id):
        return
    await _lock_organisation(session, organisation_id)
    packs = await _list_usable_packs(session, organisation_id)
    pack = next((pack for pack in packs if pack.credits_left > 0), None)
    if pack is None:
        raise NotEnoughCreditsError
    _add_transaction(
        session,
        pack,
        kind=CreditKind.USED,
        amount=-1,
        actor_id=None,
        application_id=application_id,
    )


async def adjust_credits(
    session: AsyncSession,
    actor: AppUser,
    organisation_id: str,
    data: CreditAdjustment,
) -> CreditSummary:
    organisation = await _lock_organisation(session, organisation_id)
    packs = await _list_usable_packs(session, organisation_id)
    before = sum(pack.credits_left for pack in packs)
    if data.amount > 0:
        if not packs:
            raise NoPackError
        pack = packs[-1]
        pack.credits_total += data.amount
        # They get a new warning when these run low too
        pack.low_warned_at = pack.empty_warned_at = None
        _add_transaction(
            session,
            pack,
            kind=CreditKind.ADJUSTED,
            amount=data.amount,
            actor_id=actor.id,
            reason=data.reason,
        )
    else:
        to_take = -data.amount
        if to_take > before:
            raise NotEnoughCreditsError
        for pack in packs:
            taken = min(to_take, pack.credits_left)
            if taken:
                _add_transaction(
                    session,
                    pack,
                    kind=CreditKind.ADJUSTED,
                    amount=-taken,
                    actor_id=actor.id,
                    reason=data.reason,
                )
                to_take -= taken
    _record(
        session,
        actor=actor,
        organisation_id=organisation_id,
        action=AuditAction.CREDITS_ADJUSTED,
        entity=organisation,
        before={"credits": before},
        after={"credits": before + data.amount, "reason": data.reason},
    )
    await session.commit()
    return await read_credits(session, organisation_id)


async def _close_pack(
    session: AsyncSession,
    order: BillingOrder,
    *,
    kind: CreditKind,
    actor_id: str | None,
    reason: str,
) -> None:
    """Remove the unused credits of an order that was refunded or cancelled."""
    pack = await session.scalar(
        select(OrganisationPlan).where(OrganisationPlan.order_id == order.id)
    )
    if pack is None or pack.status != PackStatus.ACTIVE:
        return
    pack.status = PackStatus.CANCELLED
    if pack.credits_left:
        _add_transaction(
            session,
            pack,
            kind=kind,
            amount=-pack.credits_left,
            actor_id=actor_id,
            reason=reason,
        )


def close_expired_pack(session: AsyncSession, pack: OrganisationPlan) -> None:
    """For the worker, which locks the organisation and commits."""
    pack.status = PackStatus.EXPIRED
    if pack.credits_left:
        _add_transaction(
            session,
            pack,
            kind=CreditKind.EXPIRED,
            amount=-pack.credits_left,
            actor_id=None,
        )


async def lock_expired_packs(
    session: AsyncSession, organisation_id: str
) -> list[OrganisationPlan]:
    """For the worker. The organisation may be deleted by now."""
    await session.execute(
        select(Organisation.id)
        .where(Organisation.id == organisation_id)
        .with_for_update(key_share=True)
    )
    packs = await session.scalars(
        select(OrganisationPlan)
        .where(
            OrganisationPlan.organisation_id == organisation_id,
            OrganisationPlan.status == PackStatus.ACTIVE,
            OrganisationPlan.ends_at <= datetime.now(UTC),
            OrganisationPlan.deleted_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )
    return list(packs)


async def read_credits(session: AsyncSession, organisation_id: str) -> CreditSummary:
    rows = await session.execute(
        select(OrganisationPlan, Plan.name, BillingOrder.plan_name, _is_overdue_safe())
        .join(Plan, Plan.id == OrganisationPlan.plan_id)
        .outerjoin(BillingOrder, BillingOrder.id == OrganisationPlan.order_id)
        .where(
            OrganisationPlan.organisation_id == organisation_id,
            *_is_running(datetime.now(UTC)),
        )
        .order_by(
            OrganisationPlan.ends_at.asc().nulls_last(),
            OrganisationPlan.starts_at,
            OrganisationPlan.id,
        )
    )
    packs = [
        CreditPack(
            id=pack.id,
            plan_name=ordered_name or plan_name,
            credits_total=pack.credits_total,
            credits_left=pack.credits_left,
            status=PackStatus(pack.status),
            is_blocked=is_overdue,
            starts_at=pack.starts_at,
            ends_at=pack.ends_at,
        )
        for pack, plan_name, ordered_name, is_overdue in rows
    ]
    return CreditSummary(
        credits_left=sum(pack.credits_left for pack in packs if not pack.is_blocked),
        packs=packs,
    )


async def list_transactions(
    session: AsyncSession, organisation_id: str, page: PaginationParams
) -> tuple[list[CreditTransactionRead], int]:
    query = (
        select(
            CreditTransaction,
            Plan.name.label("current_plan_name"),
            BillingOrder.plan_name.label("ordered_plan_name"),
            Application.name.label("candidate_name"),
        )
        .join(
            OrganisationPlan,
            OrganisationPlan.id == CreditTransaction.organisation_plan_id,
        )
        .join(Plan, Plan.id == OrganisationPlan.plan_id)
        .outerjoin(BillingOrder, BillingOrder.id == OrganisationPlan.order_id)
        .outerjoin(
            Application,
            and_(
                Application.id == CreditTransaction.application_id,
                Application.deleted_at.is_(None),
            ),
        )
        .where(
            CreditTransaction.organisation_id == organisation_id,
            CreditTransaction.deleted_at.is_(None),
        )
        .order_by(CreditTransaction.created_at.desc(), CreditTransaction.id)
    )
    rows, total = await fetch_page(session, query, page)
    items = [
        CreditTransactionRead(
            id=row.id,
            kind=CreditKind(row.kind),
            amount=row.amount,
            plan_name=ordered_name or plan_name,
            candidate_name=candidate_name,
            reason=row.reason,
            created_at=row.created_at,
        )
        for row, plan_name, ordered_name, candidate_name in rows
    ]
    return items, total


# Orders


def _create_order(
    session: AsyncSession,
    organisation_id: str,
    plan: Plan,
    *,
    terms: OrderTerms,
    actor: AppUser | None,
    due_on: date | None = None,
    reason: str = "",
) -> BillingOrder:
    """Add an order with today's price. The caller flushes and commits."""
    is_free = terms == OrderTerms.COMPLIMENTARY
    price = 0 if is_free else plan.price_minor
    percent = 0 if is_free else billing_settings.gst_percent
    tax = calculate_tax(price, percent)
    order = BillingOrder(
        id=generate_id(),
        organisation_id=organisation_id,
        plan_id=plan.id,
        reference=create_reference(),
        plan_name=plan.name,
        credits=plan.included_credits,
        valid_days=plan.valid_days,
        price_minor=price,
        tax_percent=percent,
        tax_minor=tax,
        total_minor=price + tax,
        currency=plan.currency,
        terms=terms,
        status=OrderStatus.AWAITING_PAYMENT,
        due_on=due_on,
        reason=reason,
        created_at=datetime.now(UTC),
    )
    if order.total_minor == 0:
        # Nothing to pay, so nobody has to confirm a payment
        order.status = OrderStatus.PAID
        order.paid_at = datetime.now(UTC)
    order.mark_created(actor.id if actor else None)
    session.add(order)
    _record(
        session,
        actor=actor,
        organisation_id=organisation_id,
        action=AuditAction.ORDER_CREATED,
        entity=order,
        after={
            "reference": order.reference,
            "plan": plan.code,
            "terms": terms,
            "total_minor": order.total_minor,
            "reason": reason,
        },
    )
    return order


async def add_registration_order(
    session: AsyncSession, organisation_id: str, plan_code: str
) -> tuple[OrderRead, str] | None:
    """The order of a company that registers, and its payment link. None for free.

    The caller commits.
    """
    plan = await _find_plan(session, plan_code, public_only=True)
    if plan.price_minor == 0:
        if plan.code == FREE_PLAN_CODE:
            return None
        raise PlanNotAvailableError
    order = _create_order(
        session, organisation_id, plan, terms=OrderTerms.CUSTOMER_PAYS, actor=None
    )
    token = create_link_token()
    order.link_token_hash = hash_token(token)
    await session.flush()
    return read_order(order), build_link(CHECKOUT_LINK_PATH, token)


async def give_plan(
    session: AsyncSession, actor: AppUser, organisation_id: str, grant: PlanGrant
) -> BillingOrder | None:
    """Give an organisation a plan. Returns no order for the free plan. The caller
    commits.

    While the owner has no password yet, the credits wait for `start_credits`.
    """
    organisation = await _lock_organisation(session, organisation_id)
    is_active = organisation.status != OrganisationStatus.INVITED
    if grant.plan_code == FREE_PLAN_CODE:
        await _find_plan(session, FREE_PLAN_CODE, public_only=False)
        if is_active:
            await _start_free_plan(session, organisation_id, actor_id=actor.id)
        return None

    plan = await _find_plan(session, grant.plan_code, public_only=False)
    await _replace_open_order(session, organisation_id, actor=actor)
    order = _create_order(
        session,
        organisation_id,
        plan,
        terms=grant.terms,
        actor=actor,
        due_on=grant.due_on if grant.terms == OrderTerms.PAY_LATER else None,
        reason=grant.reason,
    )
    await session.flush()
    if (
        grant.terms == OrderTerms.ALREADY_PAID
        and grant.payment is not None
        and order.status == OrderStatus.AWAITING_PAYMENT
    ):
        await _save_payment(session, organisation, order, grant.payment, actor=actor)
    elif is_active and (
        order.status == OrderStatus.PAID or order.terms == OrderTerms.PAY_LATER
    ):
        await _start_order(session, order, actor_id=actor.id)
    return order


async def _replace_open_order(
    session: AsyncSession, organisation_id: str, *, actor: AppUser
) -> None:
    """An order the customer never paid makes room for a new one."""
    order = await _get_open_order(session, organisation_id)
    if order is None:
        return
    if order.payment_reported_at is not None:
        raise OrderBeingCheckedError
    await _cancel(session, order, actor=actor, reason="Replaced by a new order")
    # Saved first, because the database allows only one open order
    await session.flush()


async def _get_open_order(
    session: AsyncSession, organisation_id: str
) -> BillingOrder | None:
    return await session.scalar(
        select(BillingOrder)
        .where(
            BillingOrder.organisation_id == organisation_id,
            BillingOrder.status == OrderStatus.AWAITING_PAYMENT,
            BillingOrder.terms == OrderTerms.CUSTOMER_PAYS,
            BillingOrder.deleted_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )


async def create_order(
    session: AsyncSession, actor: AppUser, organisation_id: str, plan_code: str
) -> OrderRead:
    """The owner buys a plan."""
    await _lock_organisation(session, organisation_id)
    plan = await _find_plan(session, plan_code, public_only=True)
    if plan.price_minor == 0:
        raise PlanNotAvailableError
    await _replace_open_order(session, organisation_id, actor=actor)
    order = _create_order(
        session, organisation_id, plan, terms=OrderTerms.CUSTOMER_PAYS, actor=actor
    )
    await session.commit()
    return read_order(order)


async def _lock_order(
    session: AsyncSession, order_id: str, *, organisation_id: str | None = None
) -> tuple[Organisation, BillingOrder]:
    """Lock the organisation and then its order, in the same order everywhere.

    Give `organisation_id` when the request comes from an organisation.
    """
    query = select(BillingOrder).where(
        BillingOrder.id == order_id, BillingOrder.deleted_at.is_(None)
    )
    if organisation_id is not None:
        query = query.where(BillingOrder.organisation_id == organisation_id)
    order = await session.scalar(query)
    if order is None:
        raise NotFoundError
    organisation = await _lock_organisation(session, order.organisation_id)
    await session.refresh(order)
    return organisation, order


def _check_open(order: BillingOrder) -> None:
    if order.status != OrderStatus.AWAITING_PAYMENT:
        raise OrderNotOpenError


def _report_payment(
    session: AsyncSession, order: BillingOrder, reference: str, *, actor: AppUser | None
) -> None:
    _check_open(order)
    order.customer_reference = reference
    order.payment_reported_at = datetime.now(UTC)
    order.mark_updated(actor.id if actor else None)
    _record(
        session,
        actor=actor,
        organisation_id=order.organisation_id,
        action=AuditAction.PAYMENT_REPORTED,
        entity=order,
        after={"reference": reference},
    )


async def report_payment(
    session: AsyncSession,
    actor: AppUser,
    organisation_id: str,
    order_id: str,
    reference: str,
) -> OrderRead:
    """The owner says that the money is on its way. Only an admin confirms it."""
    _, order = await _lock_order(session, order_id, organisation_id=organisation_id)
    _report_payment(session, order, reference, actor=actor)
    await session.commit()
    return read_order(order)


async def _cancel(
    session: AsyncSession, order: BillingOrder, *, actor: AppUser | None, reason: str
) -> None:
    _check_open(order)
    order.status = OrderStatus.CANCELLED
    order.reason = reason or order.reason
    order.mark_updated(actor.id if actor else None)
    await _close_pack(
        session,
        order,
        kind=CreditKind.CANCELLED,
        actor_id=actor.id if actor else None,
        reason=reason,
    )
    _record(
        session,
        actor=actor,
        organisation_id=order.organisation_id,
        action=AuditAction.ORDER_CANCELLED,
        entity=order,
        after={"reference": order.reference, "reason": reason},
    )


async def cancel_own_order(
    session: AsyncSession, actor: AppUser, organisation_id: str, order_id: str
) -> OrderRead:
    _, order = await _lock_order(session, order_id, organisation_id=organisation_id)
    if order.terms != OrderTerms.CUSTOMER_PAYS:
        raise OrderNotOpenError
    if order.payment_reported_at is not None:
        raise OrderBeingCheckedError
    await _cancel(session, order, actor=actor, reason="")
    await session.commit()
    return read_order(order)


async def cancel_order(
    session: AsyncSession, actor: AppUser, order_id: str, reason: str
) -> AdminOrder:
    """The platform admin cancels an unpaid order. Its unused credits go too."""
    organisation, order = await _lock_order(session, order_id)
    await _cancel(session, order, actor=actor, reason=reason)
    await session.commit()
    return _read_admin_order(order, organisation.name)


async def switch_to_free(
    session: AsyncSession, actor: AppUser, organisation_id: str
) -> BillingOverview:
    """Drop the unpaid order and use the free plan, once for each organisation."""
    await _lock_organisation(session, organisation_id)
    order = await _get_open_order(session, organisation_id)
    if order is not None:
        if order.payment_reported_at is not None:
            raise OrderBeingCheckedError
        await _cancel(session, order, actor=actor, reason="Switched to the Free plan")
    await _start_free_plan(session, organisation_id, actor_id=actor.id)
    await session.commit()
    return await read_overview(session, organisation_id)


async def cancel_open_orders(
    session: AsyncSession, organisation_id: str, *, actor: AppUser | None
) -> None:
    """When an organisation is deleted. The caller locks it and commits."""
    orders = await session.scalars(
        select(BillingOrder).where(
            BillingOrder.organisation_id == organisation_id,
            BillingOrder.status == OrderStatus.AWAITING_PAYMENT,
            BillingOrder.deleted_at.is_(None),
        )
    )
    for order in orders.all():
        await _cancel(session, order, actor=actor, reason="Organisation deleted")


async def has_payment(session: AsyncSession, organisation_id: str) -> bool:
    """Whether money was received or reported, so the organisation must not vanish."""
    row = await session.scalar(
        select(BillingOrder.id)
        .where(
            BillingOrder.organisation_id == organisation_id,
            BillingOrder.deleted_at.is_(None),
            or_(
                BillingOrder.status == OrderStatus.PAID,
                and_(
                    BillingOrder.status == OrderStatus.AWAITING_PAYMENT,
                    BillingOrder.payment_reported_at.is_not(None),
                ),
            ),
        )
        .limit(1)
    )
    return row is not None


def read_order(order: BillingOrder) -> OrderRead:
    return OrderRead(
        id=order.id,
        reference=order.reference,
        plan_name=order.plan_name,
        credits=order.credits,
        valid_days=order.valid_days,
        price_minor=order.price_minor,
        tax_percent=order.tax_percent,
        tax_minor=order.tax_minor,
        total_minor=order.total_minor,
        currency=order.currency,
        terms=OrderTerms(order.terms),
        status=(
            OrderStatus.OVERDUE
            if order.status == OrderStatus.AWAITING_PAYMENT
            and order.due_on is not None
            and order.due_on < today()
            else OrderStatus(order.status)
        ),
        due_on=order.due_on,
        customer_reference=order.customer_reference,
        payment_reported_at=order.payment_reported_at,
        paid_at=order.paid_at,
        created_at=order.created_at,
    )


def _read_admin_order(order: BillingOrder, organisation_name: str) -> AdminOrder:
    return AdminOrder(
        **read_order(order).model_dump(),
        organisation_id=order.organisation_id,
        organisation_name=organisation_name,
        reason=order.reason,
    )


async def list_own_orders(
    session: AsyncSession, organisation_id: str, page: PaginationParams
) -> tuple[list[OrderRead], int]:
    query = (
        select(BillingOrder)
        .where(
            BillingOrder.organisation_id == organisation_id,
            BillingOrder.deleted_at.is_(None),
        )
        .order_by(BillingOrder.created_at.desc(), BillingOrder.id)
    )
    rows, total = await fetch_page(session, query, page)
    return [read_order(order) for (order,) in rows], total


async def list_orders(
    session: AsyncSession,
    *,
    organisation_id: str | None,
    status: OrderStatus | None,
    payment_reported: bool | None,
    search: str | None,
    page: PaginationParams,
) -> tuple[list[AdminOrder], int]:
    query = (
        select(BillingOrder, Organisation.name.label("organisation_name"))
        .join(Organisation, Organisation.id == BillingOrder.organisation_id)
        .where(BillingOrder.deleted_at.is_(None))
        .order_by(BillingOrder.created_at.desc(), BillingOrder.id)
    )
    if organisation_id is not None:
        query = query.where(BillingOrder.organisation_id == organisation_id)
    if status == OrderStatus.OVERDUE:
        query = query.where(_is_overdue(today()))
    elif status == OrderStatus.AWAITING_PAYMENT:
        query = query.where(
            BillingOrder.status == OrderStatus.AWAITING_PAYMENT,
            not_(_is_overdue_safe()),
        )
    elif status is not None:
        query = query.where(BillingOrder.status == status)
    if payment_reported is not None:
        query = query.where(
            BillingOrder.status == OrderStatus.AWAITING_PAYMENT,
            BillingOrder.payment_reported_at.is_not(None)
            if payment_reported
            else BillingOrder.payment_reported_at.is_(None),
        )
    if search:
        query = query.where(
            or_(
                BillingOrder.reference.icontains(search, autoescape=True),
                BillingOrder.customer_reference.icontains(search, autoescape=True),
                Organisation.name.icontains(search, autoescape=True),
            )
        )
    rows, total = await fetch_page(session, query, page)
    return [_read_admin_order(order, name) for order, name in rows], total


async def get_order(session: AsyncSession, order_id: str) -> AdminOrder:
    row = (
        await session.execute(
            select(BillingOrder, Organisation.name)
            .join(Organisation, Organisation.id == BillingOrder.organisation_id)
            .where(BillingOrder.id == order_id, BillingOrder.deleted_at.is_(None))
        )
    ).first()
    if row is None:
        raise NotFoundError
    order, organisation_name = row
    return _read_admin_order(order, organisation_name)


# The payment page before anyone has a login


async def _open_checkout(
    session: AsyncSession, token: str, *, lock: bool
) -> tuple[Organisation, BillingOrder]:
    """The link works until the owner has a login; then billing needs that login."""
    row = (
        await session.execute(
            select(BillingOrder.id, Organisation.id)
            .join(Organisation, Organisation.id == BillingOrder.organisation_id)
            .where(
                BillingOrder.link_token_hash == hash_token(token),
                BillingOrder.created_at > datetime.now(UTC) - CHECKOUT_LIFETIME,
                BillingOrder.deleted_at.is_(None),
                Organisation.status == OrganisationStatus.INVITED,
                Organisation.deleted_at.is_(None),
            )
        )
    ).first()
    if row is None:
        raise CheckoutNotValidError
    if lock:
        return await _lock_order(session, row[0])
    order = await session.get_one(BillingOrder, row[0])
    organisation = await session.get_one(Organisation, row[1])
    return organisation, order


async def read_checkout(session: AsyncSession, token: str) -> CheckoutRead:
    organisation, order = await _open_checkout(session, token, lock=False)
    return CheckoutRead(
        organisation_name=organisation.name,
        order=read_order(order),
        pay_to=_payment_account(),
        can_pay_online=razorpay_settings.is_configured,
        billing_details=await read_billing_details(session, organisation.id),
        states=_list_states(),
    )


async def save_checkout_details(
    session: AsyncSession, token: str, data: BillingDetails
) -> CheckoutRead:
    organisation, order = await _open_checkout(session, token, lock=True)
    _check_open(order)
    await _save_billing_details(session, organisation.id, data, actor=None)
    await session.commit()
    return await read_checkout(session, token)


async def report_checkout_payment(
    session: AsyncSession, token: str, reference: str
) -> CheckoutRead:
    _, order = await _open_checkout(session, token, lock=True)
    _report_payment(session, order, reference, actor=None)
    await session.commit()
    return await read_checkout(session, token)


async def cancel_checkout(session: AsyncSession, token: str) -> str:
    """The person chose the free plan. Returns the organisation ID. The caller commits."""
    organisation, order = await _open_checkout(session, token, lock=True)
    if order.payment_reported_at is not None:
        raise OrderBeingCheckedError
    await _cancel(session, order, actor=None, reason="Switched to the Free plan")
    return organisation.id


# Payments


async def _save_payment(
    session: AsyncSession,
    organisation: Organisation,
    order: BillingOrder,
    data: PaymentDetails,
    *,
    actor: AppUser | None,
) -> Payment:
    """The caller checks that the order can be paid."""
    actor_id = actor.id if actor else None
    amount = data.amount_minor or order.total_minor
    # For example, some companies keep back income tax (TDS)
    if amount != order.total_minor and not data.note:
        raise AmountNoteNeededError
    payment = Payment(
        id=generate_id(),
        organisation_id=organisation.id,
        order_id=order.id,
        amount_minor=amount,
        currency=order.currency,
        method=data.method,
        reference=data.reference,
        paid_on=data.paid_on,
        note=data.note,
        status=PaymentStatus.RECEIVED,
        refund_minor=0,
    )
    payment.mark_created(actor_id)
    session.add(payment)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ReferenceUsedError from exc
    order.status = OrderStatus.PAID
    order.paid_at = datetime.now(UTC)
    order.mark_updated(actor_id)
    await _add_invoice(
        session,
        organisation,
        order,
        payment,
        kind=InvoiceKind.INVOICE,
        price=order.price_minor,
        tax=order.tax_minor,
        actor=actor,
    )
    _record(
        session,
        actor=actor,
        organisation_id=organisation.id,
        action=AuditAction.PAYMENT_RECORDED,
        entity=payment,
        after={
            "order": order.reference,
            "amount_minor": amount,
            "method": data.method,
            "reference": data.reference,
            "note": data.note,
        },
        actor_label=RAZORPAY_ACTOR,
    )
    if organisation.status != OrganisationStatus.INVITED:
        await _start_order(session, order, actor_id=actor_id)
    return payment


async def record_payment(
    session: AsyncSession, actor: AppUser, order_id: str, data: PaymentCreate
) -> tuple[Organisation, AdminOrder]:
    """Confirm that the money arrived, and add the credits. The caller commits."""
    organisation, order = await _lock_order(session, order_id)
    _check_open(order)
    await _save_payment(session, organisation, order, data, actor=actor)
    return organisation, _read_admin_order(order, organisation.name)


# Online payments. The steps around them are in src/payments


async def find_checkout_order(session: AsyncSession, token: str) -> BillingOrder:
    _, order = await _open_checkout(session, token, lock=False)
    return order


async def find_own_order(
    session: AsyncSession, organisation_id: str, order_id: str
) -> BillingOrder:
    order = await session.scalar(
        select(BillingOrder).where(
            BillingOrder.id == order_id,
            BillingOrder.organisation_id == organisation_id,
            BillingOrder.deleted_at.is_(None),
        )
    )
    if order is None:
        raise NotFoundError
    return order


def check_can_pay_online(order: BillingOrder) -> None:
    """Not after a transfer was reported, so nobody pays twice."""
    _check_open(order)
    if order.payment_reported_at is not None:
        raise OrderBeingCheckedError


async def save_razorpay_order(
    session: AsyncSession, order_id: str, razorpay_order_id: str
) -> str:
    """Returns the ID to use: after a double click, the first one saved."""
    _, order = await _lock_order(session, order_id)
    check_can_pay_online(order)
    if order.razorpay_order_id is None:
        order.razorpay_order_id = razorpay_order_id
        order.mark_updated(None)
    saved = order.razorpay_order_id
    await session.commit()
    return saved


async def record_online_payment(
    session: AsyncSession, paid: RazorpayPayment
) -> tuple[Organisation, AdminOrder] | None:
    """Save a captured payment once. None when there is nothing new to tell the
    customer. The caller commits.

    The page and the webhook report the same payment, in any order and more than once.
    """
    if paid.order_id is None:
        return None
    order = await session.scalar(
        select(BillingOrder).where(
            BillingOrder.razorpay_order_id == paid.order_id,
            BillingOrder.deleted_at.is_(None),
        )
    )
    if order is None:
        # The Razorpay account can also be used by other apps
        return None
    try:
        organisation, order = await _lock_order(session, order.id)
    except NotFoundError:
        # The organisation was deleted while the customer paid
        _record_unmatched(session, order, paid)
        return None
    saved = await session.scalar(select(Payment).where(Payment.order_id == order.id))
    if (
        saved is not None
        and saved.method == PaymentMethod.RAZORPAY
        and saved.reference == paid.id
    ):
        return None
    # Someone who paid for an order they had just cancelled or replaced gets the plan
    can_take = order.status == OrderStatus.AWAITING_PAYMENT or (
        order.status == OrderStatus.CANCELLED
        and order.terms == OrderTerms.CUSTOMER_PAYS
    )
    if (
        not can_take
        or paid.amount != order.total_minor
        or paid.currency != order.currency
    ):
        _record_unmatched(session, order, paid)
        return None
    await _save_payment(
        session,
        organisation,
        order,
        PaymentDetails(
            method=PaymentMethod.RAZORPAY,
            reference=paid.id,
            paid_on=datetime.fromtimestamp(
                paid.created_at, ZoneInfo(BUSINESS_TIMEZONE)
            ).date(),
            note=f"Paid online ({paid.method})" if paid.method else "Paid online",
        ),
        actor=None,
    )
    return organisation, _read_admin_order(order, organisation.name)


async def record_failed_payment(session: AsyncSession, failed: RazorpayPayment) -> None:
    """Keep it for the payment list. The order stays open. The caller commits."""
    if failed.order_id is None:
        return
    order = await session.scalar(
        select(BillingOrder).where(
            BillingOrder.razorpay_order_id == failed.order_id,
            BillingOrder.deleted_at.is_(None),
        )
    )
    if order is None:
        # The Razorpay account can also be used by other apps
        return
    await session.execute(
        insert(FailedPayment)
        .values(
            id=generate_id(),
            organisation_id=order.organisation_id,
            order_id=order.id,
            amount_minor=failed.amount,
            currency=failed.currency,
            reference=failed.id,
            note=f"Tried online ({failed.method})" if failed.method else "Tried online",
            reason=failed.error_description or "",
            failed_at=datetime.fromtimestamp(failed.created_at, UTC),
        )
        # Razorpay can report the same payment again
        .on_conflict_do_nothing(index_elements=["reference"])
    )


def _record_unmatched(
    session: AsyncSession, order: BillingOrder, paid: RazorpayPayment
) -> None:
    """The platform admin finds it in the audit log and pays it back in Razorpay."""
    _record(
        session,
        actor=None,
        organisation_id=order.organisation_id,
        action=AuditAction.PAYMENT_NOT_MATCHED,
        entity=order,
        after={
            "order": order.reference,
            "amount_minor": paid.amount,
            "reference": paid.id,
        },
        actor_label=RAZORPAY_ACTOR,
    )


async def record_online_refund(session: AsyncSession, refund: RazorpayRefund) -> None:
    """A refund that Razorpay reports, also when it was made in its dashboard."""
    payment_id = await session.scalar(
        select(Payment.id).where(
            Payment.method == PaymentMethod.RAZORPAY,
            Payment.reference == refund.payment_id,
            Payment.status == PaymentStatus.RECEIVED,
            Payment.deleted_at.is_(None),
        )
    )
    if payment_id is None:
        return
    try:
        organisation, order, payment = await _lock_payment(session, payment_id)
    except NotFoundError:
        # The organisation was deleted, so there are no credits to remove
        return
    if payment.status == PaymentStatus.RECEIVED:
        await _save_refund(
            session,
            organisation,
            order,
            payment,
            amount=refund.amount,
            reference=refund.id,
            reason="Refunded in Razorpay",
            actor=None,
        )


async def _lock_payment(
    session: AsyncSession, payment_id: str
) -> tuple[Organisation, BillingOrder, Payment]:
    order_id = await session.scalar(
        select(Payment.order_id).where(
            Payment.id == payment_id, Payment.deleted_at.is_(None)
        )
    )
    if order_id is None:
        raise NotFoundError
    organisation, order = await _lock_order(session, order_id)
    payment = await session.get_one(Payment, payment_id, populate_existing=True)
    return organisation, order, payment


async def refund_payment(
    session: AsyncSession, actor: AppUser, payment_id: str, data: RefundCreate
) -> PaymentRead:
    """Pay back an online payment, or record money that was paid back by transfer."""
    organisation, order, payment = await _lock_payment(session, payment_id)
    if payment.status == PaymentStatus.REFUNDED:
        raise AlreadyRefundedError
    amount = data.amount_minor or payment.amount_minor
    if amount > payment.amount_minor:
        raise RefundTooHighError
    reference = data.reference
    if payment.method == PaymentMethod.RAZORPAY:
        # No lock may wait for Razorpay
        await session.commit()
        try:
            refund = await razorpay_client.refund(
                payment.reference, amount=amount, key=payment.id
            )
        except RazorpayRefusedError as exc:
            raise RefundRefusedError from exc
        reference = refund.id
        organisation, order, payment = await _lock_payment(session, payment_id)
    if reference is None:
        raise RefundReferenceNeededError
    # The webhook can be faster than the answer of Razorpay
    if payment.status == PaymentStatus.RECEIVED:
        await _save_refund(
            session,
            organisation,
            order,
            payment,
            amount=amount,
            reference=reference,
            reason=data.reason,
            actor=actor,
        )
        await session.commit()
    return _read_payment(payment, order, organisation.name)


async def _save_refund(
    session: AsyncSession,
    organisation: Organisation,
    order: BillingOrder,
    payment: Payment,
    *,
    amount: int,
    reference: str,
    reason: str,
    actor: AppUser | None,
) -> None:
    """Save it, remove the unused credits and add a credit note. The caller commits."""
    actor_id = actor.id if actor else None
    payment.status = PaymentStatus.REFUNDED
    payment.refund_minor = amount
    payment.refund_reference = reference
    payment.refund_reason = reason
    payment.refunded_at = datetime.now(UTC)
    payment.mark_updated(actor_id)
    order.status = OrderStatus.REFUNDED
    order.mark_updated(actor_id)
    await _close_pack(
        session,
        order,
        kind=CreditKind.REFUNDED,
        actor_id=actor_id,
        reason=reason,
    )
    # The credit note takes back the same share of price and GST
    total = min(amount, order.total_minor)
    tax = (total * order.tax_minor * 2 + order.total_minor) // (2 * order.total_minor)
    await _add_invoice(
        session,
        organisation,
        order,
        payment,
        kind=InvoiceKind.CREDIT_NOTE,
        price=total - tax,
        tax=tax,
        actor=actor,
    )
    _record(
        session,
        actor=actor,
        organisation_id=organisation.id,
        action=AuditAction.PAYMENT_REFUNDED,
        entity=payment,
        after={
            "order": order.reference,
            "refund_minor": amount,
            "reference": reference,
            "reason": reason,
        },
        actor_label=RAZORPAY_ACTOR,
    )


def _read_payment(
    payment: Payment, order: BillingOrder, organisation_name: str
) -> PaymentRead:
    return PaymentRead(
        id=payment.id,
        organisation_id=payment.organisation_id,
        organisation_name=organisation_name,
        order_id=order.id,
        order_reference=order.reference,
        plan_name=order.plan_name,
        amount_minor=payment.amount_minor,
        currency=payment.currency,
        method=PaymentMethod(payment.method),
        reference=payment.reference,
        paid_on=payment.paid_on,
        note=payment.note,
        # A refund does not change that the money arrived
        status=PaymentResult.RECEIVED,
        refund_minor=payment.refund_minor,
        refund_reference=payment.refund_reference,
        refund_reason=payment.refund_reason,
        refunded_at=payment.refunded_at,
        created_at=payment.created_at,
    )


async def list_payments(
    session: AsyncSession,
    *,
    organisation_id: str | None,
    status: PaymentResult | None,
    search: str | None,
    page: PaginationParams,
) -> tuple[list[PaymentRead], int]:
    """Money that arrived, and online payments that failed. Nothing else."""
    received = select(
        Payment.id,
        Payment.organisation_id,
        Payment.order_id,
        Payment.amount_minor,
        Payment.currency,
        Payment.method,
        Payment.reference,
        Payment.paid_on,
        Payment.note,
        literal(PaymentResult.RECEIVED.value).label("status"),
        null().label("failure_reason"),
        Payment.refund_minor,
        Payment.refund_reference,
        Payment.refund_reason,
        Payment.refunded_at,
        Payment.created_at,
    ).where(Payment.deleted_at.is_(None))
    failed = select(
        FailedPayment.id,
        FailedPayment.organisation_id,
        FailedPayment.order_id,
        FailedPayment.amount_minor,
        FailedPayment.currency,
        literal(PaymentMethod.RAZORPAY.value).label("method"),
        FailedPayment.reference,
        cast(func.timezone(BUSINESS_TIMEZONE, FailedPayment.failed_at), Date).label(
            "paid_on"
        ),
        FailedPayment.note,
        literal(PaymentResult.FAILED.value).label("status"),
        FailedPayment.reason.label("failure_reason"),
        literal(0).label("refund_minor"),
        null().label("refund_reference"),
        null().label("refund_reason"),
        null().label("refunded_at"),
        FailedPayment.failed_at.label("created_at"),
    ).where(
        FailedPayment.deleted_at.is_(None),
        # A bank can still confirm a payment that failed at first
        ~exists().where(
            Payment.method == PaymentMethod.RAZORPAY,
            Payment.reference == FailedPayment.reference,
            Payment.deleted_at.is_(None),
        ),
    )
    entry = union_all(received, failed).subquery("entry")
    query = (
        select(
            entry,
            BillingOrder.reference.label("order_reference"),
            BillingOrder.plan_name,
            Organisation.name.label("organisation_name"),
        )
        .join(BillingOrder, BillingOrder.id == entry.c.order_id)
        .join(Organisation, Organisation.id == entry.c.organisation_id)
        .order_by(entry.c.paid_on.desc(), entry.c.created_at.desc(), entry.c.id)
    )
    if organisation_id is not None:
        query = query.where(entry.c.organisation_id == organisation_id)
    if status is not None:
        query = query.where(entry.c.status == status)
    if search:
        query = query.where(
            or_(
                entry.c.reference.icontains(search, autoescape=True),
                BillingOrder.reference.icontains(search, autoescape=True),
                Organisation.name.icontains(search, autoescape=True),
            )
        )
    rows, total = await fetch_page(session, query, page)
    return [PaymentRead.model_validate(dict(row._mapping)) for row in rows], total


# Billing details and invoices


def _payment_account() -> PaymentAccount | None:
    account = PaymentAccount(
        account_name=billing_settings.BILLING_BANK_ACCOUNT_NAME,
        account_number=billing_settings.BILLING_BANK_ACCOUNT_NUMBER,
        ifsc=billing_settings.BILLING_BANK_IFSC,
        upi_id=billing_settings.BILLING_UPI_ID,
    )
    return account if account.account_number or account.upi_id else None


def _list_states() -> list[StateOption]:
    return [StateOption(code=code, name=name) for code, name in STATES.items()]


async def _get_profile(
    session: AsyncSession, organisation_id: str
) -> BillingProfile | None:
    return await session.scalar(
        select(BillingProfile).where(
            BillingProfile.organisation_id == organisation_id,
            BillingProfile.deleted_at.is_(None),
        )
    )


async def read_billing_details(
    session: AsyncSession, organisation_id: str
) -> BillingDetails | None:
    profile = await _get_profile(session, organisation_id)
    return BillingDetails.model_validate(profile) if profile else None


async def _save_billing_details(
    session: AsyncSession,
    organisation_id: str,
    data: BillingDetails,
    *,
    actor: AppUser | None,
) -> None:
    actor_id = actor.id if actor else None
    profile = await _get_profile(session, organisation_id)
    before = None
    if profile is None:
        profile = BillingProfile(
            id=generate_id(), organisation_id=organisation_id, **data.model_dump()
        )
        profile.mark_created(actor_id)
        session.add(profile)
    else:
        before = BillingDetails.model_validate(profile).model_dump()
        for name, value in data.model_dump().items():
            setattr(profile, name, value)
        profile.mark_updated(actor_id)
    _record(
        session,
        actor=actor,
        organisation_id=organisation_id,
        action=AuditAction.BILLING_DETAILS_UPDATED,
        entity=profile,
        before=before,
        after=data.model_dump(),
    )


async def save_billing_details(
    session: AsyncSession, actor: AppUser, organisation_id: str, data: BillingDetails
) -> BillingDetails:
    """Used for new invoices. Invoices that exist keep their details."""
    await _lock_organisation(session, organisation_id)
    await _save_billing_details(session, organisation_id, data, actor=actor)
    await session.commit()
    return data


async def _add_invoice(
    session: AsyncSession,
    organisation: Organisation,
    order: BillingOrder,
    payment: Payment,
    *,
    kind: InvoiceKind,
    price: int,
    tax: int,
    actor: AppUser | None,
) -> None:
    day = today()
    prefix = INVOICE_PREFIX if kind == InvoiceKind.INVOICE else CREDIT_NOTE_PREFIX
    series = invoice_series(prefix, day)
    # One at a time for each series, so the numbers have no gaps and no repeats
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(series))))
    last = await session.scalar(
        select(func.max(Invoice.sequence)).where(Invoice.series == series)
    )
    profile = await _get_profile(session, organisation.id)
    central, state, interstate = split_tax(tax, profile.state_code if profile else None)
    invoice = Invoice(
        id=generate_id(),
        organisation_id=organisation.id,
        payment_id=payment.id,
        kind=kind,
        series=series,
        sequence=(last or 0) + 1,
        issued_on=day,
        price_minor=price,
        cgst_minor=central,
        sgst_minor=state,
        igst_minor=interstate,
        total_minor=price + tax,
        details={
            "seller": _party(
                billing_settings.BILLING_SELLER_NAME,
                billing_settings.BILLING_SELLER_ADDRESS,
                billing_settings.seller_state,
                billing_settings.BILLING_GST_NUMBER,
            ),
            "buyer": (
                _party(
                    profile.name,
                    profile.address,
                    profile.state_code,
                    profile.gst_number or "",
                )
                if profile
                else _party(organisation.name, "", "", "")
            ),
            "service_code": billing_settings.BILLING_SERVICE_CODE,
            "plan_name": order.plan_name,
            "credits": order.credits,
            "tax_percent": order.tax_percent,
            "currency": order.currency,
            "order_reference": order.reference,
            "payment_reference": (
                payment.reference
                if kind == InvoiceKind.INVOICE
                else payment.refund_reference
            ),
        },
    )
    invoice.mark_created(actor.id if actor else None)
    session.add(invoice)


def _party(name: str, address: str, state_code: str, gst_number: str) -> dict[str, str]:
    return InvoiceParty(
        name=name,
        address=address,
        state_code=state_code,
        state_name=STATES.get(state_code, ""),
        gst_number=gst_number,
    ).model_dump()


def _invoice_item(invoice: Invoice) -> InvoiceItem:
    return InvoiceItem(
        id=invoice.id,
        number=format_invoice_number(invoice.series, invoice.sequence),
        kind=InvoiceKind(invoice.kind),
        issued_on=invoice.issued_on,
        plan_name=invoice.details["plan_name"],
        total_minor=invoice.total_minor,
        currency=invoice.details["currency"],
    )


async def list_invoices(
    session: AsyncSession, organisation_id: str | None, page: PaginationParams
) -> tuple[list[InvoiceItem], int]:
    """Without an organisation, the invoices of all of them, for the platform admin."""
    query = (
        select(Invoice)
        .where(
            Invoice.organisation_id == organisation_id if organisation_id else true(),
            Invoice.deleted_at.is_(None),
        )
        .order_by(Invoice.created_at.desc(), Invoice.id)
    )
    rows, total = await fetch_page(session, query, page)
    return [_invoice_item(invoice) for (invoice,) in rows], total


async def get_invoice(
    session: AsyncSession, invoice_id: str, *, organisation_id: str | None
) -> InvoiceRead:
    invoice = await session.scalar(
        select(Invoice).where(
            Invoice.id == invoice_id,
            Invoice.organisation_id == organisation_id if organisation_id else true(),
            Invoice.deleted_at.is_(None),
        )
    )
    if invoice is None:
        raise NotFoundError
    details = invoice.details
    if invoice.kind == InvoiceKind.CREDIT_NOTE:
        title = "Credit note"
    else:
        title = "Tax invoice" if details["tax_percent"] else "Invoice"
    return InvoiceRead(
        **_invoice_item(invoice).model_dump(),
        title=title,
        order_reference=details["order_reference"],
        payment_reference=details["payment_reference"],
        seller=InvoiceParty(**details["seller"]),
        buyer=InvoiceParty(**details["buyer"]),
        service_code=details["service_code"],
        credits=details["credits"],
        tax_percent=details["tax_percent"],
        price_minor=invoice.price_minor,
        cgst_minor=invoice.cgst_minor,
        sgst_minor=invoice.sgst_minor,
        igst_minor=invoice.igst_minor,
    )


async def read_overview(session: AsyncSession, organisation_id: str) -> BillingOverview:
    """The Billing page of the owner."""
    credits = await read_credits(session, organisation_id)
    order = await _get_open_order(session, organisation_id)
    return BillingOverview(
        **credits.model_dump(),
        plan=await get_plan(session, organisation_id),
        open_order=read_order(order) if order else None,
        can_use_free_plan=not await _has_used_free_plan(session, organisation_id),
        pay_to=_payment_account(),
        can_pay_online=razorpay_settings.is_configured,
        billing_details=await read_billing_details(session, organisation_id),
        states=_list_states(),
    )
