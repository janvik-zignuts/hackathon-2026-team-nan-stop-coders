import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Response
from fastapi.concurrency import run_in_threadpool

from src.auth.constants import ACCESS_COOKIE, SESSION_COOKIE, TokenType
from src.config import settings

_password_hasher = PasswordHasher()

ACCESS_COOKIE_PATH = settings.API_V1_PREFIX
# The frontend checks this cookie on its own pages, so it cannot be limited to the API
SESSION_COOKIE_PATH = "/"


@dataclass(frozen=True)
class SessionTokens:
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    session_expires_at: datetime


# Argon2 is slow on purpose, so it runs in a thread and does not stall other requests
async def hash_password(password: str) -> str:
    return await run_in_threadpool(_password_hasher.hash, password)


async def verify_password(password: str, password_hash: str) -> bool:
    try:
        return await run_in_threadpool(_password_hasher.verify, password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_link_token() -> str:
    """A random token for an invite or reset link. Save only its hash."""
    return secrets.token_urlsafe(32)


def build_link(path: str, token: str) -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}{token}"


def create_token(
    token_type: TokenType,
    *,
    user_id: str,
    session_id: str,
    token_id: str,
    expires_at: datetime,
) -> str:
    """Sign a token. The same values always give the same token."""
    claims = {
        "sub": user_id,
        "sid": session_id,
        "type": token_type.value,
        "jti": token_id,
        "exp": expires_at,
    }
    return jwt.encode(
        claims,
        settings.SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )


def read_token(token: str | None, token_type: TokenType) -> dict[str, Any] | None:
    """Return the claims, or None when the token is missing, invalid or expired."""
    if not token:
        return None
    try:
        claims = jwt.decode(
            token,
            settings.SECRET_KEY.get_secret_value(),
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["exp", "sub", "sid", "type"]},
        )
    except jwt.InvalidTokenError:
        return None
    return claims if claims["type"] == token_type.value else None


def access_expiry(session_expires_at: datetime) -> datetime:
    """An access token never outlives its session."""
    lifetime = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return min(datetime.now(UTC) + lifetime, session_expires_at)


def _seconds_until(moment: datetime) -> int:
    # Cookies use a duration, because the clock on the user's device may be wrong
    return max(0, int((moment - datetime.now(UTC)).total_seconds()))


def set_session_cookies(response: Response, tokens: SessionTokens) -> None:
    response.set_cookie(
        ACCESS_COOKIE,
        tokens.access_token,
        max_age=_seconds_until(tokens.access_expires_at),
        path=ACCESS_COOKIE_PATH,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )
    response.set_cookie(
        SESSION_COOKIE,
        tokens.refresh_token,
        max_age=_seconds_until(tokens.session_expires_at),
        path=SESSION_COOKIE_PATH,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )


def clear_session_cookies(response: Response) -> None:
    for name, path in (
        (ACCESS_COOKIE, ACCESS_COOKIE_PATH),
        (SESSION_COOKIE, SESSION_COOKIE_PATH),
    ):
        response.delete_cookie(
            name,
            path=path,
            secure=settings.COOKIE_SECURE,
            httponly=True,
            samesite="lax",
        )
