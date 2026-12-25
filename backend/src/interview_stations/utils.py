from collections.abc import Collection, Sequence
from datetime import UTC, datetime

import jwt
from fastapi import Response

from src.config import settings
from src.interview_plans.service import ROLE_TYPES
from src.interview_stations.constants import (
    CONNECTED_WITHIN,
    SAME_LEVEL_DB,
    STATION_COOKIE,
    STATION_COOKIE_LIFETIME,
)
from src.interview_stations.models import InterviewStation
from src.questions.constants import InterviewerRole
from voice_agent import contract as live_contract


def set_station_cookie(response: Response, station_id: str) -> None:
    claims = {
        "sub": station_id,
        "type": STATION_COOKIE,
        "exp": datetime.now(UTC) + STATION_COOKIE_LIFETIME,
    }
    response.set_cookie(
        STATION_COOKIE,
        jwt.encode(
            claims,
            settings.SECRET_KEY.get_secret_value(),
            algorithm=settings.JWT_ALGORITHM,
        ),
        max_age=int(STATION_COOKIE_LIFETIME.total_seconds()),
        path=settings.API_V1_PREFIX,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )


def read_station_cookie(token: str | None) -> str | None:
    """Return the station ID, or None when the cookie is missing or not valid."""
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
    return claims["sub"] if claims["type"] == STATION_COOKIE else None


def is_connected(station: InterviewStation | None, now: datetime) -> bool:
    return (
        station is not None
        and station.last_seen_at is not None
        and now - station.last_seen_at <= CONNECTED_WITHIN
    )


def find_missing(
    roles: Sequence[InterviewerRole],
    stations: dict[str, InterviewStation],
    now: datetime,
) -> list[InterviewerRole]:
    """Interviewers that nobody could hear now, neither here nor on another computer."""
    missing = []
    for role in roles:
        station = stations.get(role)
        speaks_on = station.covered_by if station else None
        if not is_connected(stations.get(speaks_on or role), now):
            missing.append(role)
    return missing


def find_plays(
    station: InterviewStation, stations: Collection[InterviewStation]
) -> list[InterviewerRole]:
    """The interviewers whose sound this computer plays."""
    own = [] if station.covered_by else [InterviewerRole(station.role)]
    return own + [
        InterviewerRole(other.role)
        for other in stations
        if other.covered_by == station.role
    ]


def choose_microphone(
    roles: Sequence[InterviewerRole], stations: Collection[InterviewStation]
) -> InterviewerRole | None:
    """The clearest voice of the sound check. Without a clear winner, the middle one."""
    known = {station.role: station for station in stations}
    usable = [role for role in roles if role in known]
    if not usable:
        return None
    gaps = {
        role: float(known[role].speech_db - known[role].noise_db)
        for role in usable
        if known[role].speech_db is not None and known[role].noise_db is not None
    }
    ranked = sorted(gaps, key=lambda role: gaps[role], reverse=True)
    if len(gaps) == len(usable) and (
        len(ranked) == 1 or gaps[ranked[0]] - gaps[ranked[1]] >= SAME_LEVEL_DB
    ):
        return ranked[0]
    middle = roles[len(roles) // 2]
    if middle in usable:
        return middle
    return ranked[0] if ranked else usable[0]


def get_identity(session_id: str, role: str) -> str:
    return live_contract.station_identity(session_id, ROLE_TYPES[InterviewerRole(role)])


def build_attributes(
    station: InterviewStation, stations: Collection[InterviewStation]
) -> dict[str, str]:
    """What LiveKit tells the agent and the pages. Only the server can change it."""
    plays = [ROLE_TYPES[role].value for role in find_plays(station, stations)]
    return {
        live_contract.STATION_ROLE_ATTRIBUTE: ROLE_TYPES[
            InterviewerRole(station.role)
        ].value,
        live_contract.MICROPHONE_ATTRIBUTE: "on" if station.has_microphone else "off",
        live_contract.PLAYS_ATTRIBUTE: ",".join(plays),
    }
