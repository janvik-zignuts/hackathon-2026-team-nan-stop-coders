import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from voice_agent.contract import (
    AnswerUpdate,
    EventCreate,
    EventType,
    QuestionCreate,
    QuestionSource,
    Speaker,
    TurnCreate,
)
from voice_agent.recorder import HttpRecorder, LocalRecorder, Recorder
from voice_agent.runner import new_id

INTERVIEW = new_id()
NOW = datetime(2026, 12, 25, tzinfo=UTC)


def turn(seq: int) -> TurnCreate:
    return TurnCreate(
        turn_id=new_id(),
        seq=seq,
        speaker=Speaker.CANDIDATE,
        text=f"turn {seq}",
        interrupted=False,
        started_at=NOW,
        ended_at=NOW,
    )


def question() -> QuestionCreate:
    return QuestionCreate(
        question_id=new_id(),
        round_id=new_id(),
        agent_id=new_id(),
        source=QuestionSource.PROBE,
        text="Why?",
        asked_at=NOW,
    )


def event() -> EventCreate:
    return EventCreate(
        event_id=new_id(), type=EventType.SYSTEM, category="test", detail="", at=NOW
    )


class Backend:
    """Answers with the given statuses in order, and then with 200."""

    def __init__(self, *statuses: int | Exception, delay: float = 0) -> None:
        self.statuses = list(statuses)
        self.delay = delay
        self.requests: list[tuple[str, str, object]] = []

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(self.delay)
        self.requests.append(
            (request.method, request.url.path, json.loads(request.content))
        )
        status = self.statuses.pop(0) if self.statuses else 200
        if isinstance(status, Exception):
            raise status
        return httpx.Response(status, json={})

    @property
    def paths(self) -> list[str]:
        return [
            path.removeprefix(f"/internal/interviews/{INTERVIEW}")
            for _, path, _ in self.requests
        ]


Make = Callable[[Backend], HttpRecorder]


@pytest.fixture
def make(tmp_path: Path) -> Make:
    def build(backend: Backend) -> HttpRecorder:
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(backend), base_url="http://test"
        )
        return HttpRecorder(INTERVIEW, tmp_path, client, retry_delays_s=(0.01, 0.01))

    return build


def unsent(tmp_path: Path) -> list[dict[str, object]]:
    path = tmp_path / f"{INTERVIEW}.unsent.jsonl"
    return (
        [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    )


async def test_order_is_kept_and_turns_are_batched(make: Make, tmp_path: Path) -> None:
    backend = Backend()
    recorder = make(backend)
    asked = question()
    recorder.question(asked)
    for seq in range(3):
        recorder.turn(turn(seq))
    recorder.answer(asked.question_id, AnswerUpdate(answer_text="Yes", answered_at=NOW))
    recorder.turn(turn(3))
    await recorder.aclose()

    assert backend.paths == [
        "/questions",
        "/turns",
        f"/questions/{asked.question_id}/answer",
        "/turns",
    ]
    batch = backend.requests[1][2]
    assert isinstance(batch, list)
    assert [item["seq"] for item in batch] == [0, 1, 2]
    assert unsent(tmp_path) == []


@pytest.mark.parametrize("failure", [500, 503, 429, httpx.ConnectError("down")])
async def test_retry_sends_the_same_ids(
    make: Make, tmp_path: Path, failure: int | Exception
) -> None:
    backend = Backend(failure, failure)
    recorder = make(backend)
    recorder.question(question())
    recorder.event(event())
    await recorder.aclose()

    assert backend.paths == ["/questions"] * 3 + ["/events"]
    bodies = [json.dumps(body) for _, _, body in backend.requests[:3]]
    assert len(set(bodies)) == 1
    assert unsent(tmp_path) == []


async def test_refused_records_are_saved_and_the_rest_continues(
    make: Make, tmp_path: Path
) -> None:
    backend = Backend(422)
    recorder = make(backend)
    recorder.question(question())
    recorder.event(event())
    await recorder.aclose()
    assert backend.paths == ["/questions", "/events"]
    assert [record["path"] for record in unsent(tmp_path)] == ["/questions"]


async def test_nothing_is_lost_or_raised_while_the_backend_is_down(
    make: Make, tmp_path: Path
) -> None:
    recorder = make(Backend(*[httpx.ConnectError("down")] * 50))
    for seq in range(5):
        recorder.question(question())
        recorder.turn(turn(seq))
    await recorder.aclose()
    assert len(unsent(tmp_path)) == 10


async def test_adding_never_waits_and_closing_is_bounded(
    make: Make, tmp_path: Path
) -> None:
    recorder = make(Backend(delay=5))
    loop = asyncio.get_running_loop()
    started = loop.time()
    for seq in range(200):
        recorder.turn(turn(seq))
        recorder.event(event())
    assert loop.time() - started < 0.2
    await asyncio.sleep(0)
    await recorder.aclose(timeout_s=0.1)
    assert loop.time() - started < 1
    assert len(unsent(tmp_path)) == 400

    recorder.event(event())
    await recorder.aclose()


async def test_local_recorder_writes_json_lines(tmp_path: Path) -> None:
    recorder: Recorder = LocalRecorder(INTERVIEW, tmp_path)
    recorder.question(question())
    recorder.turn(turn(0))
    await recorder.aclose()
    records = [
        json.loads(line)
        for line in (tmp_path / f"{INTERVIEW}.jsonl").read_text().splitlines()
    ]
    assert [record["path"] for record in records] == ["/questions", "/turns"]


async def test_a_folder_that_cannot_be_written_never_raises(tmp_path: Path) -> None:
    blocked = tmp_path / "file"
    blocked.write_text("")
    recorder = LocalRecorder(INTERVIEW, blocked)
    recorder.event(event())
    await recorder.aclose()
