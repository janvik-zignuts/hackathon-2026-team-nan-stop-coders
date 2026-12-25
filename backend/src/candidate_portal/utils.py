import time
from collections import deque
from datetime import UTC, datetime

import jwt
from fastapi import Response

from src.candidate_portal.constants import (
    CANDIDATE_COOKIE,
    CANDIDATE_SESSION_LIFETIME,
    CANDIDATE_TOKEN_TYPE,
    RATE_LIMIT_MAX_KEYS,
    RATE_WINDOW,
)
from src.config import settings


def create_candidate_token(application_id: str) -> str:
    claims = {
        "sub": application_id,
        "type": CANDIDATE_TOKEN_TYPE,
        "exp": datetime.now(UTC) + CANDIDATE_SESSION_LIFETIME,
    }
    return jwt.encode(
        claims,
        settings.SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )


def read_candidate_token(token: str | None) -> str | None:
    """Return the application ID, or None when the token is missing or not valid."""
    if not token:
        return None
    try:
        claims = jwt.decode(
            token,
            settings.SECRET_KEY.get_secret_value(),
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["exp", "sub", "type"]},
        )
    except jwt.InvalidTokenError:
        return None
    return claims["sub"] if claims["type"] == CANDIDATE_TOKEN_TYPE else None


def set_candidate_cookie(response: Response, application_id: str) -> None:
    response.set_cookie(
        CANDIDATE_COOKIE,
        create_candidate_token(application_id),
        max_age=int(CANDIDATE_SESSION_LIFETIME.total_seconds()),
        path=settings.API_V1_PREFIX,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )


def clear_candidate_cookie(response: Response) -> None:
    response.delete_cookie(
        CANDIDATE_COOKIE,
        path=settings.API_V1_PREFIX,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )


class RateLimiter:
    """Counts the requests of each key in the last hour.

    Kept in memory, so every API process counts on its own and a restart clears it.
    """

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._requests: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        start = now - RATE_WINDOW.total_seconds()
        if len(self._requests) > RATE_LIMIT_MAX_KEYS:
            self._requests = {
                other: times
                for other, times in self._requests.items()
                if times and times[-1] > start
            }
        times = self._requests.setdefault(key, deque())
        while times and times[0] <= start:
            times.popleft()
        if len(times) >= self._limit:
            return False
        times.append(now)
        return True
