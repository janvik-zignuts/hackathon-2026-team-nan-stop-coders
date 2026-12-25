from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import service
from src.auth.constants import ACCESS_COOKIE
from src.auth.exceptions import OriginNotAllowedError
from src.auth.service import AuthContext, CurrentSession
from src.config import settings
from src.database import get_db
from src.exceptions import PermissionDeniedError

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
ALLOWED_ORIGINS = {
    origin.rstrip("/") for origin in (settings.FRONTEND_URL, *settings.CORS_ORIGINS)
}

access_cookie = APIKeyCookie(
    name=ACCESS_COOKIE,
    auto_error=False,
    description="Set by `POST /auth/login` and replaced by `POST /auth/refresh`",
)

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def verify_origin(request: Request) -> None:
    """Accept writes only from our frontend, because browsers send cookies by themselves."""
    if request.method in SAFE_METHODS:
        return
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise OriginNotAllowedError


async def get_current_session(
    session: DbSession, token: Annotated[str | None, Depends(access_cookie)]
) -> CurrentSession:
    return await service.get_current_session(session, token)


LoggedIn = Annotated[CurrentSession, Depends(get_current_session)]


async def get_context(session: DbSession, current: LoggedIn) -> AuthContext:
    return await service.load_context(session, current.user)


# Any active person, whatever their role
ActiveUser = Annotated[AuthContext, Depends(get_context)]


def require_permission(permission: str) -> Callable[..., Awaitable[AuthContext]]:
    """Allow only people with this permission, such as `team.read`.

    Use it as `Annotated[AuthContext, Depends(require_permission("team.read"))]`.
    The query must still filter by `context.organisation.id`.
    """

    async def check(context: ActiveUser) -> AuthContext:
        if permission not in context.permissions:
            raise PermissionDeniedError
        return context

    return check


def require_any_permission(
    *permissions: str,
) -> Callable[..., Awaitable[AuthContext]]:
    """Allow people with at least one of these permissions.

    Use it when an endpoint also serves people who only see what they are assigned to.
    The service then decides which records they can open.
    """

    async def check(context: ActiveUser) -> AuthContext:
        if not any(permission in context.permissions for permission in permissions):
            raise PermissionDeniedError
        return context

    return check


async def require_owner(context: ActiveUser) -> AuthContext:
    if not context.is_owner:
        raise PermissionDeniedError
    return context


Owner = Annotated[AuthContext, Depends(require_owner)]


async def require_platform_admin(context: ActiveUser) -> AuthContext:
    if not context.user.is_platform_admin:
        raise PermissionDeniedError
    return context


PlatformAdmin = Annotated[AuthContext, Depends(require_platform_admin)]
