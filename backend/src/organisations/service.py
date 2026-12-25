import secrets
from collections import defaultdict
from collections.abc import Collection, Iterable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth import service as auth_service
from src.auth.exceptions import (
    AccountInactiveError,
    EmailInUseError,
    OrganisationUnavailableError,
)
from src.auth.models import AppUser
from src.auth.schemas import RoleSummary
from src.auth.service import AuthContext
from src.auth.utils import build_link, create_link_token, hash_token
from src.billing import service as billing_service
from src.billing.schemas import PlanRead
from src.email import service as email_service
from src.exceptions import NotFoundError, PermissionDeniedError
from src.models import AuditedBase, generate_id
from src.organisations.constants import (
    INVITE_LIFETIME,
    INVITE_LINK_PATH,
    STARTER_ROLES,
    AuditAction,
    InviteStatus,
    JoinMethod,
    MembershipStatus,
    OrganisationStatus,
    RegistrationStep,
    RoleCode,
)
from src.organisations.exceptions import (
    AccessNotHeldError,
    AlreadyInOrganisationError,
    AlreadyInvitedError,
    ConflictError,
    InviteExpiredError,
    InviteNotPendingError,
    InviteNotValidError,
    MemberHasMoreAccessError,
    NameRequiredError,
    NewOwnerError,
    NotSetUpError,
    OwnAccessError,
    OwnerAlreadyInvitedError,
    OwnerProtectedError,
    OwnRoleError,
    RegistrationPaidError,
    RoleHasMoreAccessError,
    RoleInUseError,
    RoleNameInUseError,
    UnknownModuleError,
    UnknownPermissionError,
    UnknownRoleError,
    WrongPasswordError,
)
from src.organisations.models import (
    AccessModule,
    Membership,
    MembershipModule,
    MembershipRole,
    Organisation,
    OrganisationModule,
    OrganisationRole,
    OrganisationSettings,
    OrganisationStatusEvent,
    Permission,
    RolePermission,
    TeamInvite,
)
from src.organisations.schemas import (
    AccessOptions,
    InviteAcceptRequest,
    InviteCreate,
    InviteLink,
    InvitePreview,
    InviteRead,
    MemberRead,
    ModuleOption,
    OrganisationDetails,
    OrganisationRead,
    OrganisationRegistered,
    OrganisationUpdate,
    PermissionOption,
    RegisterRequest,
    RoleCreate,
    RoleRead,
    RoleUpdate,
)
from src.organisations.utils import slugify
from src.pagination import PaginationParams, fetch_page
from src.recordings.config import recording_settings

# Shared helpers


def record_change(
    session: AsyncSession,
    *,
    actor: AppUser | None,
    organisation_id: str,
    action: AuditAction,
    entity: AuditedBase,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    """The actor is None only when a company registers, before anyone has an account."""
    audit_service.record_event(
        session,
        action=action,
        entity_type=entity.__tablename__,
        entity_id=entity.id,
        organisation_id=organisation_id,
        actor_id=actor.id if actor else None,
        actor_label=actor.name if actor else audit_service.SYSTEM_ACTOR,
        before=before,
        after=after,
    )


async def list_modules(
    session: AsyncSession, organisation_id: str
) -> list[tuple[AccessModule, bool]]:
    """Every module in menu order, and whether it is on for the organisation."""
    rows = await session.execute(
        select(
            AccessModule,
            or_(
                AccessModule.is_core,
                func.coalesce(OrganisationModule.is_enabled, False),
            ),
        )
        .outerjoin(
            OrganisationModule,
            and_(
                OrganisationModule.module_id == AccessModule.id,
                OrganisationModule.organisation_id == organisation_id,
                OrganisationModule.deleted_at.is_(None),
            ),
        )
        .where(AccessModule.deleted_at.is_(None))
        .order_by(AccessModule.position)
    )
    return [(module, enabled) for module, enabled in rows]


async def _find_modules(
    session: AsyncSession, codes: Collection[str]
) -> list[AccessModule]:
    modules = await session.scalars(
        select(AccessModule).where(
            AccessModule.code.in_(set(codes)), AccessModule.deleted_at.is_(None)
        )
    )
    found = list(modules)
    if len(found) != len(set(codes)):
        raise UnknownModuleError
    return found


async def _role_access(
    session: AsyncSession, role_ids: Collection[str]
) -> list[tuple[str, str, str]]:
    """Role ID, module ID and permission code for everything these roles allow."""
    rows = await session.execute(
        select(RolePermission.role_id, Permission.module_id, Permission.code)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(
            RolePermission.role_id.in_(role_ids),
            RolePermission.deleted_at.is_(None),
            Permission.deleted_at.is_(None),
        )
        .order_by(Permission.code)
    )
    return [(role_id, module_id, code) for role_id, module_id, code in rows]


async def _disabled_modules(
    session: AsyncSession, membership_ids: Collection[str]
) -> dict[str, dict[str, str]]:
    """Modules switched off for each person: {membership ID: {module ID: code}}."""
    rows = await session.execute(
        select(MembershipModule.membership_id, AccessModule.id, AccessModule.code)
        .join(AccessModule, AccessModule.id == MembershipModule.module_id)
        .where(
            MembershipModule.membership_id.in_(membership_ids),
            MembershipModule.is_enabled.is_(False),
            MembershipModule.deleted_at.is_(None),
        )
        .order_by(AccessModule.position)
    )
    disabled: dict[str, dict[str, str]] = defaultdict(dict)
    for membership_id, module_id, code in rows:
        disabled[membership_id][module_id] = code
    return disabled


async def _has_all_access(
    session: AsyncSession,
    context: AuthContext,
    role_ids: Collection[str],
    disabled_module_ids: Collection[str],
) -> bool:
    """Whether the logged-in person has everything these roles allow.

    Modules that are off for the organisation count too. Otherwise a role could allow
    more than this person has as soon as such a module is switched on.
    """
    if context.is_owner:
        return True
    own_disabled = await _disabled_modules(session, [context.membership_id])
    own_roles = await _role_access(session, [role.id for role in context.roles])
    held = {
        code
        for _, module_id, code in own_roles
        if module_id not in own_disabled.get(context.membership_id, {})
    }
    allowed = {
        code
        for _, module_id, code in await _role_access(session, role_ids)
        if module_id not in disabled_module_ids
    }
    return allowed <= held


def _can_give_permissions(context: AuthContext, codes: Collection[str]) -> bool:
    """The owner can give every permission, also one that no role has any more."""
    return context.is_owner or set(codes) <= set(context.permissions)


async def _check_can_give(
    session: AsyncSession,
    context: AuthContext,
    role_ids: Collection[str],
    disabled_module_ids: Collection[str],
) -> None:
    """Nobody can give access they do not have."""
    if not await _has_all_access(session, context, role_ids, disabled_module_ids):
        raise AccessNotHeldError


async def _find_roles(
    session: AsyncSession, organisation_id: str, role_ids: Collection[str]
) -> list[OrganisationRole]:
    # Locked for reading, so a role cannot be deleted while it is being given
    roles = await session.scalars(
        select(OrganisationRole)
        .where(
            OrganisationRole.id.in_(set(role_ids)),
            OrganisationRole.organisation_id == organisation_id,
            OrganisationRole.deleted_at.is_(None),
        )
        .order_by(OrganisationRole.id)
        .with_for_update(read=True)
    )
    found = list(roles)
    if len(found) != len(set(role_ids)):
        raise UnknownRoleError
    return found


async def _find_admin_role(
    session: AsyncSession, organisation_id: str
) -> OrganisationRole | None:
    """The organisation can delete it. Locked, so that cannot happen while it is given."""
    return await session.scalar(
        select(OrganisationRole)
        .where(
            OrganisationRole.organisation_id == organisation_id,
            OrganisationRole.code == RoleCode.ORGANISATION_ADMIN,
            OrganisationRole.deleted_at.is_(None),
        )
        .with_for_update(read=True)
    )


# Creating an organisation. Also used by platform_admin


async def create_organisation(
    session: AsyncSession,
    *,
    details: OrganisationDetails,
    join_method: JoinMethod,
    module_codes: Collection[str],
    actor_id: str | None,
) -> tuple[Organisation, OrganisationRole]:
    """Add an organisation with its settings, starter roles and modules.

    It stays `invited` until its owner sets a password. Its credits start then too.

    Returns it with its organisation admin role. The caller commits.
    """
    permissions = list(
        await session.scalars(select(Permission).where(Permission.deleted_at.is_(None)))
    )
    if not permissions:
        raise NotSetUpError

    slug = slugify(details.name)
    slug_taken = await session.scalar(
        select(Organisation.id).where(
            func.lower(Organisation.slug) == slug, Organisation.deleted_at.is_(None)
        )
    )
    if slug_taken:
        slug = f"{slug[:190]}-{secrets.token_hex(3)}"

    organisation = Organisation(
        id=generate_id(),
        name=details.name,
        slug=slug,
        industry=details.industry,
        website=details.website,
        phone=details.phone,
        email=details.email,
        status=OrganisationStatus.INVITED,
        join_method=join_method,
    )
    organisation.mark_created(actor_id)
    session.add(organisation)
    try:
        await session.flush()
    except IntegrityError as exc:
        # Another organisation took the same slug a moment ago
        await session.rollback()
        raise ConflictError from exc

    settings = OrganisationSettings(organisation_id=organisation.id)
    settings.mark_created(actor_id)
    admin_role = OrganisationRole(
        id=generate_id(),
        organisation_id=organisation.id,
        code=RoleCode.ORGANISATION_ADMIN,
        name="Organisation admin",
        description="Manages the team, roles and settings",
        is_system=True,
    )
    granted = [(admin_role, permissions)]
    for code, name, description, codes in STARTER_ROLES:
        role = OrganisationRole(
            id=generate_id(),
            organisation_id=organisation.id,
            code=code,
            name=name,
            description=description,
            is_system=True,
        )
        granted.append((role, [p for p in permissions if p.code in codes]))
    for role, _ in granted:
        role.mark_created(actor_id)
    session.add_all([settings, *(role for role, _ in granted)])
    # Roles must exist in the database before their permissions
    await session.flush()

    for role, role_permissions in granted:
        _add_role_permissions(session, role, role_permissions, actor_id=actor_id)
    await set_modules(session, organisation.id, module_codes, actor_id=actor_id)
    record_status(session, organisation, from_status=None, actor_id=actor_id)
    return organisation, admin_role


def _add_role_permissions(
    session: AsyncSession,
    role: OrganisationRole,
    permissions: Iterable[Permission],
    *,
    actor_id: str | None,
    membership_id: str | None = None,
) -> None:
    for permission in permissions:
        row = RolePermission(
            organisation_id=role.organisation_id,
            role_id=role.id,
            permission_id=permission.id,
            granted_by_membership_id=membership_id,
        )
        row.mark_created(actor_id)
        session.add(row)


async def set_modules(
    session: AsyncSession,
    organisation_id: str,
    codes: Collection[str],
    *,
    actor_id: str | None,
) -> None:
    """Switch on exactly these modules. Core modules are always on. The caller commits."""
    await _find_modules(session, codes)
    modules = await session.scalars(
        select(AccessModule).where(AccessModule.deleted_at.is_(None))
    )
    rows = await session.scalars(
        select(OrganisationModule).where(
            OrganisationModule.organisation_id == organisation_id,
            OrganisationModule.deleted_at.is_(None),
        )
    )
    current = {row.module_id: row for row in rows}
    for module in modules:
        enabled = module.is_core or module.code in codes
        row = current.get(module.id)
        if row is None:
            row = OrganisationModule(
                organisation_id=organisation_id,
                module_id=module.id,
                is_enabled=enabled,
            )
            row.mark_created(actor_id)
            session.add(row)
        elif row.is_enabled != enabled:
            row.is_enabled = enabled
            row.mark_updated(actor_id)


def record_status(
    session: AsyncSession,
    organisation: Organisation,
    *,
    from_status: str | None,
    actor_id: str | None,
    reason: str = "",
) -> None:
    event = OrganisationStatusEvent(
        organisation_id=organisation.id,
        from_status=from_status,
        to_status=organisation.status,
        reason=reason,
        actor_id=actor_id,
    )
    event.mark_created(actor_id)
    session.add(event)


def change_status(
    session: AsyncSession,
    organisation: Organisation,
    status: OrganisationStatus,
    *,
    actor: AppUser,
    reason: str = "",
) -> None:
    """Change the status with its history. The caller checks that it is allowed."""
    before = organisation.status
    organisation.status = status
    organisation.mark_updated(actor.id)
    record_status(
        session, organisation, from_status=before, actor_id=actor.id, reason=reason
    )
    record_change(
        session,
        actor=actor,
        organisation_id=organisation.id,
        action=AuditAction.ORGANISATION_STATUS_CHANGED,
        entity=organisation,
        before={"status": before},
        after={"status": status, "reason": reason},
    )


async def _add_member(
    session: AsyncSession,
    *,
    organisation_id: str,
    user_id: str,
    role_id: str,
    is_owner: bool,
    disabled_module_ids: Iterable[str] = (),
) -> Membership:
    membership = Membership(
        id=generate_id(),
        organisation_id=organisation_id,
        user_id=user_id,
        is_owner=is_owner,
    )
    membership.mark_created(user_id)
    session.add(membership)
    # The membership must exist in the database before its role and modules
    await session.flush()

    role = MembershipRole(
        organisation_id=organisation_id, membership_id=membership.id, role_id=role_id
    )
    role.mark_created(user_id)
    session.add(role)
    for module_id in disabled_module_ids:
        _disable_module(session, membership, module_id, actor_id=user_id)
    return membership


def _disable_module(
    session: AsyncSession, membership: Membership, module_id: str, *, actor_id: str
) -> None:
    row = MembershipModule(
        organisation_id=membership.organisation_id,
        membership_id=membership.id,
        module_id=module_id,
        is_enabled=False,
    )
    row.mark_created(actor_id)
    session.add(row)


async def register(
    session: AsyncSession, data: RegisterRequest
) -> OrganisationRegistered:
    """A company joins by itself. It becomes active when its admin sets a password.

    With a paid plan it pays first: the link to set a password follows the payment.
    """
    admin = data.admin
    await _clear_unfinished_registration(session, admin.email)
    modules = await session.scalars(
        select(AccessModule.code).where(AccessModule.deleted_at.is_(None))
    )
    organisation, admin_role = await create_organisation(
        session,
        details=data.organisation,
        join_method=JoinMethod.REQUEST,
        module_codes=list(modules),
        actor_id=None,
    )
    record_change(
        session,
        actor=None,
        organisation_id=organisation.id,
        action=AuditAction.ORGANISATION_REGISTERED,
        entity=organisation,
        after={"name": organisation.name, "status": organisation.status},
    )
    link = await add_invite(
        session,
        actor=None,
        organisation_id=organisation.id,
        email=admin.email,
        name=admin.name,
        phone=admin.phone,
        role=admin_role,
    )
    checkout = await billing_service.add_registration_order(
        session, organisation.id, data.plan_code
    )
    await session.commit()
    if checkout is not None:
        # The invite keeps the admin's details, but nobody gets its link yet
        order, checkout_link = checkout
        sent = await email_service.send_checkout_link(
            to=admin.email,
            organisation_name=organisation.name,
            plan_name=order.plan_name,
            link=checkout_link,
        )
        return OrganisationRegistered(
            next_step=RegistrationStep.PAY,
            checkout_link=checkout_link,
            order=order,
            email_sent=sent,
        )
    link = await email_invite(
        link, to=admin.email, organisation_name=organisation.name, is_owner=True
    )
    return OrganisationRegistered(
        next_step=RegistrationStep.SET_PASSWORD,
        set_password_link=link.invite_link,
        expires_at=link.expires_at,
        email_sent=link.email_sent,
    )


async def switch_registration_to_free(
    session: AsyncSession, token: str
) -> OrganisationRegistered:
    """A company that did not pay uses the free plan, and can set a password now."""
    organisation_id = await billing_service.cancel_checkout(session, token)
    link, email, organisation_name = await renew_owner_invite(
        session, organisation_id, actor=None
    )
    await session.commit()
    link = await email_invite(
        link, to=email, organisation_name=organisation_name, is_owner=True
    )
    return OrganisationRegistered(
        next_step=RegistrationStep.SET_PASSWORD,
        set_password_link=link.invite_link,
        expires_at=link.expires_at,
        email_sent=link.email_sent,
    )


async def _clear_unfinished_registration(session: AsyncSession, email: str) -> None:
    """Let a person who never set a password register again, for example after a typo."""
    # One at a time for each email, so a double click cannot leave two organisations
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext(email))))
    rows = await session.execute(
        select(TeamInvite, Organisation)
        .join(Organisation, Organisation.id == TeamInvite.organisation_id)
        .where(
            func.lower(TeamInvite.email) == email,
            TeamInvite.status == InviteStatus.PENDING,
            TeamInvite.deleted_at.is_(None),
            Organisation.status == OrganisationStatus.INVITED,
            Organisation.deleted_at.is_(None),
        )
        .with_for_update(of=[TeamInvite.id, Organisation.id], key_share=True)
    )
    for invite, organisation in rows.all():
        if organisation.join_method == JoinMethod.PLATFORM_INVITE:
            raise OwnerAlreadyInvitedError
        if await billing_service.has_payment(session, organisation.id):
            raise RegistrationPaidError
        await billing_service.cancel_open_orders(session, organisation.id, actor=None)
        remove_organisation(session, organisation, [invite], actor=None)


def remove_organisation(
    session: AsyncSession,
    organisation: Organisation,
    open_invites: Iterable[TeamInvite],
    *,
    actor: AppUser | None,
) -> None:
    """Soft-delete an organisation and its open invites. The caller locks and commits.

    Its roles, settings, jobs and candidates stay: they can only be reached through it.
    """
    actor_id = actor.id if actor else None
    for invite in open_invites:
        invite.status = InviteStatus.CANCELLED
        invite.mark_updated(actor_id)
    organisation.mark_deleted(actor_id)
    record_change(
        session,
        actor=actor,
        organisation_id=organisation.id,
        action=AuditAction.ORGANISATION_REMOVED,
        entity=organisation,
        before={"name": organisation.name, "status": organisation.status},
    )


# Invites. Creating and renewing are also used by platform_admin


async def _belongs_to_organisation(session: AsyncSession, user_id: str) -> bool:
    # A deactivated member still belongs to the organisation
    query = (
        select(Membership.id)
        .join(Organisation, Organisation.id == Membership.organisation_id)
        .where(
            Membership.user_id == user_id,
            Membership.deleted_at.is_(None),
            Organisation.deleted_at.is_(None),
        )
        .limit(1)
    )
    return await session.scalar(query) is not None


def _renew_token(invite: TeamInvite) -> InviteLink:
    token = create_link_token()
    invite.token_hash = hash_token(token)
    invite.expires_at = datetime.now(UTC) + INVITE_LIFETIME
    return InviteLink(
        invite_id=invite.id,
        invite_link=build_link(INVITE_LINK_PATH, token),
        expires_at=invite.expires_at,
    )


async def email_invite(
    link: InviteLink, *, to: str, organisation_name: str, is_owner: bool
) -> InviteLink:
    """Email a saved invite. Call it after the commit: a failed email keeps the invite."""
    sent = await email_service.send_invite(
        to=to,
        organisation_name=organisation_name,
        link=link.invite_link,
        is_owner=is_owner,
    )
    return link.model_copy(update={"email_sent": sent})


async def add_invite(
    session: AsyncSession,
    *,
    actor: AppUser | None,
    organisation_id: str,
    email: str,
    role: OrganisationRole,
    name: str | None = None,
    phone: str | None = None,
    disabled_module_ids: Collection[str] = (),
) -> InviteLink:
    """Add an invite to the caller's transaction. The caller commits."""
    user = await session.scalar(
        select(AppUser).where(
            func.lower(AppUser.email) == email, AppUser.deleted_at.is_(None)
        )
    )
    if user is not None and (
        user.is_platform_admin or await _belongs_to_organisation(session, user.id)
    ):
        raise AlreadyInOrganisationError

    invite = TeamInvite(
        id=generate_id(),
        organisation_id=organisation_id,
        email=email,
        name=name,
        phone=phone,
        role_id=role.id,
        disabled_modules=sorted(disabled_module_ids),
        status=InviteStatus.PENDING,
        invited_by=actor.id if actor else None,
    )
    link = _renew_token(invite)
    invite.mark_created(actor.id if actor else None)
    session.add(invite)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise AlreadyInvitedError from exc
    record_change(
        session,
        actor=actor,
        organisation_id=organisation_id,
        action=AuditAction.INVITE_CREATED,
        entity=invite,
        after={"email": email, "role": role.name},
    )
    return link


def renew(
    session: AsyncSession, invite: TeamInvite, *, actor: AppUser | None
) -> InviteLink:
    """Replace the link of a pending invite. The caller locks it and commits."""
    link = _renew_token(invite)
    invite.mark_updated(actor.id if actor else None)
    record_change(
        session,
        actor=actor,
        organisation_id=invite.organisation_id,
        action=AuditAction.INVITE_RENEWED,
        entity=invite,
        after={"email": invite.email},
    )
    return link


async def renew_owner_invite(
    session: AsyncSession, organisation_id: str, *, actor: AppUser | None
) -> tuple[InviteLink, str, str]:
    """A new link for the owner of an organisation that nobody has joined yet.

    Returns it with the owner's email and the organisation's name. The caller commits
    and then sends it.
    """
    # Locked in the same order as when an invite is accepted
    row = (
        await session.execute(
            select(TeamInvite, Organisation.name)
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
    ).first()
    if row is None:
        raise NotFoundError
    invite, organisation_name = row
    return renew(session, invite, actor=actor), invite.email, organisation_name


async def create_invite(
    session: AsyncSession, context: AuthContext, data: InviteCreate
) -> InviteLink:
    [role] = await _find_roles(session, context.organisation_id, [data.role_id])
    disabled = {m.id for m in await _find_modules(session, data.disabled_modules)}
    await _check_can_give(session, context, [role.id], disabled)
    link = await add_invite(
        session,
        actor=context.user,
        organisation_id=context.organisation_id,
        email=data.email,
        role=role,
        disabled_module_ids=disabled,
    )
    await session.commit()
    return await _email_team_invite(context, link, to=data.email)


async def _email_team_invite(
    context: AuthContext, link: InviteLink, *, to: str
) -> InviteLink:
    if context.organisation is None:
        raise PermissionDeniedError
    return await email_invite(
        link,
        to=to,
        organisation_name=context.organisation.name,
        is_owner=False,
    )


async def _get_pending_invite(
    session: AsyncSession, context: AuthContext, invite_id: str
) -> TeamInvite:
    invite = await session.scalar(
        select(TeamInvite)
        .where(
            TeamInvite.id == invite_id,
            TeamInvite.organisation_id == context.organisation_id,
            TeamInvite.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if invite is None:
        raise NotFoundError
    if invite.status != InviteStatus.PENDING:
        raise InviteNotPendingError
    return invite


async def renew_invite(
    session: AsyncSession, context: AuthContext, invite_id: str
) -> InviteLink:
    invite = await _get_pending_invite(session, context, invite_id)
    await _check_can_give(session, context, [invite.role_id], invite.disabled_modules)
    link = renew(session, invite, actor=context.user)
    await session.commit()
    return await _email_team_invite(context, link, to=invite.email)


async def cancel_invite(
    session: AsyncSession, context: AuthContext, invite_id: str
) -> None:
    invite = await _get_pending_invite(session, context, invite_id)
    invite.status = InviteStatus.CANCELLED
    invite.mark_updated(context.user.id)
    record_change(
        session,
        actor=context.user,
        organisation_id=context.organisation_id,
        action=AuditAction.INVITE_CANCELLED,
        entity=invite,
        after={"email": invite.email},
    )
    await session.commit()


async def list_invites(
    session: AsyncSession,
    context: AuthContext,
    *,
    status: InviteStatus | None,
    page: PaginationParams,
) -> tuple[list[InviteRead], int]:
    now = datetime.now(UTC)
    query = (
        select(TeamInvite, OrganisationRole, AppUser.name)
        .join(OrganisationRole, OrganisationRole.id == TeamInvite.role_id)
        .outerjoin(AppUser, AppUser.id == TeamInvite.invited_by)
        .where(
            TeamInvite.organisation_id == context.organisation_id,
            TeamInvite.deleted_at.is_(None),
        )
        .order_by(TeamInvite.created_at.desc(), TeamInvite.id)
    )
    if status == InviteStatus.EXPIRED:
        query = query.where(
            TeamInvite.status == InviteStatus.PENDING, TeamInvite.expires_at <= now
        )
    elif status == InviteStatus.PENDING:
        query = query.where(
            TeamInvite.status == InviteStatus.PENDING, TeamInvite.expires_at > now
        )
    elif status is not None:
        query = query.where(TeamInvite.status == status)

    rows, total = await fetch_page(session, query, page)
    modules = await session.execute(select(AccessModule.id, AccessModule.code))
    codes = {module_id: code for module_id, code in modules}
    items = [
        InviteRead(
            id=invite.id,
            email=invite.email,
            role=RoleSummary.model_validate(role),
            disabled_modules=[codes[i] for i in invite.disabled_modules if i in codes],
            status=(
                InviteStatus.EXPIRED
                if invite.status == InviteStatus.PENDING and invite.expires_at <= now
                else InviteStatus(invite.status)
            ),
            invited_by_name=invited_by_name,
            expires_at=invite.expires_at,
            created_at=invite.created_at,
        )
        for invite, role, invited_by_name in rows
    ]
    return items, total


async def _open_invite(
    session: AsyncSession, token: str
) -> tuple[TeamInvite, Organisation, OrganisationRole]:
    """Find a usable invite and lock it, so one link cannot be used twice."""
    row = (
        await session.execute(
            select(TeamInvite, Organisation, OrganisationRole)
            .join(Organisation, Organisation.id == TeamInvite.organisation_id)
            .join(OrganisationRole, OrganisationRole.id == TeamInvite.role_id)
            .where(
                TeamInvite.token_hash == hash_token(token),
                TeamInvite.status == InviteStatus.PENDING,
                TeamInvite.deleted_at.is_(None),
                Organisation.deleted_at.is_(None),
                OrganisationRole.deleted_at.is_(None),
            )
            .with_for_update(of=[TeamInvite.id, Organisation.id], key_share=True)
        )
    ).first()
    if row is None:
        raise InviteNotValidError
    invite, organisation, role = row
    if invite.expires_at <= datetime.now(UTC):
        raise InviteExpiredError
    # An invited organisation is still waiting for its owner, who uses this invite
    if organisation.status not in (
        OrganisationStatus.ACTIVE,
        OrganisationStatus.INVITED,
    ):
        raise OrganisationUnavailableError
    return invite, organisation, role


async def _find_account(session: AsyncSession, email: str) -> AppUser | None:
    # Locked, so two invites cannot put one person in two organisations
    return await session.scalar(
        select(AppUser)
        .where(func.lower(AppUser.email) == email, AppUser.deleted_at.is_(None))
        .with_for_update()
    )


async def preview_invite(session: AsyncSession, token: str) -> InvitePreview:
    invite, organisation, role = await _open_invite(session, token)
    account = await _find_account(session, invite.email)
    return InvitePreview(
        organisation_name=organisation.name,
        email=invite.email,
        name=invite.name,
        role_name=role.name,
        is_owner=organisation.status == OrganisationStatus.INVITED,
        has_account=account is not None,
        expires_at=invite.expires_at,
    )


async def accept_invite(session: AsyncSession, data: InviteAcceptRequest) -> None:
    invite, organisation, role = await _open_invite(
        session, data.token.get_secret_value()
    )
    password = data.password.get_secret_value()
    user = await _find_account(session, invite.email)
    if user is None:
        name = data.name or invite.name
        if name is None:
            raise NameRequiredError
        try:
            user = await auth_service.add_user(
                session,
                name=name,
                email=invite.email,
                password=password,
                phone=invite.phone,
            )
        except EmailInUseError as exc:
            # The same email registered a moment ago
            raise AlreadyInOrganisationError from exc
    else:
        if user.is_platform_admin or await _belongs_to_organisation(session, user.id):
            raise AlreadyInOrganisationError
        if not user.is_active:
            raise AccountInactiveError
        # Wrong passwords count towards the same lock as login
        await auth_service.check_password(session, user, password, WrongPasswordError())
        if invite.phone and user.phone is None:
            user.phone = invite.phone
            user.mark_updated(user.id)

    is_owner = organisation.status == OrganisationStatus.INVITED
    membership = await _add_member(
        session,
        organisation_id=organisation.id,
        user_id=user.id,
        role_id=role.id,
        is_owner=is_owner,
        disabled_module_ids=invite.disabled_modules,
    )
    invite.status = InviteStatus.ACCEPTED
    invite.accepted_at = datetime.now(UTC)
    invite.accepted_user_id = user.id
    invite.mark_updated(user.id)
    if is_owner:
        change_status(session, organisation, OrganisationStatus.ACTIVE, actor=user)
        await billing_service.start_credits(session, organisation.id, actor_id=user.id)
    record_change(
        session,
        actor=user,
        organisation_id=organisation.id,
        action=AuditAction.INVITE_ACCEPTED,
        entity=membership,
        after={"email": invite.email, "role": role.name, "is_owner": is_owner},
    )
    await session.commit()


# Members


async def list_members(
    session: AsyncSession,
    organisation_id: str,
    *,
    page: PaginationParams,
    search: str | None = None,
    status: MembershipStatus | None = None,
    membership_id: str | None = None,
) -> tuple[list[MemberRead], int]:
    query = (
        select(Membership, AppUser)
        .join(AppUser, AppUser.id == Membership.user_id)
        .where(
            Membership.organisation_id == organisation_id,
            Membership.deleted_at.is_(None),
            AppUser.deleted_at.is_(None),
        )
        .order_by(func.lower(AppUser.name), Membership.id)
    )
    if search:
        query = query.where(
            or_(
                AppUser.name.icontains(search, autoescape=True),
                AppUser.email.icontains(search, autoescape=True),
            )
        )
    if status is not None:
        query = query.where(Membership.status == status)
    if membership_id is not None:
        query = query.where(Membership.id == membership_id)

    rows, total = await fetch_page(session, query, page)
    ids = [membership.id for membership, _ in rows]
    roles: dict[str, list[RoleSummary]] = defaultdict(list)
    for role_membership_id, role in await session.execute(
        select(MembershipRole.membership_id, OrganisationRole)
        .join(OrganisationRole, OrganisationRole.id == MembershipRole.role_id)
        .where(
            MembershipRole.membership_id.in_(ids),
            MembershipRole.deleted_at.is_(None),
            OrganisationRole.deleted_at.is_(None),
        )
        .order_by(OrganisationRole.name)
    ):
        roles[role_membership_id].append(RoleSummary.model_validate(role))
    disabled = await _disabled_modules(session, ids)
    items = [
        MemberRead(
            id=membership.id,
            user_id=user.id,
            name=user.name,
            email=user.email,
            status=membership.status,
            is_owner=membership.is_owner,
            roles=roles.get(membership.id, []),
            disabled_modules=list(disabled.get(membership.id, {}).values()),
            joined_at=membership.created_at,
        )
        for membership, user in rows
    ]
    return items, total


async def _read_member(
    session: AsyncSession, organisation_id: str, membership_id: str
) -> MemberRead:
    items, _ = await list_members(
        session,
        organisation_id,
        page=PaginationParams(),
        membership_id=membership_id,
    )
    if not items:
        raise NotFoundError
    return items[0]


async def _get_member(
    session: AsyncSession, context: AuthContext, membership_id: str
) -> Membership:
    """Find a member to change, and lock the row.

    The owner is refused, and so are the logged-in person and anyone who has more access.
    """
    membership = await session.scalar(
        select(Membership)
        .where(
            Membership.id == membership_id,
            Membership.organisation_id == context.organisation_id,
            Membership.deleted_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if membership is None:
        raise NotFoundError
    if membership.is_owner:
        raise OwnerProtectedError
    if membership.id == context.membership_id:
        raise OwnAccessError
    if not await _has_all_access(
        session,
        context,
        list(await _member_roles(session, membership.id)),
        list(await _member_modules(session, membership.id)),
    ):
        raise MemberHasMoreAccessError
    return membership


async def _member_roles(
    session: AsyncSession, membership_id: str
) -> dict[str, MembershipRole]:
    rows = await session.scalars(
        select(MembershipRole).where(
            MembershipRole.membership_id == membership_id,
            MembershipRole.deleted_at.is_(None),
        )
    )
    return {row.role_id: row for row in rows}


async def _member_modules(
    session: AsyncSession, membership_id: str
) -> dict[str, MembershipModule]:
    rows = await session.scalars(
        select(MembershipModule).where(
            MembershipModule.membership_id == membership_id,
            MembershipModule.deleted_at.is_(None),
        )
    )
    return {row.module_id: row for row in rows}


async def update_member_status(
    session: AsyncSession,
    context: AuthContext,
    membership_id: str,
    status: MembershipStatus,
) -> MemberRead:
    membership = await _get_member(session, context, membership_id)
    before = membership.status
    if before != status:
        if status == MembershipStatus.INACTIVE:
            await auth_service.revoke_sessions(
                session, membership.user_id, actor_id=context.user.id
            )
        membership.status = status
        membership.mark_updated(context.user.id)
        record_change(
            session,
            actor=context.user,
            organisation_id=context.organisation_id,
            action=AuditAction.MEMBER_STATUS_CHANGED,
            entity=membership,
            before={"status": before},
            after={"status": status},
        )
        await session.commit()
    return await _read_member(session, context.organisation_id, membership_id)


async def remove_member(
    session: AsyncSession, context: AuthContext, membership_id: str
) -> None:
    membership = await _get_member(session, context, membership_id)
    actor_id = context.user.id
    for role in (await _member_roles(session, membership.id)).values():
        role.mark_deleted(actor_id)
    for module in (await _member_modules(session, membership.id)).values():
        module.mark_deleted(actor_id)
    membership.mark_deleted(actor_id)
    await auth_service.revoke_sessions(session, membership.user_id, actor_id=actor_id)
    record_change(
        session,
        actor=context.user,
        organisation_id=context.organisation_id,
        action=AuditAction.MEMBER_REMOVED,
        entity=membership,
        before={"user_id": membership.user_id},
    )
    await session.commit()


async def set_member_modules(
    session: AsyncSession,
    context: AuthContext,
    membership_id: str,
    disabled_codes: Collection[str],
) -> MemberRead:
    membership = await _get_member(session, context, membership_id)
    wanted = {m.id: m.code for m in await _find_modules(session, disabled_codes)}
    current = await _member_modules(session, membership.id)
    before = (await _disabled_modules(session, [membership.id])).get(membership.id, {})

    switched_on = set(current) - set(wanted)
    if switched_on:
        # Everything except the modules being switched on now is left out of the check
        role_ids = list(await _member_roles(session, membership.id))
        access = await _role_access(session, role_ids)
        unaffected = {module_id for _, module_id, _ in access} - switched_on
        await _check_can_give(session, context, role_ids, unaffected)
    for module_id in switched_on:
        current[module_id].mark_deleted(context.user.id)
    for module_id in set(wanted) - set(current):
        _disable_module(session, membership, module_id, actor_id=context.user.id)
    record_change(
        session,
        actor=context.user,
        organisation_id=context.organisation_id,
        action=AuditAction.MEMBER_MODULES_CHANGED,
        entity=membership,
        before={"disabled_modules": sorted(before.values())},
        after={"disabled_modules": sorted(wanted.values())},
    )
    await session.commit()
    return await _read_member(session, context.organisation_id, membership_id)


async def set_member_roles(
    session: AsyncSession,
    context: AuthContext,
    membership_id: str,
    role_ids: Collection[str],
) -> MemberRead:
    membership = await _get_member(session, context, membership_id)
    roles = await _find_roles(session, context.organisation_id, role_ids)
    wanted = {role.id for role in roles}
    current = await _member_roles(session, membership.id)
    added = wanted - set(current)
    if added:
        disabled = await _member_modules(session, membership.id)
        await _check_can_give(session, context, added, list(disabled))
    for role_id in set(current) - wanted:
        current[role_id].mark_deleted(context.user.id)
    for role_id in added:
        row = MembershipRole(
            organisation_id=context.organisation_id,
            membership_id=membership.id,
            role_id=role_id,
            assigned_by_membership_id=context.membership_id,
        )
        row.mark_created(context.user.id)
        session.add(row)
    record_change(
        session,
        actor=context.user,
        organisation_id=context.organisation_id,
        action=AuditAction.MEMBER_ROLES_CHANGED,
        entity=membership,
        before={"role_ids": sorted(current)},
        after={"role_ids": sorted(wanted)},
    )
    await session.commit()
    return await _read_member(session, context.organisation_id, membership_id)


# Roles


async def list_roles(
    session: AsyncSession,
    context: AuthContext,
    *,
    page: PaginationParams,
    role_id: str | None = None,
) -> tuple[list[RoleRead], int]:
    query = (
        select(OrganisationRole)
        .where(
            OrganisationRole.organisation_id == context.organisation_id,
            OrganisationRole.deleted_at.is_(None),
        )
        .order_by(OrganisationRole.is_system.desc(), func.lower(OrganisationRole.name))
    )
    if role_id is not None:
        query = query.where(OrganisationRole.id == role_id)
    rows, total = await fetch_page(session, query, page)
    ids = [role.id for (role,) in rows]
    permissions: dict[str, list[str]] = defaultdict(list)
    for permission_role_id, _, code in await _role_access(session, ids):
        permissions[permission_role_id].append(code)
    counts = await session.execute(
        select(MembershipRole.role_id, func.count())
        .where(MembershipRole.role_id.in_(ids), MembershipRole.deleted_at.is_(None))
        .group_by(MembershipRole.role_id)
    )
    member_counts = {counted_role_id: count for counted_role_id, count in counts}
    items = [
        RoleRead(
            id=role.id,
            code=role.code,
            name=role.name,
            description=role.description,
            is_system=role.is_system,
            permissions=permissions.get(role.id, []),
            member_count=member_counts.get(role.id, 0),
        )
        for (role,) in rows
    ]
    return items, total


async def _read_role(
    session: AsyncSession, context: AuthContext, role_id: str
) -> RoleRead:
    items, _ = await list_roles(
        session, context, page=PaginationParams(), role_id=role_id
    )
    if not items:
        raise NotFoundError
    return items[0]


async def get_access_options(
    session: AsyncSession, context: AuthContext
) -> AccessOptions:
    modules = [
        module
        for module, enabled in await list_modules(session, context.organisation_id)
        if enabled
    ]
    permissions = await session.scalars(
        select(Permission)
        .where(
            Permission.module_id.in_([module.id for module in modules]),
            Permission.deleted_at.is_(None),
        )
        .order_by(Permission.code)
    )
    options: dict[str, list[PermissionOption]] = defaultdict(list)
    for permission in permissions:
        options[permission.module_id].append(
            PermissionOption(
                code=permission.code,
                description=permission.description,
                can_give=_can_give_permissions(context, [permission.code]),
            )
        )
    return AccessOptions(
        modules=[
            ModuleOption(
                code=module.code,
                name=module.name,
                permissions=options.get(module.id, []),
            )
            for module in modules
        ]
    )


async def _find_permissions(
    session: AsyncSession, codes: Collection[str]
) -> dict[str, Permission]:
    permissions = await session.scalars(
        select(Permission).where(
            Permission.code.in_(set(codes)), Permission.deleted_at.is_(None)
        )
    )
    found = {permission.code: permission for permission in permissions}
    if len(found) != len(set(codes)):
        raise UnknownPermissionError
    return found


async def create_role(
    session: AsyncSession, context: AuthContext, data: RoleCreate
) -> RoleRead:
    permissions = await _find_permissions(session, data.permissions)
    if not _can_give_permissions(context, permissions):
        raise AccessNotHeldError
    role = OrganisationRole(
        id=generate_id(),
        organisation_id=context.organisation_id,
        name=data.name,
        description=data.description,
    )
    role.mark_created(context.user.id)
    session.add(role)
    await _flush_role(session)
    _add_role_permissions(
        session,
        role,
        permissions.values(),
        actor_id=context.user.id,
        membership_id=context.membership_id,
    )
    record_change(
        session,
        actor=context.user,
        organisation_id=context.organisation_id,
        action=AuditAction.ROLE_CREATED,
        entity=role,
        after={"name": data.name, "permissions": sorted(permissions)},
    )
    await session.commit()
    return await _read_role(session, context, role.id)


async def _flush_role(session: AsyncSession) -> None:
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise RoleNameInUseError from exc


async def _get_role(
    session: AsyncSession, context: AuthContext, role_id: str
) -> OrganisationRole:
    # populate_existing: the person may have this role, already read before the lock
    role = await session.scalar(
        select(OrganisationRole)
        .where(
            OrganisationRole.id == role_id,
            OrganisationRole.organisation_id == context.organisation_id,
            OrganisationRole.deleted_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if role is None:
        raise NotFoundError
    return role


async def _check_role_access(
    session: AsyncSession, context: AuthContext, role: OrganisationRole
) -> None:
    """As with members: nobody changes what is above their own access."""
    if not await _has_all_access(session, context, [role.id], []):
        raise RoleHasMoreAccessError


async def update_role(
    session: AsyncSession, context: AuthContext, role_id: str, data: RoleUpdate
) -> RoleRead:
    role = await _get_role(session, context, role_id)
    changes = data.model_dump(exclude_unset=True)
    if changes:
        before = {name: getattr(role, name) for name in changes}
        for name, value in changes.items():
            setattr(role, name, value)
        role.mark_updated(context.user.id)
        await _flush_role(session)
        record_change(
            session,
            actor=context.user,
            organisation_id=context.organisation_id,
            action=AuditAction.ROLE_UPDATED,
            entity=role,
            before=before,
            after=changes,
        )
        await session.commit()
    return await _read_role(session, context, role_id)


async def _role_permission_rows(
    session: AsyncSession, role_id: str
) -> dict[str, RolePermission]:
    rows = await session.execute(
        select(Permission.code, RolePermission)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(RolePermission.role_id == role_id, RolePermission.deleted_at.is_(None))
    )
    return {code: row for code, row in rows}


async def set_role_permissions(
    session: AsyncSession, context: AuthContext, role_id: str, codes: Collection[str]
) -> RoleRead:
    role = await _get_role(session, context, role_id)
    # The owner's access does not come from a role, so this never changes their own
    if not context.is_owner and role.id in {own.id for own in context.roles}:
        raise OwnRoleError
    await _check_role_access(session, context, role)
    wanted = await _find_permissions(session, codes)
    current = await _role_permission_rows(session, role.id)
    added = set(wanted) - set(current)
    if not _can_give_permissions(context, added):
        raise AccessNotHeldError
    for code in set(current) - set(wanted):
        current[code].mark_deleted(context.user.id)
    _add_role_permissions(
        session,
        role,
        [wanted[code] for code in added],
        actor_id=context.user.id,
        membership_id=context.membership_id,
    )
    record_change(
        session,
        actor=context.user,
        organisation_id=context.organisation_id,
        action=AuditAction.ROLE_PERMISSIONS_CHANGED,
        entity=role,
        before={"permissions": sorted(current)},
        after={"permissions": sorted(wanted)},
    )
    await session.commit()
    return await _read_role(session, context, role_id)


async def delete_role(
    session: AsyncSession, context: AuthContext, role_id: str
) -> None:
    role = await _get_role(session, context, role_id)
    await _check_role_access(session, context, role)
    # The owner keeps full access without it, so only other people keep a role in use
    owner_id = await session.scalar(
        select(Membership.id).where(
            Membership.organisation_id == context.organisation_id,
            Membership.is_owner,
            Membership.deleted_at.is_(None),
        )
    )
    in_use = await session.scalar(
        select(
            or_(
                exists().where(
                    MembershipRole.role_id == role.id,
                    MembershipRole.membership_id != owner_id,
                    MembershipRole.deleted_at.is_(None),
                ),
                # An expired invite counts too, because it can be renewed
                exists().where(
                    TeamInvite.role_id == role.id,
                    TeamInvite.status == InviteStatus.PENDING,
                    TeamInvite.deleted_at.is_(None),
                ),
            )
        )
    )
    if in_use:
        raise RoleInUseError
    if owner_id is not None:
        owner_role = (await _member_roles(session, owner_id)).get(role.id)
        if owner_role is not None:
            owner_role.mark_deleted(context.user.id)
    for row in (await _role_permission_rows(session, role.id)).values():
        row.mark_deleted(context.user.id)
    role.mark_deleted(context.user.id)
    record_change(
        session,
        actor=context.user,
        organisation_id=context.organisation_id,
        action=AuditAction.ROLE_DELETED,
        entity=role,
        before={"name": role.name},
    )
    await session.commit()


# Organisation


async def get_organisation(
    session: AsyncSession, context: AuthContext
) -> OrganisationRead:
    organisation, settings = await _load_organisation(session, context, lock=False)
    plan = await billing_service.get_plan(session, organisation.id)
    return _organisation_read(organisation, settings, plan)


def _organisation_read(
    organisation: Organisation,
    settings: OrganisationSettings,
    plan: PlanRead | None,
) -> OrganisationRead:
    return OrganisationRead(
        id=organisation.id,
        name=organisation.name,
        slug=organisation.slug,
        industry=organisation.industry,
        website=organisation.website,
        phone=organisation.phone,
        email=organisation.email,
        plan=plan,
        brand_colour=organisation.brand_colour,
        timezone=settings.timezone,
        locale=settings.locale,
        recording_retention_days=settings.recording_retention_days
        or recording_settings.RECORDING_RETENTION_DAYS,
    )


async def _load_organisation(
    session: AsyncSession, context: AuthContext, *, lock: bool
) -> tuple[Organisation, OrganisationSettings]:
    query = (
        select(Organisation, OrganisationSettings)
        .join(
            OrganisationSettings,
            OrganisationSettings.organisation_id == Organisation.id,
        )
        .where(
            Organisation.id == context.organisation_id,
            Organisation.deleted_at.is_(None),
            OrganisationSettings.deleted_at.is_(None),
        )
    )
    if lock:
        query = query.with_for_update(key_share=True).execution_options(
            populate_existing=True
        )
    row = (await session.execute(query)).first()
    if row is None:
        raise NotFoundError
    organisation, settings = row
    return organisation, settings


async def update_organisation(
    session: AsyncSession, context: AuthContext, data: OrganisationUpdate
) -> OrganisationRead:
    organisation, settings = await _load_organisation(session, context, lock=True)
    plan = await billing_service.get_plan(session, organisation.id)
    changes = data.model_dump(exclude_unset=True)
    if changes:
        before = _organisation_read(organisation, settings, plan).model_dump(
            include=set(changes)
        )
        for name, value in changes.items():
            if name in ("timezone", "locale", "recording_retention_days"):
                setattr(settings, name, value)
                settings.updated_by_membership_id = context.membership_id
                settings.mark_updated(context.user.id)
            else:
                setattr(organisation, name, value)
                organisation.mark_updated(context.user.id)
        record_change(
            session,
            actor=context.user,
            organisation_id=context.organisation_id,
            action=AuditAction.ORGANISATION_UPDATED,
            entity=organisation,
            before=before,
            after=changes,
        )
        await session.commit()
    return _organisation_read(organisation, settings, plan)


async def transfer_ownership(
    session: AsyncSession,
    organisation_id: str,
    new_owner_id: str,
    *,
    actor: AppUser,
) -> None:
    """Make another active member the owner. Only for a platform admin.

    The old owner keeps their roles, which is normally the organisation admin role.
    """
    rows = await session.scalars(
        select(Membership)
        .where(
            Membership.organisation_id == organisation_id,
            Membership.deleted_at.is_(None),
            or_(Membership.is_owner, Membership.id == new_owner_id),
        )
        .order_by(Membership.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    members = {member.id: member for member in rows}
    new_owner = members.get(new_owner_id)
    old_owner = next((m for m in members.values() if m.is_owner), None)
    if new_owner is None:
        raise NotFoundError
    new_user = await session.get(AppUser, new_owner.user_id)
    if (
        new_owner.is_owner
        or new_owner.status != MembershipStatus.ACTIVE
        or new_user is None
        or not new_user.is_active
    ):
        raise NewOwnerError

    if old_owner is not None:
        old_owner.is_owner = False
        old_owner.mark_updated(actor.id)
        # Saved first, because the database allows only one owner at any moment
        await session.flush()
    new_owner.is_owner = True
    new_owner.mark_updated(actor.id)

    # Owners have full access anyway. The role is what they keep if ownership moves on
    admin_role = await _find_admin_role(session, organisation_id)
    if admin_role is not None and admin_role.id not in await _member_roles(
        session, new_owner.id
    ):
        role = MembershipRole(
            organisation_id=organisation_id,
            membership_id=new_owner.id,
            role_id=admin_role.id,
        )
        role.mark_created(actor.id)
        session.add(role)
    for module in (await _member_modules(session, new_owner.id)).values():
        module.mark_deleted(actor.id)
    record_change(
        session,
        actor=actor,
        organisation_id=organisation_id,
        action=AuditAction.OWNERSHIP_TRANSFERRED,
        entity=new_owner,
        before={"owner_membership_id": old_owner.id if old_owner else None},
        after={"owner_membership_id": new_owner.id},
    )
    await session.commit()
