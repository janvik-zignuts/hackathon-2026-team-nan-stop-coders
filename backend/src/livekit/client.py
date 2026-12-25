"""The only place that calls LiveKit."""

import asyncio
import logging
from weakref import WeakValueDictionary

import aiohttp

from livekit import api
from src.livekit.config import livekit_settings
from src.livekit.constants import (
    DEPARTURE_TIMEOUT_SECONDS,
    EMPTY_TIMEOUT_SECONDS,
    MAX_PARTICIPANTS,
    MICROPHONE,
    START_TIMEOUT_SECONDS,
    TOKEN_LIFETIME,
)
from src.livekit.exceptions import LiveKitNotConfiguredError, LiveKitUnavailableError

logger = logging.getLogger(__name__)

_api: api.LiveKitAPI | None = None
# Two requests for one room wait for each other, so they cannot both send an agent.
# This works inside one process, which is how the API runs
_room_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()


def _check_configured() -> None:
    if not (
        livekit_settings.LIVEKIT_URL
        and livekit_settings.LIVEKIT_API_KEY
        and livekit_settings.LIVEKIT_API_SECRET.get_secret_value()
    ):
        raise LiveKitNotConfiguredError


def _get_api() -> api.LiveKitAPI:
    # Created on first use, because it needs a running event loop
    global _api
    _check_configured()
    if _api is None:
        _api = api.LiveKitAPI(
            livekit_settings.LIVEKIT_URL,
            livekit_settings.LIVEKIT_API_KEY,
            livekit_settings.LIVEKIT_API_SECRET.get_secret_value(),
        )
    return _api


def _is_active(dispatch: api.AgentDispatch) -> bool:
    if dispatch.agent_name != livekit_settings.LIVEKIT_AGENT_NAME or dispatch.state.deleted_at:
        return False
    jobs = dispatch.state.jobs
    # No job yet means that the agent is still being called
    return not jobs or any(
        job.state.status in (api.JobStatus.JS_PENDING, api.JobStatus.JS_RUNNING)
        for job in jobs
    )


async def open_room_with_agent(room: str, metadata: str) -> None:
    """Create the room, or reuse it, and make sure that exactly one agent is sent to it."""
    livekit = _get_api()
    lock = _room_locks.setdefault(room, asyncio.Lock())
    async with lock:
        try:
            async with asyncio.timeout(START_TIMEOUT_SECONDS):
                # LiveKit returns the existing room when the name is already in use
                await livekit.room.create_room(
                    api.CreateRoomRequest(
                        name=room,
                        empty_timeout=EMPTY_TIMEOUT_SECONDS,
                        departure_timeout=DEPARTURE_TIMEOUT_SECONDS,
                        max_participants=MAX_PARTICIPANTS,
                    )
                )
                dispatches = await livekit.agent_dispatch.list_dispatch(room)
                if any(_is_active(dispatch) for dispatch in dispatches):
                    return
                await livekit.agent_dispatch.create_dispatch(
                    api.CreateAgentDispatchRequest(
                        agent_name=livekit_settings.LIVEKIT_AGENT_NAME,
                        room=room,
                        metadata=metadata,
                        # A restarted agent would begin the interview again. It could also
                        # come back after we already sent a new one
                        restart_policy=api.JobRestartPolicy.JRP_NEVER,
                    )
                )
        except (api.ServerError, aiohttp.ClientError, TimeoutError) as exc:
            reason = (
                exc.code if isinstance(exc, api.ServerError) else type(exc).__name__
            )
            logger.warning("LiveKit request failed: %s", reason)
            raise LiveKitUnavailableError from exc


def create_join_token(room: str, identity: str) -> str:
    """Let one person join this room, speak, listen and ask to end the call."""
    _check_configured()
    return (
        api.AccessToken(
            livekit_settings.LIVEKIT_API_KEY,
            livekit_settings.LIVEKIT_API_SECRET.get_secret_value(),
        )
        .with_identity(identity)
        .with_ttl(TOKEN_LIFETIME)
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room,
                can_publish=True,
                can_publish_sources=[MICROPHONE],
                can_subscribe=True,
                # Only for the end_interview message. The agent ignores all other data
                can_publish_data=True,
                can_update_own_metadata=False,
            )
        )
        .to_jwt()
    )


async def close() -> None:
    global _api
    if _api is not None:
        await _api.aclose()
        _api = None
