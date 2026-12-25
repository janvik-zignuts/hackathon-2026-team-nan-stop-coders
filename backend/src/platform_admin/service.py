from sqlalchemy import Select, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from src.auth import service as auth_service
from src.auth.models import AppUser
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
    Organisation,
    OrganisationStatusEvent,
    TeamInvite,
)
from src.organisations.schemas import InviteLink
from src.pagination import MAX_PAGE_SIZE, PaginationParams
from src.platform_admin.schemas import (
    OrganisationDetail,
    OrganisationInvite,
    OrganisationListItem,
    OrganisationModuleRead,
    OwnerRead,
    StatusEventRead,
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
        owner=OwnerRead(name=owner.name, email=owner.email) if owner else None,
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
    rows, total = await organisation_service.fetch_page(session, query, page)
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
    invited_email = None
    if organisation.status == OrganisationStatus.INVITED:
        invited_email = await session.scalar(
            select(TeamInvite.email).where(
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
        invited_email=invited_email,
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
        details=data,
        status=OrganisationStatus.INVITED,
        join_method=JoinMethod.PLATFORM_INVITE,
        module_codes=data.modules,
        actor_id=actor.id,
    )
    organisation_service.record_status(
        session, organisation, from_status=None, actor_id=actor.id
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
        email=data.owner_email,
        role=admin_role,
    )
    await session.commit()
    link = await organisation_service.email_invite(
        link,
        to=data.owner_email,
        organisation_name=organisation.name,
        is_owner=True,
    )
    return organisation.id, link


async def renew_owner_invite(
    session: AsyncSession, actor: AppUser, organisation_id: str
) -> InviteLink:
    # Locked in the same order as when an invite is accepted
    invite = await session.scalar(
        select(TeamInvite)
        .join(Organisation, Organisation.id == TeamInvite.organisation_id)
        .where(
            TeamInvite.organisation_id == organisation_id,
            TeamInvite.status == InviteStatus.PENDING,
            TeamInvite.deleted_at.is_(None),
            Organisation.status == OrganisationStatus.INVITED,
            Organisation.deleted_at.is_(None),
        )
        .with_for_update(of=[TeamInvite.id, Organisation.id], key_share=True)
    )
    if invite is None:
        # Tells a missing organisation (404) apart from one with another status (409)
        await _lock_organisation(session, organisation_id)
        raise NotFoundError
    link = organisation_service.renew(session, invite, actor=actor)
    organisation_name = await session.scalar(
        select(Organisation.name).where(Organisation.id == organisation_id)
    )
    await session.commit()
    return await organisation_service.email_invite(
        link,
        to=invite.email,
        organisation_name=organisation_name or "your organisation",
        is_owner=True,
    )


async def approve(
    session: AsyncSession, actor: AppUser, organisation_id: str, modules: list[str]
) -> OrganisationDetail:
    organisation = await _lock_organisation(
        session,
        organisation_id,
        OrganisationStatus.PENDING,
        OrganisationStatus.REJECTED,
    )
    await _change_modules(session, organisation, modules, actor)
    organisation_service.change_status(
        session, organisation, OrganisationStatus.ACTIVE, actor=actor
    )
    await session.commit()
    return await get_organisation(session, organisation_id)


async def reject(
    session: AsyncSession, actor: AppUser, organisation_id: str, reason: str
) -> OrganisationDetail:
    organisation = await _lock_organisation(
        session, organisation_id, OrganisationStatus.PENDING
    )
    organisation_service.change_status(
        session, organisation, OrganisationStatus.REJECTED, actor=actor, reason=reason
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
    # A pending or rejected organisation gets its modules when it is approved
    organisation = await _lock_organisation(
        session,
        organisation_id,
        OrganisationStatus.ACTIVE,
        OrganisationStatus.INACTIVE,
        OrganisationStatus.INVITED,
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
    """Remove a company that never became active, and free its email.

    Its roles, settings and modules stay: they can only be reached through it.
    """
    # Invites first, in the same order as when an invite is accepted
    invites = await session.scalars(
        select(TeamInvite)
        .join(Organisation, Organisation.id == TeamInvite.organisation_id)
        .where(
            TeamInvite.organisation_id == organisation_id,
            TeamInvite.status == InviteStatus.PENDING,
            TeamInvite.deleted_at.is_(None),
            Organisation.status == OrganisationStatus.INVITED,
        )
        .with_for_update(of=[TeamInvite.id, Organisation.id], key_share=True)
    )
    open_invites = list(invites)
    organisation = await _lock_organisation(
        session,
        organisation_id,
        OrganisationStatus.PENDING,
        OrganisationStatus.REJECTED,
        OrganisationStatus.INVITED,
    )
    for invite in open_invites:
        invite.status = InviteStatus.CANCELLED
        invite.mark_updated(actor.id)

    # Only the person who sent the request: nobody else can join before approval.
    # Registering always creates a new account, so it has no other organisation
    rows = await session.execute(
        select(Membership, AppUser)
        .join(AppUser, AppUser.id == Membership.user_id)
        .where(
            Membership.organisation_id == organisation_id,
            Membership.deleted_at.is_(None),
            AppUser.deleted_at.is_(None),
        )
        .with_for_update()
    )
    for membership, user in rows.all():
        membership.mark_deleted(actor.id)
        user.mark_deleted(actor.id)
        await auth_service.revoke_sessions(session, user.id, actor_id=actor.id)
    organisation.mark_deleted(actor.id)
    organisation_service.record_change(
        session,
        actor=actor,
        organisation_id=organisation.id,
        action=AuditAction.ORGANISATION_REMOVED,
        entity=organisation,
        before={"name": organisation.name, "status": organisation.status},
    )
    await session.commit()
