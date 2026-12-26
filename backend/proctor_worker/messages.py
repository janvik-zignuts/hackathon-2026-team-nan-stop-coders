"""Short messages to the page of the candidate. Only about things they can fix."""

import json
import logging
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import aiohttp

from livekit import api
from proctor_worker.contract import CandidateMessage, EventType, ScanResult
from voice_agent.contract import ROOM_EVENT_TOPIC

logger = logging.getLogger(__name__)

SAME_WARNING_AFTER_S = 60
WARNINGS = {
    EventType.NO_FACE: "Please keep your face in view.",
    EventType.FACE_NOT_VISIBLE: "Please keep your face in view.",
    EventType.TOO_DARK: "It is too dark to see you. Please turn on a light.",
    EventType.CAMERA_OFF: "Your camera is off. Please turn it on.",
    # The search can be wrong, so these never say that a rule was broken
    EventType.DEVICE: (
        "It looks like there is a phone or another computer in the picture. If you are "
        "not using it for this interview, please put it away."
    ),
    EventType.MULTIPLE_PEOPLE: (
        "It looks like someone else is in the picture. Please be alone in the room."
    ),
}


class Messenger:
    def __init__(
        self, livekit: api.LiveKitAPI, *, interview_id: str, room: str, identity: str
    ) -> None:
        self._livekit = livekit
        self._interview_id = interview_id
        self._room = room
        self._identity = identity
        self._sent_at: dict[str, float] = {}

    async def warn(self, kind: EventType) -> None:
        text = WARNINGS.get(kind)
        now = time.monotonic()
        if text is None or now - self._sent_at.get(text, -1e9) < SAME_WARNING_AFTER_S:
            return
        self._sent_at[text] = now
        await self._send(CandidateMessage.WARNING, {"code": kind, "text": text})

    async def tell_scan_result(self, result: ScanResult) -> None:
        await self._send(
            CandidateMessage.SCAN_COMPLETED, result.model_dump(mode="json")
        )

    async def _send(self, kind: CandidateMessage, payload: dict[str, Any]) -> None:
        message = {
            "v": 1,
            "id": str(uuid.uuid4()),
            "interview_id": self._interview_id,
            "type": kind,
            "sender": "proctor",
            "at": datetime.now(UTC).isoformat(),
            "seq": 0,
            "payload": payload,
        }
        try:
            await self._livekit.room.send_data(
                api.SendDataRequest(
                    room=self._room,
                    data=json.dumps(message).encode(),
                    kind=api.DataPacket.Kind.RELIABLE,
                    destination_identities=[self._identity],
                    topic=ROOM_EVENT_TOPIC,
                )
            )
        except (api.ServerError, aiohttp.ClientError, TimeoutError) as exc:
            # A help for the candidate, never needed for the event itself
            logger.warning("Message not sent: %s", type(exc).__name__)
