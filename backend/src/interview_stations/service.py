"""The computers of an in-person interview: who speaks where, and which one listens.

The rows say what should be. LiveKit gets the same values in tokens and attributes, and
the agent and the pages follow those.
"""

from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit.service import record_event
from src.auth.service import AuthContext
from src.exceptions import NotFoundError
from src.interview_plans.service import ROLE_TYPES
from src.interview_stations.constants import (
    WAITING_FOR_CONSENT,
    WAITING_FOR_MICROPHONE,
    AuditAction,
    StationMessage,
    StationState,
)
from src.interview_stations.exceptions import NoStationError, StationConflictError
from src.interview_stations.models import InterviewStation
from src.interview_stations.schemas import (
    SessionStarted,
    SoundCheck,
    StationChoice,
    StationIntro,
    StationRead,
    StationsRead,
    StationStatus,
    StationToken,
)
from src.interview_stations.utils import (
    build_attributes,
    choose_microphone,
    find_missing,
    find_plays,
    get_identity,
    is_connected,
)
from src.livekit import client as livekit_client
from src.livekit.config import livekit_settings
from src.models import generate_id
from src.questions.constants import InterviewerRole
from src.voice_interviews import service as voice_service
from src.voice_interviews.constants import SessionStatus
from src.voice_interviews.models import InterviewInvitation, VoiceSession
from src.voice_interviews.schemas import ConsentCreate
from src.voice_interviews.service import InPersonState, VoiceCandidate
from voice_agent import contract as live_contract


@dataclass
class CurrentStation:
    station: InterviewStation
    candidate: VoiceCandidate


@dataclass(frozen=True)
class _Setup:
    interview: InPersonState
    stations: dict[str, InterviewStation]
    needs_consent: bool

    def waiting_for(self, now: datetime) -> list[str]:
        missing: list[str] = [
            role.value
            for role in find_missing(list(self.interview.names), self.stations, now)
        ]
        microphone = next((s for s in self.stations.values() if s.has_microphone), None)
        if not is_connected(microphone, now):
            missing.append(WAITING_FOR_MICROPHONE)
        if self.needs_consent:
            missing.append(WAITING_FOR_CONSENT)
        return missing

    def state(self, now: datetime) -> StationState:
        if self.interview.is_over:
            return StationState.FINISHED
        if self.interview.voice is None:
            return StationState.SETUP
        return StationState.PAUSED if self.waiting_for(now) else StationState.LIVE


async def _list_stations(
    session: AsyncSession, invitation_id: str
) -> dict[str, InterviewStation]:
    rows = await session.scalars(
        select(InterviewStation)
        .where(
            InterviewStation.invitation_id == invitation_id,
            InterviewStation.disconnected_at.is_(None),
            InterviewStation.deleted_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )
    return {row.role: row for row in rows}


async def _lock_stations(
    session: AsyncSession, invitation_id: str
) -> dict[str, InterviewStation]:
    """Changes to the computers of one interview wait for each other."""
    await session.execute(
        select(InterviewInvitation.id)
        .where(InterviewInvitation.id == invitation_id)
        .with_for_update()
    )
    return await _list_stations(session, invitation_id)


async def _load_setup(session: AsyncSession, candidate: VoiceCandidate) -> _Setup:
    interview = await voice_service.read_in_person(session, candidate)
    needs_consent = False
    if interview.voice is None and not interview.is_over:
        needs_consent = (await voice_service.read_consent(session, candidate)).is_needed
    return _Setup(
        interview=interview,
        stations=await _list_stations(session, candidate.invitation.id),
        needs_consent=needs_consent,
    )


def _check_role(interview: InPersonState, role: InterviewerRole) -> None:
    if interview.is_over:
        raise StationConflictError(StationMessage.FINISHED, "finished")
    if role not in interview.names:
        raise StationConflictError(StationMessage.UNKNOWN_ROLE, "unknown_role")


async def _set_microphone(
    session: AsyncSession,
    stations: Collection[InterviewStation],
    role: str | None,
    actor_id: str | None,
) -> None:
    """Take it away first: the database allows only one at any moment."""
    for station in stations:
        if station.has_microphone and station.role != role:
            station.has_microphone = False
            station.mark_updated(actor_id)
    await session.flush()
    for station in stations:
        if station.role == role and not station.has_microphone:
            station.has_microphone = True
            station.mark_updated(actor_id)
    await session.flush()


@dataclass(frozen=True)
class _RoomStation:
    identity: str
    attributes: dict[str, str]
    has_microphone: bool


def _describe_room(
    voice: VoiceSession,
    stations: Collection[InterviewStation],
    *,
    wanted: str | None = None,
) -> list[_RoomStation]:
    """Read everything before the commit, because LiveKit is called after it.

    The one with the microphone comes last, so two are never live at the same moment.
    """
    return [
        _RoomStation(
            identity=get_identity(voice.id, station.role),
            attributes={
                **build_attributes(station, stations),
                live_contract.MICROPHONE_WANTED_ATTRIBUTE: (
                    "on" if station.role == wanted else ""
                ),
            },
            has_microphone=station.has_microphone,
        )
        for station in sorted(stations, key=lambda station: station.has_microphone)
    ]


async def _update_room(room: str, stations: list[_RoomStation]) -> None:
    for station in stations:
        await livekit_client.set_station(
            room,
            station.identity,
            attributes=station.attributes,
            has_microphone=station.has_microphone,
        )


# For the hiring team


async def read_stations(
    session: AsyncSession, context: AuthContext, application_id: str
) -> StationsRead:
    candidate = await voice_service.load_in_person(session, context, application_id)
    return await _describe(session, candidate)


async def _describe(session: AsyncSession, candidate: VoiceCandidate) -> StationsRead:
    setup = await _load_setup(session, candidate)
    now = datetime.now(UTC)
    state = setup.state(now)
    roles = list(setup.interview.names)
    connected = [s for s in setup.stations.values() if is_connected(s, now)]
    waiting_for = [] if state is StationState.FINISHED else setup.waiting_for(now)
    items = []
    for role, name in setup.interview.names.items():
        station = setup.stations.get(role)
        items.append(
            StationRead(
                role=role,
                name=name,
                is_connected=is_connected(station, now),
                speech_db=_to_float(station.speech_db) if station else None,
                noise_db=_to_float(station.noise_db) if station else None,
                has_microphone=station is not None and station.has_microphone,
                covered_by=(
                    InterviewerRole(station.covered_by)
                    if station and station.covered_by
                    else None
                ),
            )
        )
    return StationsRead(
        state=state,
        is_ready=state is StationState.SETUP and not waiting_for,
        waiting_for=waiting_for,
        stations=items,
        suggested_microphone=choose_microphone(roles, connected),
    )


def _to_float(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


async def choose_station_microphone(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    role: InterviewerRole,
) -> tuple[StationsRead, bool]:
    """The team's own choice. The second value is True when it only happens later.

    During the call the agent makes the change, because only it knows when nobody speaks.
    """
    candidate = await voice_service.load_in_person(session, context, application_id)
    interview = await voice_service.read_in_person(session, candidate)
    _check_role(interview, role)
    stations = await _lock_stations(session, candidate.invitation.id)
    if not is_connected(stations.get(role), datetime.now(UTC)):
        raise StationConflictError(StationMessage.STATION_MISSING, "station_missing")
    has_it = stations[role].has_microphone
    if interview.voice is None:
        await _set_microphone(session, stations.values(), role, context.user.id)
        await session.commit()
        return await _describe(session, candidate), False
    room = interview.voice.room
    updates = _describe_room(
        interview.voice, stations.values(), wanted=None if has_it else role
    )
    result = await _describe(session, candidate)
    await session.commit()
    await _update_room(room, updates)
    return result, not has_it


async def disconnect(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    role: InterviewerRole,
) -> StationsRead:
    """Remove a computer. Its page stops, and another one can take the role."""
    candidate = await voice_service.load_in_person(session, context, application_id)
    interview = await voice_service.read_in_person(session, candidate)
    stations = await _lock_stations(session, candidate.invitation.id)
    station = stations.pop(role, None)
    if station is None:
        raise StationConflictError(StationMessage.STATION_MISSING, "station_missing")
    station.disconnected_at = datetime.now(UTC)
    station.has_microphone = False
    station.mark_updated(context.user.id)
    for other in stations.values():
        if other.covered_by == role:
            other.covered_by = None
            other.mark_updated(context.user.id)
    record_event(
        session,
        action=AuditAction.DISCONNECTED,
        entity_type="application",
        entity_id=candidate.application.id,
        organisation_id=candidate.application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"invitation_id": candidate.invitation.id, "role": role},
    )
    await session.flush()
    result = await _describe(session, candidate)
    voice = interview.voice
    room = voice.room if voice else ""
    identity = get_identity(voice.id, role) if voice else ""
    updates = _describe_room(voice, stations.values()) if voice else []
    await session.commit()
    if room:
        await livekit_client.remove_participant(room, identity)
        await _update_room(room, updates)
    return result


async def cover(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    role: InterviewerRole,
    by_role: InterviewerRole | None,
) -> StationsRead:
    """Let another computer speak for a lost one, or end that."""
    candidate = await voice_service.load_in_person(session, context, application_id)
    interview = await voice_service.read_in_person(session, candidate)
    _check_role(interview, role)
    stations = await _lock_stations(session, candidate.invitation.id)
    actor_id = context.user.id
    station = stations.get(role)
    if by_role is not None:
        helper = stations.get(by_role)
        if (
            by_role == role
            or helper is None
            or helper.covered_by is not None
            or not is_connected(helper, datetime.now(UTC))
            or any(other.covered_by == role for other in stations.values())
        ):
            raise StationConflictError(
                StationMessage.COVER_NOT_POSSIBLE, "cover_not_possible"
            )
        if station is None:
            # The lost computer was removed, or it was never there
            station = InterviewStation(
                id=generate_id(), invitation_id=candidate.invitation.id, role=role
            )
            station.mark_created(actor_id)
            session.add(station)
            stations[role] = station
        station.covered_by = by_role
        station.mark_updated(actor_id)
        if station.has_microphone and interview.voice is None:
            await _set_microphone(session, stations.values(), by_role, actor_id)
    elif station is not None:
        station.covered_by = None
        station.mark_updated(actor_id)
    await session.flush()
    result = await _describe(session, candidate)
    voice = interview.voice
    room = voice.room if voice else ""
    updates = _describe_room(voice, stations.values()) if voice else []
    await session.commit()
    if room:
        await _update_room(room, updates)
    return result


async def start(
    session: AsyncSession, context: AuthContext, application_id: str
) -> SessionStarted:
    """Create the session, which uses one credit, and send the interviewers."""
    candidate = await voice_service.load_in_person(session, context, application_id)
    setup = await _load_setup(session, candidate)
    if setup.interview.voice is None:
        waiting_for = setup.waiting_for(datetime.now(UTC))
        if any(role in setup.interview.names for role in waiting_for):
            raise StationConflictError(
                StationMessage.STATIONS_MISSING, "stations_missing"
            )
        if WAITING_FOR_MICROPHONE in waiting_for:
            raise StationConflictError(
                StationMessage.MICROPHONE_NEEDED, "microphone_needed"
            )
    voice = await voice_service.start_in_person(session, candidate)
    session_id, room, plan = voice.id, voice.room, voice.plan
    if setup.interview.voice is None:
        record_event(
            session,
            action=AuditAction.STARTED,
            entity_type="application",
            entity_id=candidate.application.id,
            organisation_id=candidate.application.organisation_id,
            actor_id=context.user.id,
            actor_label=context.user.name,
            after={"session_id": session_id},
        )
    # Ends the transaction, so none is open while LiveKit is called
    await session.commit()
    await voice_service.send_agent(session_id, room, plan)
    return SessionStarted(session_id=session_id)


# For the computers


async def open_code(session: AsyncSession, code: str) -> StationIntro:
    candidate = await voice_service.open_in_person(session, code)
    interview = await voice_service.read_in_person(session, candidate)
    stations = await _list_stations(session, candidate.invitation.id)
    return StationIntro(
        first_name=interview.first_name,
        job_title=interview.job_title,
        starts_at=interview.starts_at,
        ends_at=interview.ends_at,
        time_zone=interview.time_zone,
        interviewers=[
            StationChoice(role=role, name=name, is_free=_is_free(stations.get(role)))
            for role, name in interview.names.items()
        ],
    )


def _is_free(station: InterviewStation | None) -> bool:
    """A computer that another one speaks for can be replaced by a new one."""
    return station is None or (
        station.covered_by is not None and not is_connected(station, datetime.now(UTC))
    )


async def claim(session: AsyncSession, code: str, role: InterviewerRole) -> str:
    """Connect this computer to one interviewer. Returns the ID for its cookie."""
    candidate = await voice_service.open_in_person(session, code)
    interview = await voice_service.read_in_person(session, candidate)
    _check_role(interview, role)
    stations = await _lock_stations(session, candidate.invitation.id)
    previous = stations.pop(role, None)
    if not _is_free(previous):
        raise StationConflictError(StationMessage.ROLE_TAKEN, "role_taken")
    now = datetime.now(UTC)
    if previous is not None:
        previous.disconnected_at = now
        previous.has_microphone = False
        previous.mark_updated(None)
        await session.flush()
    station = InterviewStation(
        id=generate_id(),
        invitation_id=candidate.invitation.id,
        role=role,
        last_seen_at=now,
    )
    station.mark_created(None)
    session.add(station)
    await session.flush()
    stations[role] = station
    station_id, voice = station.id, interview.voice
    room = voice.room if voice else ""
    updates = _describe_room(voice, stations.values()) if voice else []
    await session.commit()
    if room:
        # The computer that spoke for this one stops doing so
        await _update_room(room, updates)
    return station_id


async def load_station(session: AsyncSession, station_id: str) -> CurrentStation:
    """Refuses a computer that was disconnected, or whose invitation was withdrawn."""
    station = await session.scalar(
        select(InterviewStation).where(
            InterviewStation.id == station_id,
            InterviewStation.disconnected_at.is_(None),
            InterviewStation.deleted_at.is_(None),
        )
    )
    if station is None:
        raise NoStationError
    candidate = await voice_service.load_candidate(session, station.invitation_id)
    return CurrentStation(station=station, candidate=candidate)


async def note_heartbeat(
    session: AsyncSession, current: CurrentStation
) -> StationStatus:
    """Keep the computer connected, and tell it what to show and to play."""
    current.station.last_seen_at = datetime.now(UTC)
    await session.commit()
    return await _describe_station(session, current)


async def _describe_station(
    session: AsyncSession, current: CurrentStation
) -> StationStatus:
    setup = await _load_setup(session, current.candidate)
    now = datetime.now(UTC)
    role = InterviewerRole(current.station.role)
    station = setup.stations.get(role)
    if station is None or station.id != current.station.id:
        raise NoStationError
    state = setup.state(now)
    consent = None
    if station.has_microphone and setup.needs_consent:
        consent = await voice_service.read_consent(session, current.candidate)
    return StationStatus(
        role=role,
        name=setup.interview.names.get(role, ""),
        first_name=setup.interview.first_name,
        job_title=setup.interview.job_title,
        state=state,
        waiting_for=([] if state is StationState.FINISHED else setup.waiting_for(now)),
        is_microphone=station.has_microphone,
        plays=find_plays(station, setup.stations.values()),
        consent=consent,
        server_now=now,
    )


async def save_sound_check(
    session: AsyncSession, current: CurrentStation, data: SoundCheck
) -> None:
    station = current.station
    station.speech_db = Decimal(str(round(data.speech_db, 1)))
    station.noise_db = Decimal(str(round(data.noise_db, 1)))
    station.mark_updated(None)
    await session.commit()


async def accept_consent(
    session: AsyncSession, current: CurrentStation, data: ConsentCreate
) -> None:
    """The candidate agrees on the computer that will listen to them."""
    if not current.station.has_microphone:
        raise StationConflictError(StationMessage.NOT_MICROPHONE, "not_microphone")
    await voice_service.accept_consent(session, current.candidate, data)


async def create_token(session: AsyncSession, current: CurrentStation) -> StationToken:
    """Let this computer enter the room, for the first time or again."""
    interview = await voice_service.read_in_person(session, current.candidate)
    if interview.is_over:
        raise StationConflictError(StationMessage.FINISHED, "finished")
    voice = interview.voice
    if voice is None:
        raise StationConflictError(StationMessage.NOT_STARTED, "not_started")
    now = datetime.now(UTC)
    # After the lock, so that the token never brings back an old microphone
    stations = await _lock_stations(session, current.candidate.invitation.id)
    station = stations.get(current.station.role)
    if station is None or station.id != current.station.id:
        raise NoStationError
    station.last_seen_at = now
    result = StationToken(
        session_id=voice.id,
        url=livekit_settings.LIVEKIT_URL,
        token=livekit_client.create_station_token(
            voice.room,
            get_identity(voice.id, station.role),
            attributes=build_attributes(station, stations.values()),
            has_microphone=station.has_microphone,
        ),
    )
    session_id, room, plan = voice.id, voice.room, voice.plan
    needs_agent = voice.lease_expires_at is None or voice.lease_expires_at < now
    await session.commit()
    if needs_agent:
        await voice_service.send_agent(session_id, room, plan)
    return result


# For the voice agent


async def move_microphone(
    session: AsyncSession, session_id: str, data: live_contract.MicrophoneRequest
) -> live_contract.MicrophoneResult:
    """Give the microphone to the computer the team wants, or to the next best one.

    The agent asks when nobody speaks, or when the current microphone is gone. Asking
    again is safe, and sends the same values to LiveKit once more.
    """
    voice = await voice_service.lock_session(session, session_id)
    if voice is None or voice.invitation_id is None:
        raise NotFoundError
    if voice.status != SessionStatus.LIVE or voice.lease_epoch != data.epoch:
        await session.commit()
        return live_contract.MicrophoneResult(is_owner=False, role=None)
    stations = await _lock_stations(session, voice.invitation_id)
    order = {ROLE_TYPES[role]: role for role in ROLE_TYPES}
    panel = [
        order[live_contract.RoleType(agent["role_type"])]
        for agent in voice.plan["agents"]
    ]
    usable = [
        role
        for role in panel
        if role in stations
        and ROLE_TYPES[role] in data.present
        and ROLE_TYPES[role] not in data.failed
    ]
    wanted = order[data.wanted] if data.wanted else None
    chosen = (
        wanted
        if wanted in usable
        else choose_microphone(panel, [stations[role] for role in usable])
    )
    if chosen is None:
        await session.commit()
        return live_contract.MicrophoneResult(is_owner=True, role=None)
    await _set_microphone(session, stations.values(), chosen, None)
    room, updates = voice.room, _describe_room(voice, stations.values())
    await session.commit()
    await _update_room(room, updates)
    return live_contract.MicrophoneResult(is_owner=True, role=ROLE_TYPES[chosen])
