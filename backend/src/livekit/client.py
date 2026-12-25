"""The only place that calls LiveKit."""

import asyncio
import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from weakref import WeakValueDictionary

import aiohttp
from google.protobuf.json_format import ParseError

from livekit import api
from src.live_view.config import live_view_settings
from src.livekit.config import livekit_settings
from src.livekit.constants import (
    CALL_MAX_AGE,
    CAMERA,
    DEPARTURE_TIMEOUT_SECONDS,
    EMPTY_TIMEOUT_SECONDS,
    IN_PERSON_DEPARTURE_TIMEOUT_SECONDS,
    MAX_IN_PERSON_PARTICIPANTS,
    MAX_PARTICIPANTS,
    MICROPHONE,
    NOT_FOUND,
    SCREEN_SHARE,
    SCREEN_SHARE_AUDIO,
    START_TIMEOUT_SECONDS,
    STATION_TOKEN_LIFETIME,
    TOKEN_LIFETIME,
    TOO_MANY_REQUESTS,
    VIEWER_TOKEN_LIFETIME,
    WEBHOOK_MAX_AGE,
    EgressState,
)
from src.livekit.exceptions import (
    LiveKitLimitError,
    LiveKitNotConfiguredError,
    LiveKitUnavailableError,
    LiveKitWebhookNotValidError,
)
from src.livekit.schemas import EgressReport, RoomWebhook, S3Target

logger = logging.getLogger(__name__)

_api: api.LiveKitAPI | None = None
# Two requests for one room wait for each other, so they cannot both send an agent.
# This works inside one process, which is how the API runs
_room_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()


def check_configured() -> None:
    """Refuse before anything is saved, when this server has no LiveKit settings."""
    if not (
        livekit_settings.LIVEKIT_URL
        and livekit_settings.LIVEKIT_API_KEY
        and livekit_settings.LIVEKIT_API_SECRET.get_secret_value()
    ):
        raise LiveKitNotConfiguredError


def _get_api() -> api.LiveKitAPI:
    # Created on first use, because it needs a running event loop
    global _api
    check_configured()
    if _api is None:
        _api = api.LiveKitAPI(
            livekit_settings.LIVEKIT_URL,
            livekit_settings.LIVEKIT_API_KEY,
            livekit_settings.LIVEKIT_API_SECRET.get_secret_value(),
        )
    return _api


def _is_active(dispatch: api.AgentDispatch) -> bool:
    if (
        dispatch.agent_name != livekit_settings.LIVEKIT_AGENT_NAME
        or dispatch.state.deleted_at
    ):
        return False
    jobs = dispatch.state.jobs
    if not jobs:
        # The agent is still being called. When none was running, no job ever comes, so
        # after a while the next join has to call again
        called_at = _to_time(dispatch.state.created_at)
        return called_at is not None and datetime.now(UTC) - called_at < CALL_MAX_AGE
    return any(
        job.state.status in (api.JobStatus.JS_PENDING, api.JobStatus.JS_RUNNING)
        for job in jobs
    )


@asynccontextmanager
async def _calling() -> AsyncIterator[None]:
    """Limit the time of a call and translate its errors."""
    try:
        async with asyncio.timeout(START_TIMEOUT_SECONDS):
            yield
    except (api.ServerError, aiohttp.ClientError, TimeoutError) as exc:
        reason = exc.code if isinstance(exc, api.ServerError) else type(exc).__name__
        logger.warning("LiveKit request failed: %s", reason)
        if reason == TOO_MANY_REQUESTS:
            raise LiveKitLimitError from exc
        raise LiveKitUnavailableError from exc


async def _create_room(
    livekit: api.LiveKitAPI, room: str, *, is_in_person: bool = False
) -> None:
    places = MAX_IN_PERSON_PARTICIPANTS if is_in_person else MAX_PARTICIPANTS
    # LiveKit returns the existing room when the name is already in use
    await livekit.room.create_room(
        api.CreateRoomRequest(
            name=room,
            empty_timeout=EMPTY_TIMEOUT_SECONDS,
            departure_timeout=(
                IN_PERSON_DEPARTURE_TIMEOUT_SECONDS
                if is_in_person
                else DEPARTURE_TIMEOUT_SECONDS
            ),
            max_participants=places + live_view_settings.LIVE_VIEW_MAX_VIEWERS,
        )
    )


async def open_room(room: str) -> None:
    """Create the room, or reuse it, without an agent."""
    livekit = _get_api()
    async with _calling():
        await _create_room(livekit, room)


async def open_room_with_agent(
    room: str, metadata: str, *, is_in_person: bool = False
) -> None:
    """Create the room, or reuse it, and make sure that exactly one agent is sent to it."""
    livekit = _get_api()
    lock = _room_locks.setdefault(room, asyncio.Lock())
    async with lock, _calling():
        await _create_room(livekit, room, is_in_person=is_in_person)
        dispatches = await livekit.agent_dispatch.list_dispatch(room)
        if any(_is_active(dispatch) for dispatch in dispatches):
            return
        for dispatch in dispatches:
            # A call that nobody answered. Without this, a late answer sends a second agent
            if not dispatch.state.jobs and not dispatch.state.deleted_at:
                await livekit.agent_dispatch.delete_dispatch(dispatch.id, room)
        await livekit.agent_dispatch.create_dispatch(
            api.CreateAgentDispatchRequest(
                agent_name=livekit_settings.LIVEKIT_AGENT_NAME,
                room=room,
                metadata=metadata,
                # After a crash we send a new one ourselves, once its lease has ended.
                # A second one from LiveKit would only be refused
                restart_policy=api.JobRestartPolicy.JRP_NEVER,
            )
        )


def _to_time(nanoseconds: int) -> datetime | None:
    return datetime.fromtimestamp(nanoseconds / 1e9, UTC) if nanoseconds else None


_EGRESS_STATES = {
    api.EgressStatus.EGRESS_STARTING: EgressState.STARTING,
    api.EgressStatus.EGRESS_ACTIVE: EgressState.ACTIVE,
    api.EgressStatus.EGRESS_ENDING: EgressState.ENDING,
    api.EgressStatus.EGRESS_COMPLETE: EgressState.COMPLETE,
    api.EgressStatus.EGRESS_FAILED: EgressState.FAILED,
    api.EgressStatus.EGRESS_ABORTED: EgressState.FAILED,
    api.EgressStatus.EGRESS_LIMIT_REACHED: EgressState.LIMIT_REACHED,
}


def _read_egress(info: api.EgressInfo) -> EgressReport:
    file = info.file_results[0] if info.file_results else None
    return EgressReport(
        provider_id=info.egress_id,
        room=info.room_name,
        state=_EGRESS_STATES.get(info.status, EgressState.FAILED),
        key=file.filename if file else None,
        duration_ms=file.duration // 1_000_000 if file else None,
        size=file.size if file else None,
        # The file starts a moment after the request, and offsets count from the file
        started_at=_to_time((file.started_at if file else 0) or info.started_at),
        ended_at=_to_time(info.ended_at),
    )


async def start_recording(
    room: str,
    *,
    key: str,
    is_video: bool,
    video_height: int,
    video_kbps: int,
    target: S3Target,
) -> EgressReport:
    """Record the whole room, so the candidate and every interviewer are in one file.

    LiveKit writes the file itself, to S3-compatible storage. It has no Cloudinary
    output.
    """
    livekit = _get_api()
    output = api.EncodedFileOutput(
        file_type=api.EncodedFileType.MP4 if is_video else api.EncodedFileType.OGG,
        filepath=key,
        # The manifest would be a second file that nobody deletes
        disable_manifest=True,
        s3=api.S3Upload(
            access_key=target.access_key,
            secret=target.secret,
            region=target.region,
            endpoint=target.endpoint,
            bucket=target.bucket,
            force_path_style=True,
        ),
    )
    request = api.RoomCompositeEgressRequest(
        room_name=room,
        # The shared screen is large when there is one, with the camera beside it
        layout="speaker",
        audio_only=not is_video,
        file_outputs=[output],
    )
    if is_video:
        request.advanced.CopyFrom(
            api.EncodingOptions(
                width=round(video_height * 16 / 9 / 2) * 2,
                height=video_height,
                framerate=15,
                video_bitrate=video_kbps,
                audio_bitrate=64,
            )
        )
    async with _calling():
        return _read_egress(await livekit.egress.start_room_composite_egress(request))


async def stop_recording(provider_id: str) -> None:
    livekit = _get_api()
    async with _calling():
        await livekit.egress.stop_egress(api.StopEgressRequest(egress_id=provider_id))


async def get_recording(provider_id: str) -> EgressReport | None:
    livekit = _get_api()
    async with _calling():
        found = await livekit.egress.list_egress(
            api.ListEgressRequest(egress_id=provider_id)
        )
    return _read_egress(found.items[0]) if found.items else None


async def close_room(room: str) -> None:
    livekit = _get_api()
    async with _calling():
        await livekit.room.delete_room(api.DeleteRoomRequest(room=room))


def read_webhook(body: bytes, authorization: str) -> RoomWebhook:
    """Check the signature, the hash of the body and the age, then read the event."""
    check_configured()
    verifier = api.TokenVerifier(
        livekit_settings.LIVEKIT_API_KEY,
        livekit_settings.LIVEKIT_API_SECRET.get_secret_value(),
    )
    try:
        event = api.WebhookReceiver(verifier).receive(body.decode(), authorization)
    except ParseError as exc:
        raise LiveKitWebhookNotValidError from exc
    except Exception as exc:
        # The SDK raises a plain Exception when the hash does not match
        logger.warning("LiveKit webhook refused: %s", type(exc).__name__)
        raise LiveKitWebhookNotValidError from exc
    sent_at = datetime.fromtimestamp(event.created_at, UTC)
    if abs(datetime.now(UTC) - sent_at) > WEBHOOK_MAX_AGE:
        raise LiveKitWebhookNotValidError
    has_egress = event.HasField("egress_info")
    return RoomWebhook(
        event=event.event,
        room=event.room.name,
        egress=_read_egress(event.egress_info) if has_egress else None,
    )


def create_join_token(room: str, identity: str) -> str:
    """Let one person join this room, speak, listen, share and write."""
    check_configured()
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
                can_publish_sources=[
                    MICROPHONE,
                    CAMERA,
                    SCREEN_SHARE,
                    SCREEN_SHARE_AUDIO,
                ],
                can_subscribe=True,
                # Chat and page events. The agent checks each one, and trusts none for state
                can_publish_data=True,
                can_update_own_metadata=False,
            )
        )
        .to_jwt()
    )


def create_station_token(
    room: str, identity: str, *, attributes: Mapping[str, str], has_microphone: bool
) -> str:
    """Let one computer of an in-person interview join. Only one of them may speak."""
    check_configured()
    return (
        api.AccessToken(
            livekit_settings.LIVEKIT_API_KEY,
            livekit_settings.LIVEKIT_API_SECRET.get_secret_value(),
        )
        .with_identity(identity)
        .with_ttl(STATION_TOKEN_LIFETIME)
        .with_attributes(dict(attributes))
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room,
                can_publish=has_microphone,
                can_publish_sources=[MICROPHONE] if has_microphone else [],
                can_subscribe=True,
                can_publish_data=True,
                can_update_own_metadata=False,
            )
        )
        .to_jwt()
    )


async def set_station(
    room: str, identity: str, *, attributes: Mapping[str, str], has_microphone: bool
) -> None:
    """Change what one computer may do during the call.

    One that is not in the room is no problem: its next token has the same values.
    """
    livekit = _get_api()
    async with _calling():
        try:
            await livekit.room.update_participant(
                api.UpdateParticipantRequest(
                    room=room,
                    identity=identity,
                    permission=api.ParticipantPermission(
                        can_subscribe=True,
                        can_publish=has_microphone,
                        can_publish_sources=(
                            [api.TrackSource.MICROPHONE] if has_microphone else []
                        ),
                        can_publish_data=True,
                        can_update_metadata=False,
                    ),
                    attributes=dict(attributes),
                )
            )
        except api.ServerError as exc:
            if exc.code != NOT_FOUND:
                raise


def get_candidate_identity(session_id: str) -> str:
    return f"candidate-{session_id}"


def create_viewer_token(room: str, identity: str) -> str:
    """Let one person watch this room unseen. They cannot speak, write or show anything."""
    check_configured()
    return (
        api.AccessToken(
            livekit_settings.LIVEKIT_API_KEY,
            livekit_settings.LIVEKIT_API_SECRET.get_secret_value(),
        )
        .with_identity(identity)
        .with_ttl(VIEWER_TOKEN_LIFETIME)
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room,
                hidden=True,
                can_subscribe=True,
                can_publish=False,
                can_publish_data=False,
                can_update_own_metadata=False,
            )
        )
        .to_jwt()
    )


async def remove_participant(room: str, identity: str) -> None:
    """Take one person out of the room. Someone who left already is no problem."""
    livekit = _get_api()
    async with _calling():
        try:
            await livekit.room.remove_participant(
                api.RoomParticipantIdentity(room=room, identity=identity)
            )
        except api.ServerError as exc:
            if exc.code != NOT_FOUND:
                raise


async def close() -> None:
    global _api
    if _api is not None:
        await _api.aclose()
        _api = None
