from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, and_, case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from src.audit import service as audit_service
from src.audit.models import AuditEvent
from src.auth import service as auth_service
from src.auth.exceptions import EmailInUseError
from src.auth.models import AppUser, UserSession
from src.billing import service as billing_service
from src.billing.constants import (
    BUSINESS_TIMEZONE,
    CURRENCY,
    CreditKind,
    OrderStatus,
    OrderTerms,
    PackStatus,
    PaymentStatus,
)
from src.billing.models import (
    BillingOrder,
    CreditTransaction,
    OrganisationPlan,
    Payment,
)
from src.billing.schemas import PaymentCreate, PlanGrant
from src.billing.utils import today
from src.exceptions import NotFoundError
from src.organisations import service as organisation_service
from src.organisations.constants import (
    AuditAction,
    InviteStatus,
    JoinMethod,
    OrganisationStatus,
)
from src.organisations.exceptions import StatusChangeError
from src.organisations.models import (
    Membership,
    MembershipRole,
    Organisation,
    OrganisationRole,
    OrganisationStatusEvent,
    TeamInvite,
)
from src.organisations.schemas import InviteLink, OrganisationDetailsUpdate
from src.pagination import MAX_PAGE_SIZE, PaginationParams, fetch_page
from src.payments import service as payment_service
from src.platform_admin.constants import (
    ENDING_SOON,
    UserStatus,
)
from src.platform_admin.constants import AuditAction as UserAction
from src.platform_admin.exceptions import (
    AlreadyActiveError,
    AlreadyInactiveError,
    OwnAccountError,
    ResetNotSentError,
)
from src.platform_admin.schemas import (
    AuditEventRead,
    OrganisationCounts,
    OrganisationDetail,
    OrganisationInvite,
    OrganisationListItem,
    OrganisationModuleRead,
    OwnerRead,
    OwnerUpdate,
    PaymentRecorded,
    PlanGiven,
    PlatformOverview,
    StatusEventRead,
    UserDetail,
    UserItem,
    UserOrganisation,
)


def _with_owner() -> Select[tuple[Organisation, AppUser]]:
    return (
        select(Organisation, AppUser)
        .outerjoin(
            Membership,
            and_(
                Membership.organisation_id == Organisation.id,
                Membership.is_owner,
                Membership.deleted_at.is_(None),
            ),
        )
        .outerjoin(
            AppUser,
            and_(AppUser.id == Membership.user_id, AppUser.deleted_at.is_(None)),
        )
        .where(Organisation.deleted_at.is_(None))
    )


def _list_item(
    organisation: Organisation, owner: AppUser | None
) -> OrganisationListItem:
    return OrganisationListItem(
        id=organisation.id,
        name=organisation.name,
        industry=organisation.industry,
        status=OrganisationStatus(organisation.status),
        join_method=JoinMethod(organisation.join_method),
        owner=(
            OwnerRead(name=owner.name, email=owner.email, phone=owner.phone)
            if owner
            else None
        ),
        created_at=organisation.created_at,
    )


async def list_organisations(
    session: AsyncSession,
    *,
    status: OrganisationStatus | None,
    search: str | None,
    page: PaginationParams,
) -> tuple[list[OrganisationListItem], int]:
    query = _with_owner().order_by(Organisation.created_at.desc(), Organisation.id)
    if status is not None:
        query = query.where(Organisation.status == status)
    if search:
        query = query.where(
            or_(
                Organisation.name.icontains(search, autoescape=True),
                AppUser.email.icontains(search, autoescape=True),
            )
        )
    rows, total = await fetch_page(session, query, page)
    return [_list_item(organisation, owner) for organisation, owner in rows], total


async def get_organisation(
    session: AsyncSession, organisation_id: str
) -> OrganisationDetail:
    row = (
        await session.execute(_with_owner().where(Organisation.id == organisation_id))
    ).first()
    if row is None:
        raise NotFoundError
    organisation, owner = row
    invite = None
    if organisation.status == OrganisationStatus.INVITED:
        invite = await session.scalar(
            select(TeamInvite).where(
                TeamInvite.organisation_id == organisation_id,
                TeamInvite.status == InviteStatus.PENDING,
                TeamInvite.deleted_at.is_(None),
            )
        )
    actor = aliased(AppUser)
    events = await session.execute(
        select(OrganisationStatusEvent, actor.name)
        .outerjoin(actor, actor.id == OrganisationStatusEvent.actor_id)
        .where(
            OrganisationStatusEvent.organisation_id == organisation_id,
            OrganisationStatusEvent.deleted_at.is_(None),
        )
        .order_by(OrganisationStatusEvent.created_at.desc())
    )
    members, _ = await organisation_service.list_members(
        session, organisation_id, page=PaginationParams(page_size=MAX_PAGE_SIZE)
    )
    modules = await organisation_service.list_modules(session, organisation_id)
    return OrganisationDetail(
        **_list_item(organisation, owner).model_dump(),
        website=organisation.website,
        phone=organisation.phone,
        email=organisation.email,
        credits_left=await billing_service.count_credits(session, organisation_id),
        plan=await billing_service.get_plan(session, organisation_id),
        invited_email=invite.email if invite else None,
        invited_name=invite.name if invite else None,
        invited_phone=invite.phone if invite else None,
        members=members,
        modules=[
            OrganisationModuleRead(
                code=module.code,
                name=module.name,
                is_core=module.is_core,
                is_enabled=enabled,
            )
            for module, enabled in modules
        ],
        status_history=[
            StatusEventRead(
                from_status=event.from_status,
                to_status=event.to_status,
                reason=event.reason,
                actor_name=actor_name,
                created_at=event.created_at,
            )
            for event, actor_name in events
        ],
    )


async def _lock_organisation(
    session: AsyncSession, organisation_id: str, *allowed: OrganisationStatus
) -> Organisation:
    """Lock an organisation for a change that is possible only in some statuses.

    key_share lets others still add rows that point to the organisation, such as audit
    events. Without it, this and a team change could wait for each other forever.
    """
    organisation = await session.scalar(
        select(Organisation)
        .where(Organisation.id == organisation_id, Organisation.deleted_at.is_(None))
        .with_for_update(key_share=True)
    )
    if organisation is None:
        raise NotFoundError
    if organisation.status not in allowed:
        raise StatusChangeError
    return organisation


async def _change_modules(
    session: AsyncSession,
    organisation: Organisation,
    modules: list[str],
    actor: AppUser,
) -> None:
    before = await organisation_service.list_modules(session, organisation.id)
    await organisation_service.set_modules(
        session, organisation.id, modules, actor_id=actor.id
    )
    await session.flush()
    after = await organisation_service.list_modules(session, organisation.id)
    organisation_service.record_change(
        session,
        actor=actor,
        organisation_id=organisation.id,
        action=AuditAction.ORGANISATION_MODULES_CHANGED,
        entity=organisation,
        before={"modules": [module.code for module, enabled in before if enabled]},
        after={"modules": [module.code for module, enabled in after if enabled]},
    )


async def invite_organisation(
    session: AsyncSession, actor: AppUser, data: OrganisationInvite
) -> tuple[str, InviteLink]:
    organisation, admin_role = await organisation_service.create_organisation(
        session,
        details=data.organisation,
        join_method=JoinMethod.PLATFORM_INVITE,
        module_codes=data.modules,
        actor_id=actor.id,
    )
    organisation_service.record_change(
        session,
        actor=actor,
        organisation_id=organisation.id,
        action=AuditAction.ORGANISATION_INVITED,
        entity=organisation,
        after={"name": organisation.name, "modules": sorted(data.modules)},
    )
    link = await organisation_service.add_invite(
        session,
        actor=actor,
        organisation_id=organisation.id,
        email=data.admin.email,
        name=data.admin.name,
        phone=data.admin.phone,
        role=admin_role,
    )
    await billing_service.give_plan(session, actor, organisation.id, data.plan)
    await session.commit()
    link = await organisation_service.email_invite(
        link,
        to=data.admin.email,
        organisation_name=organisation.name,
        is_owner=True,
    )
    return organisation.id, link


async def renew_owner_invite(
    session: AsyncSession, actor: AppUser, organisation_id: str
) -> InviteLink:
    try:
        link, email, organisation_name = await organisation_service.renew_owner_invite(
            session, organisation_id, actor=actor
        )
    except NotFoundError:
        # Tells a missing organisation (404) apart from one with another status (409)
        await _lock_organisation(session, organisation_id)
        raise
    await session.commit()
    return await organisation_service.email_invite(
        link, to=email, organisation_name=organisation_name, is_owner=True
    )


async def update_organisation(
    session: AsyncSession,
    actor: AppUser,
    organisation_id: str,
    data: OrganisationDetailsUpdate,
) -> OrganisationDetail:
    organisation = await _lock_organisation(
        session, organisation_id, *OrganisationStatus
    )
    changes = data.model_dump(exclude_unset=True)
    if changes:
        before = {name: getattr(organisation, name) for name in changes}
        for name, value in changes.items():
            setattr(organisation, name, value)
        organisation.mark_updated(actor.id)
        organisation_service.record_change(
            session,
            actor=actor,
            organisation_id=organisation.id,
            action=AuditAction.ORGANISATION_UPDATED,
            entity=organisation,
            before=before,
            after=changes,
        )
        await session.commit()
    return await get_organisation(session, organisation_id)


async def update_owner(
    session: AsyncSession, actor: AppUser, organisation_id: str, data: OwnerUpdate
) -> OrganisationDetail:
    """Change the account of the owner, who must have joined already."""
    await _lock_organisation(
        session,
        organisation_id,
        OrganisationStatus.ACTIVE,
        OrganisationStatus.INACTIVE,
    )
    owner = await session.scalar(
        select(AppUser)
        .join(Membership, Membership.user_id == AppUser.id)
        .where(
            Membership.organisation_id == organisation_id,
            Membership.is_owner,
            Membership.deleted_at.is_(None),
            AppUser.deleted_at.is_(None),
        )
        .with_for_update(of=AppUser)
    )
    if owner is None:
        raise NotFoundError
    changes = {
        name: value
        for name, value in data.model_dump(exclude_unset=True).items()
        if getattr(owner, name) != value
    }
    if changes:
        before = {name: getattr(owner, name) for name in changes}
        for name, value in changes.items():
            setattr(owner, name, value)
        owner.mark_updated(actor.id)
        try:
            await session.flush()
        except IntegrityError as exc:
            await session.rollback()
            raise EmailInUseError from exc
        if "email" in changes:
            # Whoever reads the old mailbox must not get in any more
            owner.email_verified_at = None
            await auth_service.close_reset_links(session, owner.id, actor_id=actor.id)
            await auth_service.revoke_sessions(session, owner.id, actor_id=actor.id)
        audit_service.record_event(
            session,
            action=UserAction.USER_UPDATED,
            entity_type=AppUser.__tablename__,
            entity_id=owner.id,
            organisation_id=organisation_id,
            actor_id=actor.id,
            actor_label=actor.name,
            before=before,
            after=changes,
        )
        await session.commit()
    return await get_organisation(session, organisation_id)


async def activate(
    session: AsyncSession, actor: AppUser, organisation_id: str
) -> OrganisationDetail:
    organisation = await _lock_organisation(
        session, organisation_id, OrganisationStatus.INACTIVE
    )
    organisation_service.change_status(
        session, organisation, OrganisationStatus.ACTIVE, actor=actor
    )
    await session.commit()
    return await get_organisation(session, organisation_id)


async def deactivate(
    session: AsyncSession, actor: AppUser, organisation_id: str, reason: str
) -> OrganisationDetail:
    organisation = await _lock_organisation(
        session, organisation_id, OrganisationStatus.ACTIVE
    )
    organisation_service.change_status(
        session, organisation, OrganisationStatus.INACTIVE, actor=actor, reason=reason
    )
    await auth_service.revoke_organisation_sessions(
        session, organisation_id, actor_id=actor.id
    )
    await session.commit()
    return await get_organisation(session, organisation_id)


async def update_modules(
    session: AsyncSession, actor: AppUser, organisation_id: str, modules: list[str]
) -> OrganisationDetail:
    organisation = await _lock_organisation(
        session, organisation_id, *OrganisationStatus
    )
    await _change_modules(session, organisation, modules, actor)
    await session.commit()
    return await get_organisation(session, organisation_id)


async def transfer_ownership(
    session: AsyncSession, actor: AppUser, organisation_id: str, member_id: str
) -> OrganisationDetail:
    await _lock_organisation(
        session,
        organisation_id,
        OrganisationStatus.ACTIVE,
        OrganisationStatus.INACTIVE,
    )
    await organisation_service.transfer_ownership(
        session, organisation_id, member_id, actor=actor
    )
    return await get_organisation(session, organisation_id)


async def remove(session: AsyncSession, actor: AppUser, organisation_id: str) -> None:
    """Delete an organisation in any status and log everyone out.

    People keep their account, so the same email can register or be invited again.
    """
    # Invites first, in the same order as when an invite is accepted
    invites = await session.scalars(
        select(TeamInvite)
        .join(Organisation, Organisation.id == TeamInvite.organisation_id)
        .where(
            TeamInvite.organisation_id == organisation_id,
            TeamInvite.status == InviteStatus.PENDING,
            TeamInvite.deleted_at.is_(None),
        )
        .order_by(TeamInvite.id)
        .with_for_update(of=[TeamInvite.id, Organisation.id], key_share=True)
    )
    open_invites = list(invites)
    organisation = await _lock_organisation(
        session, organisation_id, *OrganisationStatus
    )
    # Before the memberships go, because they tell who has to be logged out
    await auth_service.revoke_organisation_sessions(
        session, organisation_id, actor_id=actor.id
    )
    memberships = await session.scalars(
        select(Membership)
        .where(
            Membership.organisation_id == organisation_id,
            Membership.deleted_at.is_(None),
        )
        .order_by(Membership.id)
        .with_for_update()
    )
    for membership in memberships:
        membership.mark_deleted(actor.id)
    await billing_service.cancel_open_orders(session, organisation_id, actor=actor)
    organisation_service.remove_organisation(
        session, organisation, open_invites, actor=actor
    )
    await session.commit()


# Plans and payments. The rest of billing is in src/billing


async def give_plan(
    session: AsyncSession, actor: AppUser, organisation_id: str, grant: PlanGrant
) -> PlanGiven:
    order = await billing_service.give_plan(session, actor, organisation_id, grant)
    order_id = order.id if order else None
    await session.commit()
    organisation = await get_organisation(session, organisation_id)
    email_sent = None
    if organisation.status == OrganisationStatus.INVITED:
        # A company that registered with an unpaid plan has no such link yet
        link = await renew_owner_invite(session, actor, organisation_id)
        email_sent = link.email_sent
    return PlanGiven(
        order=await billing_service.get_order(session, order_id) if order_id else None,
        email_sent=email_sent,
        organisation=organisation,
    )


async def record_payment(
    session: AsyncSession, actor: AppUser, order_id: str, data: PaymentCreate
) -> PaymentRecorded:
    """Confirm a payment and tell the customer.

    A company that registered itself gets the link to set a password only now.
    """
    organisation, order = await billing_service.record_payment(
        session, actor, order_id, data
    )
    await session.commit()
    sent, link = await payment_service.tell_customer(
        session,
        organisation,
        order,
        amount_minor=data.amount_minor or order.total_minor,
        actor=actor,
    )
    return PaymentRecorded(order=order, email_sent=sent, set_password_link=link)


# Users


def _select_users() -> Select[Any]:
    last_login = (
        select(func.max(UserSession.created_at))
        .where(UserSession.user_id == AppUser.id)
        .correlate(AppUser)
        .scalar_subquery()
    )
    return (
        select(
            AppUser,
            Membership.is_owner.label("is_owner"),
            Membership.status.label("member_status"),
            Organisation.id.label("organisation_id"),
            Organisation.name.label("organisation_name"),
            last_login.label("last_login_at"),
        )
        .outerjoin(
            Membership,
            and_(Membership.user_id == AppUser.id, Membership.deleted_at.is_(None)),
        )
        .outerjoin(
            Organisation,
            and_(
                Organisation.id == Membership.organisation_id,
                Organisation.deleted_at.is_(None),
            ),
        )
        .where(AppUser.deleted_at.is_(None))
    )


def _read_user(row: Any) -> UserItem:
    user, is_owner, member_status, organisation_id, organisation_name, last_login = row
    return UserItem(
        id=user.id,
        name=user.name,
        email=user.email,
        phone=user.phone,
        is_active=user.is_active,
        is_platform_admin=user.is_platform_admin,
        organisation=(
            UserOrganisation(
                id=organisation_id,
                name=organisation_name,
                is_owner=is_owner,
                member_status=member_status,
            )
            if organisation_id
            else None
        ),
        last_login_at=last_login,
        created_at=user.created_at,
    )


async def list_users(
    session: AsyncSession,
    *,
    status: UserStatus | None,
    organisation_id: str | None,
    search: str | None,
    page: PaginationParams,
) -> tuple[list[UserItem], int]:
    query = _select_users().order_by(AppUser.created_at.desc(), AppUser.id)
    if status is not None:
        query = query.where(AppUser.is_active.is_(status == UserStatus.ACTIVE))
    if organisation_id is not None:
        query = query.where(Organisation.id == organisation_id)
    if search:
        query = query.where(
            or_(
                AppUser.name.icontains(search, autoescape=True),
                AppUser.email.icontains(search, autoescape=True),
                Organisation.name.icontains(search, autoescape=True),
            )
        )
    rows, total = await fetch_page(session, query, page)
    return [_read_user(row) for row in rows], total


async def get_user(session: AsyncSession, user_id: str) -> UserDetail:
    row = (
        await session.execute(_select_users().where(AppUser.id == user_id).limit(1))
    ).first()
    if row is None:
        raise NotFoundError
    item = _read_user(row)
    roles: list[str] = []
    if item.organisation is not None:
        roles = list(
            await session.scalars(
                select(OrganisationRole.name)
                .join(MembershipRole, MembershipRole.role_id == OrganisationRole.id)
                .join(Membership, Membership.id == MembershipRole.membership_id)
                .where(
                    Membership.user_id == user_id,
                    Membership.organisation_id == item.organisation.id,
                    Membership.deleted_at.is_(None),
                    MembershipRole.deleted_at.is_(None),
                    OrganisationRole.deleted_at.is_(None),
                )
                .order_by(OrganisationRole.name)
            )
        )
    return UserDetail(
        **item.model_dump(), roles=roles, locked_until=row[0].locked_until
    )


async def set_user_active(
    session: AsyncSession, actor: AppUser, user_id: str, *, is_active: bool
) -> UserDetail:
    """Switch an account on or off. Off logs the person out everywhere at once."""
    user = await session.scalar(
        select(AppUser)
        .where(AppUser.id == user_id, AppUser.deleted_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if user is None:
        raise NotFoundError
    if user.id == actor.id and not is_active:
        raise OwnAccountError
    if user.is_active == is_active:
        raise AlreadyActiveError if is_active else AlreadyInactiveError
    user.is_active = is_active
    user.mark_updated(actor.id)
    if not is_active:
        await auth_service.revoke_sessions(session, user.id, actor_id=actor.id)
    await _record_user_event(
        session,
        actor,
        user,
        UserAction.USER_ACTIVATED if is_active else UserAction.USER_DEACTIVATED,
    )
    await session.commit()
    return await get_user(session, user_id)


async def send_user_reset(session: AsyncSession, actor: AppUser, user_id: str) -> None:
    user = await session.scalar(
        select(AppUser).where(AppUser.id == user_id, AppUser.deleted_at.is_(None))
    )
    if user is None:
        raise NotFoundError
    if not await auth_service.send_reset_to(session, user.email):
        raise ResetNotSentError
    await _record_user_event(session, actor, user, UserAction.USER_RESET_SENT)
    await session.commit()


async def _record_user_event(
    session: AsyncSession, actor: AppUser, user: AppUser, action: UserAction
) -> None:
    organisation_id = await session.scalar(
        select(Membership.organisation_id)
        .where(Membership.user_id == user.id, Membership.deleted_at.is_(None))
        .limit(1)
    )
    audit_service.record_event(
        session,
        action=action,
        entity_type=AppUser.__tablename__,
        entity_id=user.id,
        organisation_id=organisation_id,
        actor_id=actor.id,
        actor_label=actor.name,
        after={"name": user.name},
    )


# Overview


async def read_overview(session: AsyncSession) -> PlatformOverview:
    now = datetime.now(UTC)
    day = today()
    month_start = day.replace(day=1)
    # The refund day is a time in UTC, so it is compared as a day in India
    refund_day = func.date(func.timezone(BUSINESS_TIMEZONE, Payment.refunded_at))

    statuses = await session.execute(
        select(Organisation.status, func.count())
        .where(Organisation.deleted_at.is_(None))
        .group_by(Organisation.status)
    )
    received, received_month, refunded_month = (
        await session.execute(
            select(
                func.coalesce(func.sum(Payment.amount_minor - Payment.refund_minor), 0),
                func.coalesce(
                    func.sum(
                        case((Payment.paid_on >= month_start, Payment.amount_minor))
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(case((refund_day >= month_start, Payment.refund_minor))), 0
                ),
            ).where(Payment.deleted_at.is_(None))
        )
    ).one()
    is_overdue = and_(
        BillingOrder.terms == OrderTerms.PAY_LATER, BillingOrder.due_on < day
    )
    waiting, overdue, to_check = (
        await session.execute(
            select(
                func.count(),
                func.count(case((is_overdue, 1))),
                func.count(BillingOrder.payment_reported_at),
            ).where(
                BillingOrder.status == OrderStatus.AWAITING_PAYMENT,
                BillingOrder.deleted_at.is_(None),
            )
        )
    ).one()
    credits_sold = await session.scalar(
        select(func.coalesce(func.sum(BillingOrder.credits), 0))
        .join(Payment, Payment.order_id == BillingOrder.id)
        .where(
            Payment.status == PaymentStatus.RECEIVED,
            Payment.deleted_at.is_(None),
            BillingOrder.deleted_at.is_(None),
        )
    )
    credits_used = await session.scalar(
        select(func.count()).where(
            CreditTransaction.kind == CreditKind.USED,
            CreditTransaction.deleted_at.is_(None),
        )
    )
    ending = await session.scalar(
        select(func.count(OrganisationPlan.organisation_id.distinct()))
        .join(Organisation, Organisation.id == OrganisationPlan.organisation_id)
        .where(
            Organisation.deleted_at.is_(None),
            OrganisationPlan.status == PackStatus.ACTIVE,
            OrganisationPlan.deleted_at.is_(None),
            OrganisationPlan.credits_left > 0,
            OrganisationPlan.ends_at > now,
            OrganisationPlan.ends_at <= now + ENDING_SOON,
        )
    )
    users = await session.scalar(
        select(func.count()).where(
            AppUser.is_active,
            AppUser.is_platform_admin.is_(False),
            AppUser.deleted_at.is_(None),
        )
    )
    return PlatformOverview(
        organisations=OrganisationCounts(
            **{status: number for status, number in statuses}
        ),
        users=users or 0,
        revenue_this_month_minor=received_month - refunded_month,
        revenue_total_minor=received,
        currency=CURRENCY,
        credits_sold=credits_sold or 0,
        credits_used=credits_used or 0,
        payments_to_check=to_check,
        orders_awaiting_payment=waiting - overdue,
        orders_overdue=overdue,
        organisations_ending_soon=ending or 0,
    )


# Audit log


async def list_audit_events(
    session: AsyncSession,
    *,
    organisation_id: str | None,
    action: str | None,
    actor_id: str | None,
    entity_id: str | None,
    page: PaginationParams,
) -> tuple[list[AuditEventRead], int]:
    query = (
        select(AuditEvent, Organisation.name.label("organisation_name"))
        .outerjoin(Organisation, Organisation.id == AuditEvent.organisation_id)
        .where(AuditEvent.deleted_at.is_(None))
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id)
    )
    if organisation_id is not None:
        query = query.where(AuditEvent.organisation_id == organisation_id)
    if action:
        # `payment` finds every action about payments
        query = query.where(AuditEvent.action.startswith(action, autoescape=True))
    if actor_id is not None:
        query = query.where(AuditEvent.actor_id == actor_id)
    if entity_id is not None:
        query = query.where(AuditEvent.entity_id == entity_id)
    rows, total = await fetch_page(session, query, page)
    items = [
        AuditEventRead(
            id=event.id,
            action=event.action,
            actor_name=event.actor_label,
            organisation_id=event.organisation_id,
            organisation_name=organisation_name,
            entity_type=event.entity_type,
            entity_id=event.entity_id,
            before=event.before,
            after=event.after,
            created_at=event.created_at,
        )
        for event, organisation_name in rows
    ]
    return items, total
