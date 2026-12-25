import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from httpx import AsyncClient
from pydantic import SecretStr

from livekit import api
from src.livekit import client as livekit_client
from src.livekit.config import livekit_settings
from src.models import generate_id
from tests.voice_interviews.conftest import APP_ENVIRONMENT, Env, check

PATH = "/api/v1/dev/voice-session"
ORIGIN = {"Origin": "http://localhost:3000"}
SECRET = "test-livekit-secret-0123456789-0123456789"
RUNNING, SUCCESS = api.JobStatus.JS_RUNNING, api.JobStatus.JS_SUCCESS


class FakeLiveKit:
    """Keeps rooms and dispatches in memory, and answers slowly like a real server."""

    def __init__(self) -> None:
        self.room = SimpleNamespace(create_room=self.create_room)
        self.agent_dispatch = SimpleNamespace(
            list_dispatch=self.list_dispatch, create_dispatch=self.create_dispatch
        )
        self.rooms: list[api.CreateRoomRequest] = []
        self.requests: list[api.CreateAgentDispatchRequest] = []
        self.dispatches: dict[str, list[api.AgentDispatch]] = {}
        self.error: Exception | None = None

    async def create_room(self, request: api.CreateRoomRequest) -> None:
        await asyncio.sleep(0)
        if self.error:
            raise self.error
        self.rooms.append(request)

    async def list_dispatch(self, room: str) -> list[api.AgentDispatch]:
        await asyncio.sleep(0)
        return list(self.dispatches.get(room, []))

    async def create_dispatch(self, request: api.CreateAgentDispatchRequest) -> None:
        await asyncio.sleep(0)
        self.requests.append(request)
        self.dispatches.setdefault(request.room, []).append(
            api.AgentDispatch(agent_name=request.agent_name, room=request.room)
        )

    def set_job(self, room: str, status: Any) -> None:
        job = api.Job(state=api.JobState(status=status))
        self.dispatches[room][-1].state.CopyFrom(api.AgentDispatchState(jobs=[job]))


@pytest.fixture
def livekit(monkeypatch: pytest.MonkeyPatch) -> FakeLiveKit:
    fake = FakeLiveKit()
    monkeypatch.setattr(livekit_client, "_api", fake)
    monkeypatch.setattr(livekit_settings, "LIVEKIT_URL", "wss://livekit.test")
    monkeypatch.setattr(livekit_settings, "LIVEKIT_API_KEY", "test-key")
    monkeypatch.setattr(livekit_settings, "LIVEKIT_API_SECRET", SecretStr(SECRET))
    return fake


async def start(client: AsyncClient, body: Any = None, status: int = 200) -> Any:
    return check(await client.post(PATH, headers=ORIGIN, json=body), status)


async def test_sample_interview(client: AsyncClient, livekit: FakeLiveKit) -> None:
    # No body, an empty body and null all start the sample interview, each in its own room
    first = check(await client.post(PATH, headers=ORIGIN), 200)
    second = await start(client, {})
    third = await start(client, {"interview_id": None})
    assert set(first) == {"url", "token", "room"}
    assert first["url"] == "wss://livekit.test"
    assert len({first["room"], second["room"], third["room"]}) == 3
    for request in livekit.requests:
        assert request.agent_name == "verviq-interviewer"
        assert json.loads(request.metadata) == {"interview_id": "fixture"}
        assert request.restart_policy == api.JobRestartPolicy.JRP_NEVER
    assert livekit.rooms[0].max_participants == 3
    # The room outlives the token, and the agent's 60 second wait
    assert livekit.rooms[0].empty_timeout >= 600
    assert livekit.rooms[0].departure_timeout > 60


async def test_token_allows_only_the_microphone_and_messages(
    client: AsyncClient, livekit: FakeLiveKit
) -> None:
    data = await start(client)
    claims = jwt.decode(data["token"], SECRET, algorithms=["HS256"], issuer="test-key")
    assert claims["video"] == {
        "roomJoin": True,
        "room": data["room"],
        "canPublish": True,
        "canPublishSources": ["microphone"],
        "canSubscribe": True,
        "canPublishData": True,
        "canUpdateOwnMetadata": False,
    }
    assert claims["sub"] == "candidate"
    assert claims["exp"] - claims["nbf"] == 600


async def test_origin_is_required(client: AsyncClient, livekit: FakeLiveKit) -> None:
    check(await client.post(PATH), 403)
    assert not livekit.requests


async def test_not_configured(client: AsyncClient) -> None:
    await start(client, status=503)


@pytest.mark.parametrize(
    "error", [TimeoutError(), api.ServerError("internal", "private", status=500)]
)
async def test_livekit_failure(
    client: AsyncClient, livekit: FakeLiveKit, error: Exception
) -> None:
    livekit.error = error
    response = await client.post(PATH, headers=ORIGIN)
    check(response, 503)
    assert "private" not in response.text


async def test_real_interview_never_gets_a_second_agent(
    env: Env, livekit: FakeLiveKit
) -> None:
    interview_id = await env.add_interview()
    body = {"interview_id": interview_id}
    answers = await asyncio.gather(*(start(env.client, body) for _ in range(5)))
    room = f"interview-{interview_id}"
    assert {answer["room"] for answer in answers} == {room}
    assert len(livekit.requests) == 1
    assert json.loads(livekit.requests[0].metadata) == body

    livekit.set_job(room, RUNNING)
    await start(env.client, body)
    assert len(livekit.requests) == 1

    # The agent has left, but the interview has not ended
    livekit.set_job(room, SUCCESS)
    await start(env.client, body)
    assert len(livekit.requests) == 2


async def test_interview_that_cannot_start(env: Env, livekit: FakeLiveKit) -> None:
    await start(env.client, {"interview_id": generate_id()}, 404)
    await start(env.client, {"interview_id": "not-an-id"}, 422)
    for status in ("completed", "failed"):
        interview_id = await env.add_interview(status=status)
        await start(env.client, {"interview_id": interview_id}, 409)
    assert not livekit.requests


@pytest.mark.parametrize(("debug", "exists"), [("true", True), ("false", False)])
def test_route_exists_only_in_debug(debug: str, exists: bool) -> None:
    code = "from src.main import app; print([route.path for route in app.routes])"
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(__file__).parents[2],
        env=os.environ | APP_ENVIRONMENT | {"DEBUG": debug},
        capture_output=True,
        text=True,
        check=True,
    )
    assert (PATH in result.stdout) is exists
    assert "/internal/interviews/{interview_id}/live-plan" in result.stdout


async def test_real_client_is_created_and_closed(
    monkeypatch: pytest.MonkeyPatch, livekit: FakeLiveKit
) -> None:
    """`from livekit import api` must find the installed package, not src/livekit."""
    monkeypatch.setattr(livekit_client, "_api", None)
    created = livekit_client._get_api()
    assert isinstance(created, api.LiveKitAPI)
    await livekit_client.close()
    assert livekit_client._api is None
