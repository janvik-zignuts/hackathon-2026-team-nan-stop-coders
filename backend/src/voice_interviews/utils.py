import hashlib
import hmac
import secrets
from datetime import UTC, datetime

import jwt
from fastapi import Response

from src.campaigns.schemas import Notice, NoticeSection
from src.candidate_portal.constants import CANDIDATE_SESSION_LIFETIME
from src.config import settings
from src.voice_interviews.constants import (
    CODE_ALPHABET,
    CODE_LENGTH,
    CONSENT_VERSION,
    INTERVIEW_COOKIE,
    RecordingMode,
)


def set_interview_cookie(response: Response, invitation_id: str) -> None:
    claims = {
        "sub": invitation_id,
        "type": INTERVIEW_COOKIE,
        "exp": datetime.now(UTC) + CANDIDATE_SESSION_LIFETIME,
    }
    response.set_cookie(
        INTERVIEW_COOKIE,
        jwt.encode(
            claims,
            settings.SECRET_KEY.get_secret_value(),
            algorithm=settings.JWT_ALGORITHM,
        ),
        max_age=int(CANDIDATE_SESSION_LIFETIME.total_seconds()),
        path=settings.API_V1_PREFIX,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )


def read_interview_token(token: str | None) -> str | None:
    """Return the invitation ID, or None when the token is missing or not valid."""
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
    return claims["sub"] if claims["type"] == INTERVIEW_COOKIE else None


def create_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def hash_code(code: str) -> str:
    """A code is short, so a plain hash could be guessed from a copy of the database."""
    cleaned = "".join(code.split()).replace("-", "").upper()
    key = settings.SECRET_KEY.get_secret_value().encode()
    return hmac.new(key, f"interview:{cleaned}".encode(), hashlib.sha256).hexdigest()


def build_consent_notice(mode: str) -> Notice:
    """What a candidate agrees to right before the interview."""
    saved = ["What you and the interviewers say, as text.", "Your chat messages."]
    if mode == RecordingMode.AUDIO:
        saved.insert(0, "A sound recording of the whole interview.")
    if mode == RecordingMode.VIDEO:
        saved.insert(
            0,
            "A video recording of the whole interview, with your camera, your voice and "
            "any screen you choose to share.",
        )
    if mode == RecordingMode.OFF:
        saved.append("No sound or video is recorded.")
    return Notice(
        title="Before you start",
        version=CONSENT_VERSION,
        sections=[
            NoticeSection(
                heading="Who interviews you",
                items=[
                    "The interviewers are AI, not people.",
                    "A person at the company reads the result and makes the decision.",
                ],
            ),
            NoticeSection(heading="What is saved", items=saved),
            NoticeSection(
                heading="What is noticed",
                items=[
                    "Leaving the interview page, muting, sharing your screen and lost "
                    "connections are noted. They never change a mark.",
                    "If you share your screen, the interviewers may read what is on it "
                    "to ask about your work. Close anything private first.",
                ],
            ),
        ],
    )
