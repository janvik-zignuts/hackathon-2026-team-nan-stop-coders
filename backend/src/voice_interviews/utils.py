import base64
import hashlib
import hmac
from collections.abc import Mapping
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
from src.voice_interviews.schemas import ExportedTranscript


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


def _derive(purpose: str) -> bytes:
    key = settings.SECRET_KEY.get_secret_value().encode()
    return hmac.new(key, purpose.encode(), hashlib.sha256).digest()


def derive_link_token(invitation_id: str) -> str:
    """The same invitation always gives the same token, so it is never saved."""
    digest = _derive(f"interview-link:{invitation_id}")
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def derive_code(invitation_id: str, attempt: int) -> str:
    """Another attempt gives another code, for when someone else has the first one."""
    number = int.from_bytes(_derive(f"interview-code:{invitation_id}:{attempt}"))
    code = ""
    for _ in range(CODE_LENGTH):
        number, position = divmod(number, len(CODE_ALPHABET))
        code += CODE_ALPHABET[position]
    return code


def hash_code(code: str) -> str:
    """A code is short, so a plain hash could be guessed from a copy of the database."""
    cleaned = "".join(code.split()).replace("-", "").upper()
    key = settings.SECRET_KEY.get_secret_value().encode()
    return hmac.new(key, f"interview:{cleaned}".encode(), hashlib.sha256).hexdigest()


def build_consent_notice(
    mode: str,
    *,
    has_discussion: bool = False,
    can_be_watched: bool = False,
    is_in_person: bool = False,
) -> Notice:
    """What a candidate agrees to right before the interview."""
    saved = ["What you and the interviewers say, as text.", "Your chat messages."]
    if is_in_person:
        saved[1] = "What you type on the computers in the room."
    if mode == RecordingMode.AUDIO:
        saved.insert(0, "A sound recording of the whole interview.")
    if mode == RecordingMode.VIDEO:
        saved.insert(
            0,
            "A video recording of the whole interview, with your camera, your voice and "
            "any screen you choose to share.",
        )
    if mode == RecordingMode.OFF:
        # Only a call that began before every interview was recorded
        saved.append("No sound or video is recorded.")
    people = ["The interviewers are AI, not people."]
    if has_discussion:
        people = [
            "You start with a group discussion. Everyone else in it is AI, not a person.",
            "The interviewers after it are AI too.",
            (
                "AI scores how you take part: what you say, how you listen and how you "
                "work with the others. Your accent, your voice and how fast you speak "
                "are never scored. A person at the company sees the score with its "
                "reasons and can change it."
            ),
        ]
    if is_in_person:
        people.append(
            "Each interviewer speaks through a computer in the room. One microphone "
            "listens to you while the interviewers are not speaking."
        )
    if can_be_watched:
        people.append(
            "Members of the hiring team may observe your interview live. They can't "
            "speak or interact."
        )
    noticed = [
        (
            "Leaving the interview page, muting, pasting, sharing your screen and lost "
            "connections are noted, but never the text you paste. They never change a "
            "mark."
        ),
        (
            "If you share your screen, the interviewers may read what is on it to ask "
            "about your work. Close anything private first."
        ),
    ]
    if is_in_person:
        noticed = [
            (
                "Pauses, a muted microphone and lost connections of the computers are "
                "noted. They never change a mark."
            ),
        ]
    return Notice(
        title="Before you start",
        version=CONSENT_VERSION,
        sections=[
            NoticeSection(
                heading="Who interviews you",
                items=[
                    *people,
                    "A person at the company reads the result and makes the decision.",
                ],
            ),
            NoticeSection(heading="What is saved", items=saved),
            *(
                []
                if mode == RecordingMode.OFF
                else [
                    NoticeSection(
                        heading="The recording is required",
                        items=[
                            "The interview cannot take place without the recording.",
                            (
                                "If you do not agree, do not start. Please contact the "
                                "company, and they will tell you what is possible."
                            ),
                        ],
                    )
                ]
            ),
            NoticeSection(heading="What is noticed", items=noticed),
        ],
    )


_EVENT_TEXTS = {
    "phase_change": "The discussion moves on: {detail}",
    "time_warning": "{detail} seconds of the discussion are left",
    "candidate_invited": "{who} invites {candidate} to speak",
    "candidate_unresponsive": "{candidate} does not answer",
    "candidate_muted_when_invited": "{candidate} is told that nobody can hear them",
    "cut_in": "{who} cuts in on {whom}",
    "off_topic_redirect": "{who} brings the group back to the topic",
    "muted": "{candidate} is on mute",
    "unmuted": "{candidate} is no longer on mute",
    "paused": "Pause",
    "resumed": "The interview goes on",
    "candidate_disconnected": "{candidate} has lost the connection",
    "candidate_rejoined": "{candidate} is back",
    "station_disconnected": "A computer in the room has lost the connection: {detail}",
    "station_back": "All computers in the room are connected again",
    "microphone_moved": "Another microphone is used: {detail}",
}


def describe_event(category: str, detail: str, names: Mapping[str, str]) -> str | None:
    """A plain sentence with names, or None for an event that is only technical."""
    text = _EVENT_TEXTS.get(category)
    if text is None:
        return None
    first, _, second = detail.partition(":")
    return text.format(
        detail=detail.replace("_", " "),
        who=names.get(first) or "Someone",
        whom=names.get(second) or "someone",
        candidate=names.get("candidate") or "The candidate",
    )


def format_clock(seconds: float) -> str:
    minutes, rest = divmod(max(0, int(seconds)), 60)
    return f"{minutes:02}:{rest:02}"


def write_transcript(transcript: ExportedTranscript) -> str:
    """For reading: one line for everything that was said, typed or happened."""
    lines = []
    if transcript.discussion_topic:
        lines += [f"Group discussion: {transcript.discussion_topic}", ""]
    for entry in transcript.entries:
        text = " ".join(entry.text.split())
        if entry.type == "event":
            lines.append(f"[{entry.clock}] ({text})")
            continue
        typed = " (typed)" if entry.type == "message" else ""
        cut = " [cut off]" if entry.was_interrupted else ""
        lines.append(f"[{entry.clock}] {entry.name}{typed}: {text}{cut}")
    return "\n".join(lines) + "\n"
