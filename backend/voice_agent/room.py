"""Messages between the candidate's page and the agent, inside the LiveKit room.

Messages from the page are wishes, never facts about the interview: the agent checks who
sent them and what they hold, and decides itself what happens.
"""

import logging
from collections import deque
from collections.abc import Callable, Collection
from typing import Any

from pydantic import ValidationError

from livekit import rtc
from voice_agent.contract import (
    ROOM_EVENT_TOPIC,
    EndReason,
    PlanAgent,
    RoomEvent,
    RoomEventType,
)
from voice_agent.ids import new_id, utc_now

logger = logging.getLogger(__name__)

FROM_PAGE = frozenset(
    {
        RoomEventType.READY,
        RoomEventType.CHAT,
        RoomEventType.TYPING,
        RoomEventType.VISIBILITY,
        RoomEventType.PAUSE,
        RoomEventType.RESUME,
        RoomEventType.END,
        RoomEventType.SPEAKING_MUTED,
    }
)
SEEN_LIMIT = 500
MAX_BYTES = 16_000


class RoomPublisher:
    """Tells the page what is going on: attributes for the state now, events for changes.

    Attributes reach a page that joins later. Events do not, so the page asks for the
    whole state with `candidate.ready`.
    """

    def __init__(self, room: rtc.Room, interview_id: str) -> None:
        self._room = room
        self._interview_id = interview_id
        self._seq = 0

    async def speaker(self, agent: PlanAgent) -> None:
        attributes = {
            "verviq.agent_id": agent.agent_id,
            "verviq.display_name": agent.display_name,
            "verviq.role_type": agent.role_type.value,
        }
        await self._set(attributes)
        await self.send(
            RoomEventType.AGENT_CHANGED,
            {
                "agent_id": agent.agent_id,
                "display_name": agent.display_name,
                "role_type": agent.role_type.value,
            },
        )

    async def participant(
        self, participant_id: str, name: str, *, is_moderator: bool
    ) -> None:
        """Who speaks now in a group discussion."""
        await self._set(
            {
                "verviq.agent_id": participant_id,
                "verviq.display_name": name,
                "verviq.role_type": "moderator" if is_moderator else "participant",
                "verviq.gd.speaker_id": participant_id,
                "verviq.gd.is_moderator": str(is_moderator).lower(),
            }
        )
        await self.send(
            RoomEventType.GD_SPEAKER,
            {
                "speaker_id": participant_id,
                "display_name": name,
                "is_moderator": is_moderator,
            },
        )

    async def stage(self, stage: str, *, phase: str = "", topic: str = "") -> None:
        """Which part of the call it is: `discussion` or `interview`."""
        await self._set(
            {
                "verviq.stage": stage,
                "verviq.gd.phase": phase,
                "verviq.gd.topic": topic,
            }
        )

    async def recording(self, state: str) -> None:
        await self._set({"verviq.recording": state})
        await self.send(RoomEventType.RECORDING, {"state": state})

    async def ended(self, reason: EndReason) -> None:
        await self._set({"verviq.ended": reason.value})
        await self.send(RoomEventType.COMPLETED, {"reason": reason.value})

    async def error(self, message: str) -> None:
        await self._set({"verviq.error": message})
        await self.send(RoomEventType.ERROR, {"message": message})

    async def send(self, type_: RoomEventType, payload: dict[str, Any]) -> None:
        self._seq += 1
        try:
            event = RoomEvent(
                id=new_id(),
                interview_id=self._interview_id,
                type=type_,
                sender="agent",
                at=utc_now(),
                seq=self._seq,
                payload=payload,
            )
            await self._room.local_participant.publish_data(
                event.model_dump_json(), reliable=True, topic=ROOM_EVENT_TOPIC
            )
        except Exception as exc:
            # The page is less informative, but the interview can go on
            logger.warning(
                "Room event not sent",
                extra={"type": type_.value, "error": type(exc).__name__},
            )

    async def _set(self, attributes: dict[str, str]) -> None:
        try:
            await self._room.local_participant.set_attributes(attributes)
        except Exception as exc:
            logger.warning(
                "Room status not published", extra={"error": type(exc).__name__}
            )


class PageEvents:
    """Reads the messages of one candidate and drops everything else."""

    def __init__(self, interview_id: str, identity: str) -> None:
        self._interview_id = interview_id
        self._identity = identity
        self._seen: deque[str] = deque(maxlen=SEEN_LIMIT)

    def read(self, packet: rtc.DataPacket) -> RoomEvent | None:
        sender = packet.participant.identity if packet.participant else None
        if (
            sender is None
            or not self._knows(sender)
            or packet.topic != ROOM_EVENT_TOPIC
        ):
            return None
        if len(packet.data) > MAX_BYTES:
            logger.warning("Page event too large")
            return None
        try:
            event = RoomEvent.model_validate_json(packet.data)
        except ValidationError:
            logger.warning("Page event not valid")
            return None
        if (
            event.type not in FROM_PAGE
            or event.interview_id != self._interview_id
            or not self._allows(sender, event.type)
        ):
            return None
        # A chat message that is sent again gets its receipt again, so the runner
        # handles those itself
        if event.type is not RoomEventType.CHAT:
            if event.id in self._seen:
                return None
            self._seen.append(event.id)
        return event

    def _knows(self, sender: str) -> bool:
        return sender == self._identity

    def _allows(self, _sender: str, _type: RoomEventType) -> bool:
        return True


# In person, the candidate can write on any computer. They answer, pause and end where
# the microphone is
FROM_ANY_STATION = frozenset(
    {RoomEventType.READY, RoomEventType.CHAT, RoomEventType.TYPING}
)


class StationEvents(PageEvents):
    """Reads the messages of the computers of an in-person interview."""

    def __init__(
        self,
        interview_id: str,
        identities: Collection[str],
        microphone_identity: Callable[[], str | None],
    ) -> None:
        super().__init__(interview_id, "")
        self._identities = frozenset(identities)
        self._microphone_identity = microphone_identity

    def _knows(self, sender: str) -> bool:
        return sender in self._identities

    def _allows(self, sender: str, type_: RoomEventType) -> bool:
        if type_ is RoomEventType.VISIBILITY:
            # These are computers of the company, so a hidden page says nothing
            return False
        return type_ in FROM_ANY_STATION or sender == self._microphone_identity()
