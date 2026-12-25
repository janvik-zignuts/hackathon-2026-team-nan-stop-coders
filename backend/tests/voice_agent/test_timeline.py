import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from livekit.plugins import deepgram

from voice_agent.openai_client import create_openai_client
from voice_agent.report import build_turns, load, render
from voice_agent.speech_to_text import FluxSTT
from voice_agent.timeline import Timeline

ANSWER = json.dumps(
    {
        "id": "1",
        "object": "chat.completion",
        "created": 1,
        "model": "test",
        "choices": [
            {
                "index": 0,
                "finish_reason": "stop",
                "message": {"role": "assistant", "content": "Hi"},
            }
        ],
    }
)


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "records" / "timeline-1.jsonl"


def test_moments_are_written_at_once(path: Path) -> None:
    timeline = Timeline(path)
    timeline.mark("turn", at=5.0, words=3)
    assert load(path) == [{"name": "turn", "at": 5.0, "words": 3}]
    timeline.close()
    timeline.mark("late")
    assert len(load(path)) == 1


def test_measuring_never_breaks_an_interview(tmp_path: Path) -> None:
    Timeline().mark("nothing")
    blocked = tmp_path / "file"
    blocked.write_text("")
    Timeline(blocked / "timeline.jsonl").mark("turn")


async def test_flux_turn_events_are_reported(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fails when a new plugin version renames the method that we rely on."""
    handled: list[str] = []

    class FakeStream:
        def _process_stream_event(self, data: dict[str, Any]) -> None:
            handled.append(data["event"])

    assert callable(deepgram.SpeechStreamv2._process_stream_event)
    monkeypatch.setattr(deepgram.STTv2, "stream", lambda self, **_: FakeStream())
    heard: list[str] = []

    class Listener:
        def on_turn_started(self) -> None:
            heard.append("started")

        def on_early_end(self, text: str) -> None:
            heard.append(text)

        def on_turn_resumed(self) -> None:
            heard.append("resumed")

        def on_turn_ended(self) -> None:
            heard.append("ended")

    timeline = Timeline(path)
    stream = FluxSTT(timeline=timeline, listener=Listener(), api_key="test").stream()
    words = [{"word": "private", "end": 1.5}]
    for event in ("Update", "EagerEndOfTurn", "EndOfTurn"):
        stream._process_stream_event(
            {
                "type": "TurnInfo",
                "event": event,
                "transcript": "private",
                "words": words,
                "audio_window_end": 2.0,
                "end_of_turn_confidence": 0.7,
            }
        )
    assert handled == ["Update", "EagerEndOfTurn", "EndOfTurn"]
    assert [event["event"] for event in load(path)] == ["eager_end", "end_of_turn"]
    assert heard == ["private", "ended"]
    assert load(path)[0]["quiet_s"] == 0.5
    assert "private" not in path.read_text()


@pytest.fixture
async def address() -> AsyncIterator[str]:
    """A local server that keeps connections open, like OpenAI."""

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while head := await reader.readuntil(b"\r\n\r\n"):
                length = next(
                    int(line.split(b":")[1])
                    for line in head.split(b"\r\n")
                    if line.lower().startswith(b"content-length")
                )
                await reader.readexactly(length)
                writer.write(
                    b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                    b"openai-processing-ms: 12\r\n"
                    + f"Content-Length: {len(ANSWER)}\r\n\r\n{ANSWER}".encode()
                )
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    yield f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}/v1"
    server.close()


async def test_openai_calls_show_what_was_sent(path: Path, address: str) -> None:
    client = create_openai_client("test", Timeline(path)).with_options(
        base_url=address
    )
    for _ in range(2):
        await client.chat.completions.create(
            model="some-model",
            messages=[{"role": "user", "content": "private"}],
            reasoning_effort="none",
        )
    await client.close()

    events = load(path)
    names = ["llm_start", "llm_first_byte", "llm_end"]
    assert [event["name"] for event in events] == names * 2
    assert events[0]["model"] == "some-model"
    assert events[0]["effort"] == "none"
    assert events[1]["server_ms"] == "12"
    # The second call uses the connection of the first
    assert [event["new_connection"] for event in events[1::3]] == [True, False]
    assert "private" not in path.read_text()


def example() -> list[dict[str, Any]]:
    """One answer with an early call, then a silence and a handover."""

    def at(seconds: float, name: str, **values: object) -> dict[str, Any]:
        return {"name": name, "at": seconds, **values}

    return [
        at(0, "settings", eot_threshold=0.8),
        at(1, "ask", source="planned"),
        at(8, "candidate_state", state="listening"),
        at(9.5, "stt", event="eager_end", confidence=0.5),
        at(9.5, "early_call"),
        at(9.5, "llm_start", call=1, purpose="turn", model="m", effort="none"),
        at(
            9.9,
            "llm_first_byte",
            call=1,
            new_connection=False,
            connect_ms=None,
            server_ms="300",
        ),
        at(10, "stt", event="end_of_turn", confidence=0.6),
        at(10, "turn", ended_at=8.0, words=9),
        at(10, "early_call_used", ahead_ms=500),
        at(
            10.2,
            "decision",
            source="fallback",
            early=True,
            category="answer",
            verdict="none",
            action="next",
            elapsed_ms=200,
            timed_out=True,
        ),
        at(10.3, "speech", kind="fixed"),
        at(
            10.4,
            "llm_usage",
            purpose="turn",
            input_tokens=1500,
            cached_tokens=1024,
            output_tokens=50,
        ),
        at(10.4, "llm_end", call=1, new_connection=False, connect_ms=None),
        at(10.8, "agent_state", state="speaking"),
        at(
            14,
            "tts",
            agent="Ananya",
            started_at=10.3,
            first_audio_at=10.7,
            connect_ms=0,
            new_connection=False,
        ),
        at(15, "agent_state", state="listening"),
        at(27, "silence", waited_s=12.0, limit_s=12.0, since_words_s=17.0),
        at(27, "silence_action", action="offer to repeat"),
        at(30, "handoff", to="Rohan"),
        at(31, "agent_state", state="speaking"),
        at(40, "ended", reason="completed"),
    ]


def test_the_report_splits_a_turn_into_stages() -> None:
    (turn,) = build_turns(example())
    assert (turn.felt, turn.reply, turn.wait_for_end) == (2800, 800, 2000)
    assert (turn.decision, turn.speech, turn.voice_first_byte) == (200, 600, 400)
    assert turn.source == "fallback, early"
    assert turn.outcome == "answer/next TIMEOUT"


def test_the_report_explains_prompts_and_timeouts() -> None:
    text = render(example())
    assert "timeouts: 1" in text
    assert "Started early: 1, used: 1" in text
    assert "offer to repeat" in text
    assert "came 500 ms (median) before the end, in 1 of 1 turns" in text
    assert "not by the threshold: 1 of 1" in text
    # One fallback in one decision, and 16 seconds before the handover
    assert text.count("FAIL") == 2 + text.count("FAILED")


def test_the_report_reads_the_last_interview_of_a_server_log(path: Path) -> None:
    old = json.dumps({"name": "settings", "at": 1})
    new = [json.dumps(event) for event in example()]
    path.parent.mkdir()
    path.write_text(
        "\n".join(
            ["Starting", f"12:00 TIMELINE {old}"]
            + [f"12:01 worker TIMELINE {line}" for line in new]
        )
    )
    assert load(path) == example()


def test_a_run_that_was_cut_off_can_be_read() -> None:
    events = example()
    for length in range(1, len(events)):
        assert render(events[:length])
