import logging
import secrets
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.constants import (
    LOCK_DURATION,
    MAX_FAILED_LOGINS,
    REFRESH_REUSE_ALLOWANCE,
    RESET_INTERVAL,
    RESET_LIFETIME,
    RESET_LINK_PATH,
    AuditAction,
    LoginPortal,
    OneTimeTokenKind,
    TokenType,
)
from src.auth.exceptions import (
    AccountInactiveError,
    AccountLockedError,
    AdminLoginNeededError,
    EmailInUseError,
    InvalidCredentialsError,
    NoOrganisationError,
    OrganisationLoginNeededError,
    OrganisationUnavailableError,
    PasswordReusedError,
    ResetNotValidError,
    SessionEndedError,
    WrongCurrentPasswordError,
)
from src.auth.models import AppUser, OneTimeToken, UserSession
from src.auth.schemas import PlatformAdminCreate
from src.auth.utils import (
    SessionTokens,
    access_expiry,
    build_link,
    create_link_token,
    create_token,
    hash_password,
    hash_token,
    read_token,
    verify_password,
)
from src.config import settings
from src.database import async_session_factory
from src.email import service as email_service
from src.exceptions import AppError, PermissionDeniedError, UnauthorizedError
from src.models import generate_id
from src.organisations.constants import MembershipStatus, OrganisationStatus
from src.organisations.models import (
    AccessModule,
    Membership,
    MembershipModule,
    MembershipRole,
    Organisation,
    OrganisationModule,
    OrganisationRole,
    Permission,
    RolePermission,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CurrentSession:
    """A valid login. Says nothing yet about what the person may do."""

    user: AppUser
    session_id: str


@dataclass(frozen=True)
class AuthContext:
    """A verified, active person and their access, read from the database per request."""

    user: AppUser
    organisation: Organisation | None = None
    membership: Membership | None = None
    roles: list[OrganisationRole] = field(default_factory=list)
    modules: list[AccessModule] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)

    @property
    def is_owner(self) -> bool:
        return self.membership is not None and self.membership.is_owner

    # A platform admin has no organisation, so organisation APIs refuse them here
    @property
    def organisation_id(self) -> str:
        if self.organisation is None:
            raise PermissionDeniedError
        return self.organisation.id

    @property
    def membership_id(self) -> str:
        if self.membership is None:
            raise PermissionDeniedError
        return self.membership.id


# Logging in


async def login(
    session: AsyncSession, email: str, password: str, portal: LoginPortal | None
) -> tuple[AuthContext, SessionTokens]:
    # Locked, so parallel guesses are counted one by one
    user = await session.scalar(
        select(AppUser)
        .where(func.lower(AppUser.email) == email, AppUser.deleted_at.is_(None))
        .with_for_update()
    )
    if user is None:
        # Takes as long as a real check, so timing does not reveal which emails exist
        await hash_password(password)
        raise InvalidCredentialsError
    await check_password(session, user, password, InvalidCredentialsError())
    try:
        # Only after the password, so nobody can find out which emails are admins
        _check_portal(user, portal)
        context = await load_context(session, user)
    except AppError:
        # The password was right, so the reset count is saved although access is refused
        await session.commit()
        raise
    # No commit before this: the lock makes a password change wait for the new session,
    # so that it can log this session out too
    tokens = _start_session(session, user)
    audit_service.record_event(
        session,
        action=AuditAction.LOGIN,
        entity_type=AppUser.__tablename__,
        entity_id=user.id,
        organisation_id=context.organisation.id if context.organisation else None,
        actor_id=user.id,
        actor_label=user.name,
    )
    await session.commit()
    return context, tokens


def _check_portal(user: AppUser, portal: LoginPortal | None) -> None:
    if portal == LoginPortal.ORGANISATION and user.is_platform_admin:
        raise AdminLoginNeededError
    if portal == LoginPortal.PLATFORM and not user.is_platform_admin:
        raise OrganisationLoginNeededError


async def check_password(
    session: AsyncSession, user: AppUser, password: str, wrong_password: AppError
) -> None:
    """Check a password and count wrong ones. The caller must hold a lock on the user."""
    now = datetime.now(UTC)
    if user.locked_until is not None and user.locked_until > now:
        raise AccountLockedError

    if await verify_password(password, user.password_hash):
        if user.failed_login_count or user.locked_until:
            user.failed_login_count = 0
            user.locked_until = None
            user.mark_updated(user.id)
        return

    error = wrong_password
    user.failed_login_count += 1
    if user.failed_login_count >= MAX_FAILED_LOGINS:
        user.failed_login_count = 0
        user.locked_until = now + LOCK_DURATION
        error = AccountLockedError()
    user.mark_updated(None)
    await session.commit()
    raise error


def _start_session(session: AsyncSession, user: AppUser) -> SessionTokens:
    session_id = generate_id()
    expires_at = datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    refresh_token = create_token(
        TokenType.REFRESH,
        user_id=user.id,
        session_id=session_id,
        token_id=generate_id(),
        expires_at=expires_at,
    )
    user_session = UserSession(
        id=session_id,
        user_id=user.id,
        token_hash=hash_token(refresh_token),
        expires_at=expires_at,
    )
    user_session.mark_created(user.id)
    session.add(user_session)
    return _build_tokens(user_session, refresh_token)


def _next_refresh_token(user_session: UserSession, old_token_hash: str) -> str:
    """Build the token that replaces an old one. The same old token gives the same result.

    So a second tab, or a browser that lost our first answer, gets the token we saved.
    Nobody else can build it, because it is signed with our secret key.
    """
    return create_token(
        TokenType.REFRESH,
        user_id=user_session.user_id,
        session_id=user_session.id,
        token_id=old_token_hash,
        expires_at=user_session.expires_at,
    )


def _build_tokens(user_session: UserSession, refresh_token: str) -> SessionTokens:
    access_expires_at = access_expiry(user_session.expires_at)
    return SessionTokens(
        access_token=create_token(
            TokenType.ACCESS,
            user_id=user_session.user_id,
            session_id=user_session.id,
            token_id=generate_id(),
            expires_at=access_expires_at,
        ),
        access_expires_at=access_expires_at,
        refresh_token=refresh_token,
        session_expires_at=user_session.expires_at,
    )


# Sessions


async def refresh(session: AsyncSession, token: str | None) -> SessionTokens:
    claims = read_token(token, TokenType.REFRESH)
    if token is None or claims is None:
        raise SessionEndedError
    # Locked, so two tabs cannot both replace the token
    user_session = await session.scalar(
        select(UserSession)
        .where(
            UserSession.id == claims["sid"],
            UserSession.revoked_at.is_(None),
            UserSession.deleted_at.is_(None),
            UserSession.expires_at > datetime.now(UTC),
        )
        .with_for_update()
    )
    if user_session is None:
        raise SessionEndedError

    now = datetime.now(UTC)
    token_hash = hash_token(token)

    if secrets.compare_digest(token_hash, user_session.token_hash):
        new_token = _next_refresh_token(user_session, token_hash)
        user_session.previous_token_hash = user_session.token_hash
        user_session.token_hash = hash_token(new_token)
        user_session.rotated_at = now
        user_session.mark_updated(user_session.user_id)
        await session.commit()
        return _build_tokens(user_session, new_token)

    if (
        token_hash == user_session.previous_token_hash
        and user_session.rotated_at is not None
        and now - user_session.rotated_at <= REFRESH_REUSE_ALLOWANCE
    ):
        return _build_tokens(
            user_session, _next_refresh_token(user_session, token_hash)
        )

    # We signed this token, but it was replaced earlier: someone may have copied it
    user_session.revoked_at = now
    user_session.mark_updated(None)
    await session.commit()
    logger.warning("Old refresh token reused; session %s cancelled", user_session.id)
    raise SessionEndedError


async def get_current_session(
    session: AsyncSession, token: str | None
) -> CurrentSession:
    claims = read_token(token, TokenType.ACCESS)
    if claims is None:
        raise UnauthorizedError
    user = await session.scalar(
        select(AppUser)
        .join(UserSession, UserSession.user_id == AppUser.id)
        .where(
            UserSession.id == claims["sid"],
            UserSession.user_id == claims["sub"],
            UserSession.revoked_at.is_(None),
            UserSession.deleted_at.is_(None),
            UserSession.expires_at > datetime.now(UTC),
            AppUser.deleted_at.is_(None),
        )
    )
    if user is None:
        raise UnauthorizedError
    return CurrentSession(user=user, session_id=claims["sid"])


async def revoke_sessions(
    session: AsyncSession,
    user_id: str,
    *,
    actor_id: str | None,
    only_session_id: str | None = None,
    except_session_id: str | None = None,
) -> None:
    """Log a person out. The caller commits, so it happens together with its cause."""
    now = datetime.now(UTC)
    query = update(UserSession).where(
        UserSession.user_id == user_id,
        UserSession.revoked_at.is_(None),
        UserSession.deleted_at.is_(None),
    )
    if only_session_id is not None:
        query = query.where(UserSession.id == only_session_id)
    if except_session_id is not None:
        query = query.where(UserSession.id != except_session_id)
    await session.execute(
        query.values(revoked_at=now, updated_at=now, updated_by=actor_id)
    )


async def revoke_organisation_sessions(
    session: AsyncSession, organisation_id: str, *, actor_id: str
) -> None:
    """Log out everyone in an organisation. The caller commits."""
    now = datetime.now(UTC)
    members = select(Membership.user_id).where(
        Membership.organisation_id == organisation_id, Membership.deleted_at.is_(None)
    )
    await session.execute(
        update(UserSession)
        .where(
            UserSession.user_id.in_(members),
            UserSession.revoked_at.is_(None),
            UserSession.deleted_at.is_(None),
        )
        .values(revoked_at=now, updated_at=now, updated_by=actor_id)
        .execution_options(synchronize_session=False)
    )


async def logout(session: AsyncSession, current: CurrentSession) -> None:
    await revoke_sessions(
        session,
        current.user.id,
        actor_id=current.user.id,
        only_session_id=current.session_id,
    )
    await session.commit()


async def logout_all(session: AsyncSession, current: CurrentSession) -> None:
    await revoke_sessions(session, current.user.id, actor_id=current.user.id)
    await session.commit()


async def _lock_own_account(session: AsyncSession, context: AuthContext) -> AppUser:
    # populate_existing: the user was already read in this request, before the lock
    user = await session.scalar(
        select(AppUser)
        .where(AppUser.id == context.user.id, AppUser.deleted_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if user is None:
        raise UnauthorizedError
    return user


async def update_profile(
    session: AsyncSession, context: AuthContext, name: str
) -> None:
    """Change the person's own name. `context.user` is the same object, so it changes too."""
    user = await _lock_own_account(session, context)
    before = user.name
    if name == before:
        return
    user.name = name
    user.mark_updated(user.id)
    audit_service.record_event(
        session,
        action=AuditAction.PROFILE_UPDATED,
        entity_type=AppUser.__tablename__,
        entity_id=user.id,
        organisation_id=context.organisation.id if context.organisation else None,
        actor_id=user.id,
        actor_label=before,
        before={"name": before},
        after={"name": name},
    )
    await session.commit()


async def change_password(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    *,
    current_password: str,
    new_password: str,
) -> None:
    user = await _lock_own_account(session, context)
    await check_password(session, user, current_password, WrongCurrentPasswordError())
    if new_password == current_password:
        raise PasswordReusedError

    user.password_hash = await hash_password(new_password)
    user.mark_updated(user.id)
    await revoke_sessions(
        session, user.id, actor_id=user.id, except_session_id=session_id
    )
    audit_service.record_event(
        session,
        action=AuditAction.PASSWORD_CHANGED,
        entity_type=AppUser.__tablename__,
        entity_id=user.id,
        organisation_id=context.organisation.id if context.organisation else None,
        actor_id=user.id,
        actor_label=user.name,
    )
    await session.commit()


# Forgotten password


async def send_password_reset(email: str) -> None:
    """Email a reset link if the account exists. Runs after the reply was sent.

    It opens its own session, because the request's session is closed by then.
    """
    try:
        async with async_session_factory() as session:
            token = await _create_reset_token(session, email)
        # The session is closed first, so no connection waits for the email service
        if token is not None:
            await email_service.send_password_reset(
                to=email, link=build_link(RESET_LINK_PATH, token)
            )
    except Exception as exc:
        # Nobody is waiting for an answer. Only the type: the text may hold personal data
        logger.error("Password reset email failed: %s", type(exc).__name__)


async def send_reset_to(session: AsyncSession, email: str) -> bool:
    """For a platform admin, who needs to know if the email went out. Commits."""
    token = await _create_reset_token(session, email)
    if token is None:
        return False
    return await email_service.send_password_reset(
        to=email, link=build_link(RESET_LINK_PATH, token)
    )


async def close_reset_links(
    session: AsyncSession, user_id: str, *, actor_id: str | None
) -> None:
    """Make password reset links that were already sent stop working. The caller commits."""
    open_tokens = await session.scalars(
        select(OneTimeToken).where(
            OneTimeToken.user_id == user_id,
            OneTimeToken.kind == OneTimeTokenKind.PASSWORD_RESET,
            OneTimeToken.used_at.is_(None),
            OneTimeToken.deleted_at.is_(None),
        )
    )
    for token in open_tokens:
        token.mark_deleted(actor_id)


async def _create_reset_token(session: AsyncSession, email: str) -> str | None:
    # Locked, so requests at the same moment cannot send more than one email
    user = await session.scalar(
        select(AppUser)
        .where(func.lower(AppUser.email) == email, AppUser.deleted_at.is_(None))
        .with_for_update()
    )
    if user is None:
        return None
    # Replaced and used links count too, so deleted rows are not left out
    recent = await session.scalar(
        select(OneTimeToken.id)
        .where(
            OneTimeToken.user_id == user.id,
            OneTimeToken.kind == OneTimeTokenKind.PASSWORD_RESET,
            OneTimeToken.created_at > datetime.now(UTC) - RESET_INTERVAL,
        )
        .limit(1)
    )
    if recent is not None:
        return None

    await close_reset_links(session, user.id, actor_id=None)
    token = create_link_token()
    # No actor: anyone can ask for a reset, so it may not be the account's owner
    row = OneTimeToken(
        user_id=user.id,
        kind=OneTimeTokenKind.PASSWORD_RESET,
        token_hash=hash_token(token),
        expires_at=datetime.now(UTC) + RESET_LIFETIME,
    )
    row.mark_created(None)
    session.add(row)
    await session.commit()
    return token


async def reset_password(session: AsyncSession, token: str, new_password: str) -> None:
    token_hash = hash_token(token)
    # The user is locked before the token, in the same order as when a link is created
    user = await session.scalar(
        select(AppUser)
        .where(
            AppUser.id.in_(
                select(OneTimeToken.user_id).where(
                    OneTimeToken.token_hash == token_hash
                )
            ),
            AppUser.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if user is None:
        raise ResetNotValidError
    row = await session.scalar(
        select(OneTimeToken)
        .where(
            OneTimeToken.token_hash == token_hash,
            OneTimeToken.kind == OneTimeTokenKind.PASSWORD_RESET,
            OneTimeToken.used_at.is_(None),
            OneTimeToken.deleted_at.is_(None),
            OneTimeToken.expires_at > datetime.now(UTC),
        )
        .with_for_update()
    )
    if row is None:
        raise ResetNotValidError
    # Checked before the link is marked as used, so the person can try another password
    if await verify_password(new_password, user.password_hash):
        raise PasswordReusedError

    row.used_at = datetime.now(UTC)
    row.mark_updated(user.id)
    # Only the password and the lock change: an inactive account stays inactive
    user.password_hash = await hash_password(new_password)
    user.failed_login_count = 0
    user.locked_until = None
    user.mark_updated(user.id)
    await revoke_sessions(session, user.id, actor_id=user.id)
    organisation_id = await session.scalar(
        select(Membership.organisation_id)
        .where(Membership.user_id == user.id, Membership.deleted_at.is_(None))
        .order_by(Membership.created_at)
        .limit(1)
    )
    audit_service.record_event(
        session,
        action=AuditAction.PASSWORD_RESET,
        entity_type=AppUser.__tablename__,
        entity_id=user.id,
        organisation_id=organisation_id,
        actor_id=user.id,
        actor_label=user.name,
    )
    await session.commit()


# Access


async def load_context(session: AsyncSession, user: AppUser) -> AuthContext:
    """Check that the person may use Verviq now, and read what they can do."""
    if not user.is_active:
        raise AccountInactiveError
    if user.is_platform_admin:
        return AuthContext(user=user)

    row = (
        await session.execute(
            select(Membership, Organisation)
            .join(Organisation, Organisation.id == Membership.organisation_id)
            .where(
                Membership.user_id == user.id,
                Membership.deleted_at.is_(None),
                Organisation.deleted_at.is_(None),
            )
            # A person belongs to one organisation for now
            .order_by(Membership.created_at)
            .limit(1)
        )
    ).first()
    if row is None:
        raise NoOrganisationError
    membership, organisation = row
    if organisation.status != OrganisationStatus.ACTIVE:
        raise OrganisationUnavailableError
    if membership.status != MembershipStatus.ACTIVE:
        raise AccountInactiveError

    modules, permissions = await _load_access(session, membership)
    return AuthContext(
        user=user,
        organisation=organisation,
        membership=membership,
        roles=await _load_roles(session, membership),
        modules=modules,
        permissions=permissions,
    )


async def _load_roles(
    session: AsyncSession, membership: Membership
) -> list[OrganisationRole]:
    roles = await session.scalars(
        select(OrganisationRole)
        .join(MembershipRole, MembershipRole.role_id == OrganisationRole.id)
        .where(
            MembershipRole.membership_id == membership.id,
            OrganisationRole.organisation_id == membership.organisation_id,
            MembershipRole.deleted_at.is_(None),
            OrganisationRole.deleted_at.is_(None),
        )
        .order_by(OrganisationRole.name)
    )
    return list(roles)


async def _load_access(
    session: AsyncSession, membership: Membership
) -> tuple[list[AccessModule], list[str]]:
    """What the person can do, without modules that are off for the organisation.

    The owner can do everything, whatever their roles say. Others get what their roles
    allow, without the modules that are off for them.
    """
    query = (
        select(AccessModule, Permission.code)
        .join(Permission, Permission.module_id == AccessModule.id)
        .outerjoin(
            OrganisationModule,
            and_(
                OrganisationModule.module_id == AccessModule.id,
                OrganisationModule.organisation_id == membership.organisation_id,
                OrganisationModule.deleted_at.is_(None),
            ),
        )
        .where(
            Permission.deleted_at.is_(None),
            AccessModule.deleted_at.is_(None),
            # Core modules are always on for the organisation
            or_(AccessModule.is_core, OrganisationModule.is_enabled.is_(True)),
        )
        .order_by(AccessModule.position, Permission.code)
    )
    if not membership.is_owner:
        allowed = (
            select(RolePermission.permission_id)
            .join(OrganisationRole, OrganisationRole.id == RolePermission.role_id)
            .join(MembershipRole, MembershipRole.role_id == OrganisationRole.id)
            .where(
                MembershipRole.membership_id == membership.id,
                OrganisationRole.organisation_id == membership.organisation_id,
                MembershipRole.deleted_at.is_(None),
                OrganisationRole.deleted_at.is_(None),
                RolePermission.deleted_at.is_(None),
            )
        )
        switched_off = select(MembershipModule.module_id).where(
            MembershipModule.membership_id == membership.id,
            MembershipModule.is_enabled.is_(False),
            MembershipModule.deleted_at.is_(None),
        )
        query = query.where(
            Permission.id.in_(allowed), AccessModule.id.not_in(switched_off)
        )
    modules: dict[str, AccessModule] = {}
    permissions: list[str] = []
    for module, permission in await session.execute(query):
        modules[module.id] = module
        permissions.append(permission)
    return list(modules.values()), permissions


# Accounts


async def add_user(
    session: AsyncSession,
    *,
    name: str,
    email: str,
    password: str,
    phone: str | None = None,
    is_platform_admin: bool = False,
) -> AppUser:
    """Add an account to the caller's transaction. An email in use is refused."""
    user = AppUser(
        id=generate_id(),
        name=name,
        email=email,
        phone=phone,
        password_hash=await hash_password(password),
        is_platform_admin=is_platform_admin,
    )
    # People create their own account; a platform admin is created by a command
    user.mark_created(None if is_platform_admin else user.id)
    session.add(user)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise EmailInUseError from exc
    return user


async def create_platform_admin(
    session: AsyncSession, data: PlatformAdminCreate
) -> AppUser:
    """Called only by scripts/create_platform_admin.py. No API may set this flag."""
    user = await add_user(
        session,
        name=data.name,
        email=data.email,
        password=data.password.get_secret_value(),
        is_platform_admin=True,
    )
    audit_service.record_event(
        session,
        action=AuditAction.PLATFORM_ADMIN_CREATED,
        entity_type=AppUser.__tablename__,
        entity_id=user.id,
        organisation_id=None,
    )
    await session.commit()
    return user
