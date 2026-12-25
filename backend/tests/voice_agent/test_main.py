import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from livekit.agents import AgentSession
from livekit.agents.ipc.mock_room import create_mock_room

from voice_agent import main
from voice_agent.agents import build_agents
from voice_agent.config import AgentSettings, RecorderKind
from voice_agent.contract import LivePlan
from voice_agent.recorder import HttpRecorder, LocalRecorder
from voice_agent.runner import new_id
from voice_agent.timeline import Timeline


def test_interview_id_comes_from_the_job() -> None:
    assert main.read_interview_id("") == "fixture"
    assert main.read_interview_id('{"interview_id": "abc"}') == "abc"


async def test_only_real_interviews_are_sent_to_the_backend(tmp_path: Path) -> None:
    settings = AgentSettings(  # type: ignore[call-arg]
        _env_file=None, RECORDER_DIR=str(tmp_path)
    )
    async with httpx.AsyncClient() as http:
        real = main.create_recorder(settings, "abc", "abc", http)
        assert isinstance(real, HttpRecorder)
        sample = main.create_recorder(settings, "fixture", "abc", http)
        assert isinstance(sample, LocalRecorder)
        settings.RECORDER = RecorderKind.LOCAL
        local = main.create_recorder(settings, "abc", "abc", http)
        assert isinstance(local, LocalRecorder)


async def test_an_unusable_plan_is_reported_as_a_failed_interview(
    tmp_path: Path,
) -> None:
    recorder = LocalRecorder(new_id(), tmp_path)
    await main.refuse_to_start(recorder, "agents: missing")
    event, complete = [
        json.loads(line) for line in recorder.path.read_text().splitlines()
    ]
    assert event["body"]["type"] == "system"
    assert event["body"]["detail"] == "agents: missing"
    assert complete["path"] == "/complete"
    assert complete["body"]["status"] == "failed"
    assert complete["body"]["end_reason"] == "error"


def test_unusable_keys_name_no_values() -> None:
    settings = AgentSettings(  # type: ignore[call-arg]
        _env_file=None,
        LIVEKIT_URL="wss://x",
        LIVEKIT_API_KEY="",
        LIVEKIT_API_SECRET="",
        DEEPGRAM_API_KEY="sk\u2014x",
        OPEN_AI_KEY="hidden",
    )
    assert settings.unusable_keys() == [
        "LIVEKIT_API_KEY",
        "LIVEKIT_API_SECRET",
        "DEEPGRAM_API_KEY",
    ]


async def test_the_candidate_is_followed_by_identity() -> None:
    class Room:
        def __init__(self) -> None:
            self.remote_participants: dict[str, Any] = {"candidate": object()}
            self.handlers: list[Any] = []
            self.events: list[str] = []

        def on(self, event: str, handler: Any) -> None:
            self.events.append(event)
            self.handlers.append(handler)

    class Runner:
        def __init__(self) -> None:
            self.seen: list[str] = []

        def on_candidate_left(self) -> None:
            self.seen.append("left")

        def on_candidate_joined(self) -> None:
            self.seen.append("joined")

        def on_end_requested(self) -> None:
            self.seen.append("end")

    room, runner = Room(), Runner()
    main._follow_candidate(room, "candidate", runner)  # type: ignore[arg-type]
    assert room.events == [
        "participant_disconnected",
        "participant_connected",
        "data_received",
    ]
    room.remote_participants = {"observer": object()}
    room.handlers[0](None)
    room.remote_participants = {"candidate": object()}
    room.handlers[1](None)
    assert runner.seen == ["joined", "left", "joined"]

    # Only the candidate can end the interview
    end = b'{"type": "end_interview"}'
    for sender in (None, "observer", "candidate"):
        participant = SimpleNamespace(identity=sender) if sender else None
        room.handlers[2](SimpleNamespace(data=end, participant=participant))
    assert runner.seen == ["joined", "left", "joined", "end"]


@pytest.mark.parametrize(
    "data", [b"", b"\xff", b"[]", b'"end_interview"', b"{}", b'{"type": "chat"}']
)
def test_other_messages_are_ignored(data: bytes) -> None:
    assert not main.is_end_request(data)


async def test_the_candidate_cannot_reach_livekits_control_channel(
    sample_plan: LivePlan,
) -> None:
    """It would return the interviewers' instructions to anyone who can send data."""
    room = create_mock_room()
    room.reset_mock()
    agents = build_agents(
        sample_plan,
        main.settings,
        on_turn=lambda _: None,
        with_voice=False,
    )
    session: AgentSession[None] = AgentSession(vad=None)
    await main.start_session(session, next(iter(agents.values())), room)
    try:
        topics = [
            call.args[0]
            for method in (
                room.register_byte_stream_handler,
                room.register_text_stream_handler,
                room.local_participant.register_rpc_method,
            )
            for call in method.call_args_list
        ]
        # Audio from just before the connection is the only thing it accepts
        assert set(topics) <= {"lk.agent.pre-connect-audio-buffer"}
    finally:
        await session.aclose()


async def test_the_real_session_uses_flux_and_never_livekit_inference(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from livekit.plugins import silero
    from pydantic import SecretStr

    monkeypatch.setattr(main.settings, "DEEPGRAM_API_KEY", SecretStr("test"))
    session = main.create_session(silero.VAD.load(), Timeline())
    assert session.stt is not None
    assert session.stt.model == "flux-general-en"
    # The runner makes the only model call
    assert session.llm is None
    options = session.options
    assert options.interruption["mode"] == "vad"
    assert options.preemptive_generation["enabled"] is False
    assert options.endpointing["min_delay"] == 0
