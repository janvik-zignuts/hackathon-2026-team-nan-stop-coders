"""In person: three computers in one room, and only one of their microphones is live.

The backend decides who has the microphone and who speaks for whom. LiveKit tells us as
attributes that a page cannot change. This part follows them, stops the interview while
something is missing, and asks the backend for another microphone.
"""

import asyncio
import logging
import time
from collections.abc import Sequence

from livekit.agents import AgentSession

from livekit import rtc
from voice_agent.call import CallRouter
from voice_agent.contract import (
    MICROPHONE_ATTRIBUTE,
    MICROPHONE_WANTED_ATTRIBUTE,
    PLAYS_ATTRIBUTE,
    MicrophoneRequest,
    RoleType,
    station_identity,
)
from voice_agent.plan_source import PlanSource

logger = logging.getLogger(__name__)

CHECK_EVERY_S = 1.0
# So long a microphone may be gone before another one is chosen, and between two tries
MICROPHONE_LIMIT_S = 10.0
# How long the interview waits for a lost computer. The room stays open a little longer:
# `IN_PERSON_DEPARTURE_TIMEOUT_SECONDS` of the API
STATION_TIMEOUT_S = 600.0
MICROPHONE = "microphone"


class StationRoom:
    """Which computers are in the room now, and what each of them does."""

    def __init__(
        self, room: rtc.Room, interview_id: str, roles: Sequence[RoleType]
    ) -> None:
        self._room = room
        self._roles = list(roles)
        self.identities = {
            role: station_identity(interview_id, role.value) for role in roles
        }

    @property
    def present(self) -> dict[RoleType, rtc.RemoteParticipant]:
        found = self._room.remote_participants
        return {
            role: found[identity]
            for role, identity in self.identities.items()
            if identity in found
        }

    @property
    def missing(self) -> list[str]:
        """Interviewers whose sound no computer plays."""
        played: set[str] = set()
        for participant in self.present.values():
            played.update(participant.attributes.get(PLAYS_ATTRIBUTE, "").split(","))
        return [role.value for role in self._roles if role.value not in played]

    def having(self, attribute: str) -> list[RoleType]:
        return [
            role
            for role, participant in self.present.items()
            if participant.attributes.get(attribute) == "on"
        ]

    async def wait_for_all(self, timeout_s: float) -> str | None:
        """The identity to listen to, or None when not every computer came."""
        deadline = time.monotonic() + timeout_s
        while self.missing:
            if time.monotonic() > deadline:
                return None
            await asyncio.sleep(CHECK_EVERY_S)
        live = self.having(MICROPHONE_ATTRIBUTE)
        return self.identities[live[0] if live else next(iter(self.present))]


class StationWatch:
    def __init__(
        self,
        room: rtc.Room,
        stations: StationRoom,
        session: AgentSession[None],
        runner: CallRouter,
        source: PlanSource,
        *,
        interview_id: str,
        epoch: int,
    ) -> None:
        self._stations = stations
        self._session = session
        self._runner = runner
        self._source = source
        self._interview_id = interview_id
        self._epoch = epoch
        # The computer we listen to
        self._role: RoleType | None = None
        self._gone_since: float | None = None
        self._failed: set[RoleType] = set()
        self._next_wish_at = 0.0
        for event in (
            "participant_connected",
            "participant_disconnected",
            "participant_attributes_changed",
            "track_published",
            "track_unpublished",
            "track_muted",
            "track_unmuted",
        ):
            room.on(event, self._on_change)

    @property
    def is_complete(self) -> bool:
        return not self._stations.missing

    @property
    def microphone_identity(self) -> str | None:
        return self._stations.identities[self._role] if self._role else None

    def _on_change(self, *_args: object) -> None:
        self.check()

    def check(self) -> None:
        """Bring the interview in line with the room. Safe to call at any time."""
        live = self._stations.having(MICROPHONE_ATTRIBUTE)
        if live and self._role not in live:
            self._listen_to(live[0])
        publication = self._find_microphone() if self._role in live else None
        missing = self._stations.missing
        if publication is None:
            missing.append(MICROPHONE)
        self._runner.on_stations(missing)
        if publication is not None:
            self._gone_since = None
            self._failed.clear()
            self._runner.on_microphone(not publication.muted)
        elif self._gone_since is None:
            self._gone_since = time.monotonic()

    def _listen_to(self, role: RoleType) -> None:
        is_first, self._role = self._role is None, role
        self._session.room_io.set_participant(self._stations.identities[role])
        if not is_first:
            # Half a sentence from the old microphone fits nothing any more
            self._session.clear_user_turn()
            self._runner.on_microphone_moved(role.value)

    def _find_microphone(self) -> rtc.RemoteTrackPublication | None:
        if self._role is None:
            return None
        participant = self._stations.present.get(self._role)
        if participant is None:
            return None
        for publication in participant.track_publications.values():
            if publication.source == rtc.TrackSource.SOURCE_MICROPHONE:
                return publication
        return None

    async def run(self) -> None:
        while not self._runner.is_completed:
            try:
                self.check()
                await self._keep_one_microphone()
            except Exception as exc:
                # Tried again in a moment. The interview waits as long as nobody hears
                logger.warning(
                    "Computers not checked", extra={"error": type(exc).__name__}
                )
            await asyncio.sleep(CHECK_EVERY_S)

    async def _keep_one_microphone(self) -> None:
        present = self._stations.present
        now = time.monotonic()
        if self._gone_since is not None:
            if now - self._gone_since < MICROPHONE_LIMIT_S or not present:
                return
            if self._role in present:
                self._failed.add(self._role)
            role = await self._ask_backend()
            if role is None:
                # None works. Begin again with the first one, because people repair things
                self._failed.clear()
            # The new one gets the same time, and so does the next try
            self._gone_since = time.monotonic()
            self.check()
            return
        live = self._stations.having(MICROPHONE_ATTRIBUTE)
        wishes = [
            role
            for role in self._stations.having(MICROPHONE_WANTED_ATTRIBUTE)
            if role is not self._role
        ]
        if len(live) > 1:
            # One came back with an old permission
            wishes = [role for role in live if role is self._role]
        if wishes and now >= self._next_wish_at and self._runner.is_quiet:
            self._next_wish_at = now + MICROPHONE_LIMIT_S
            await self._ask_backend(wishes[0])
            self.check()

    async def _ask_backend(self, wanted: RoleType | None = None) -> RoleType | None:
        result = await self._source.choose_microphone(
            self._interview_id,
            MicrophoneRequest(
                epoch=self._epoch,
                present=list(self._stations.present),
                failed=sorted(self._failed),
                wanted=wanted,
            ),
        )
        return result.role if result is not None else None
