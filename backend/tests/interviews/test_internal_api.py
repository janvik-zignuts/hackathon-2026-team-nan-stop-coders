import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import func, select

from src.config import settings
from src.interviews.models import (
    Interview,
    InterviewEvent,
    InterviewPlanItem,
    InterviewQuestion,
    TranscriptTurn,
)
from src.models import generate_id
from tests.interviews.conftest import Env, check, sample_plan

NOW = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)
LATENCY = {
    "turns": 5,
    "avg_ms": 900,
    "p95_ms": 1500,
    "max_ms": 1600,
    "decision_timeouts": 1,
}


def url(interview_id: str, path: str) -> str:
    return f"/internal/interviews/{interview_id}/{path}"


def question(**values: Any) -> dict[str, Any]:
    round_ = sample_plan("")["rounds"][0]
    return {
        "question_id": generate_id(),
        "round_id": round_["round_id"],
        "agent_id": round_["lead_agent_id"],
        "plan_item_id": round_["items"][0]["plan_item_id"],
        "source": "bank",
        "text": "Please introduce yourself.",
        "asked_at": NOW.isoformat(),
    } | values


def turn(seq: int, **values: Any) -> dict[str, Any]:
    return {
        "turn_id": generate_id(),
        "seq": seq,
        "speaker": "candidate",
        "text": "Hello",
        "interrupted": False,
        "started_at": NOW.isoformat(),
        "ended_at": NOW.isoformat(),
    } | values


def event(**values: Any) -> dict[str, Any]:
    return {
        "event_id": generate_id(),
        "type": "guardrail",
        "category": "manipulation",
        "detail": "Refused",
        "at": NOW.isoformat(),
    } | values


def ending(**values: Any) -> dict[str, Any]:
    return {
        "status": "completed",
        "end_reason": "completed",
        "ended_at": NOW.isoformat(),
        "latency_summary": LATENCY,
    } | values


async def load(env: Env, model: Any, record_id: str) -> Any:
    async with env.factory() as session:
        return await session.get(model, record_id)


async def count(env: Env, model: Any, interview_id: str) -> int:
    async with env.factory() as session:
        query = select(func.count()).where(model.interview_id == interview_id)
        return await session.scalar(query) or 0


# Access


@pytest.mark.parametrize("header", [None, "Bearer wrong", "Basic test-service-token"])
async def test_wrong_token_is_refused(client: AsyncClient, header: str | None) -> None:
    headers = {"Authorization": header} if header else {}
    check(await client.get(url(generate_id(), "live-plan"), headers=headers), 401)
    check(
        await client.post(url(generate_id(), "events"), headers=headers, json=event()),
        401,
    )


@pytest.mark.parametrize("header", ["Bearer ", "Bearer x", "Bearer test-service-token"])
async def test_empty_setting_refuses_everyone(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, header: str
) -> None:
    monkeypatch.setattr(settings, "INTERNAL_SERVICE_TOKEN", SecretStr(""))
    response = await client.get(
        url(generate_id(), "live-plan"), headers={"Authorization": header}
    )
    check(response, 401)


async def test_unknown_interview(env: Env) -> None:
    missing = generate_id()
    other = generate_id()
    http = env.client
    answer = {"answer_text": "x", "answered_at": NOW.isoformat()}
    check(await http.get(url(missing, "live-plan")), 404)
    check(await http.post(url(missing, "questions"), json=question()), 404)
    check(await http.patch(url(missing, f"questions/{other}/answer"), json=answer), 404)
    check(
        await http.patch(url(missing, f"plan-items/{other}"), json={"status": "asked"}),
        404,
    )
    check(await http.post(url(missing, "turns"), json=[turn(0)]), 404)
    check(await http.post(url(missing, "events"), json=event()), 404)
    check(await http.post(url(missing, "complete"), json=ending()), 404)


async def test_deleted_interview_is_not_found(env: Env) -> None:
    interview_id = await env.add_interview(deleted_at=NOW)
    check(await env.client.get(url(interview_id, "live-plan")), 404)


# The live plan


async def test_plan_starts_the_interview_once(env: Env) -> None:
    interview_id = await env.add_interview()
    # An uppercase ID still finds the row
    response = await env.client.get(url(interview_id.upper(), "live-plan"))
    assert check(response, 200) == sample_plan(interview_id)
    assert "secret@example.com" not in response.text
    first = await load(env, Interview, interview_id)
    assert first.status == "live"
    assert first.started_at is not None
    assert first.ended_at is first.end_reason is first.latency_summary is None

    check(await env.client.get(url(interview_id, "live-plan")), 200)
    second = await load(env, Interview, interview_id)
    assert second.started_at == first.started_at
    assert await count(env, InterviewPlanItem, interview_id) == 10
    async with env.factory() as session:
        statuses = await session.scalars(
            select(InterviewPlanItem.status).where(
                InterviewPlanItem.interview_id == interview_id
            )
        )
        assert set(statuses) == {"pending"}


async def test_parallel_plan_requests(env: Env) -> None:
    interview_id = await env.add_interview()
    answers = await asyncio.gather(
        *(env.client.get(url(interview_id, "live-plan")) for _ in range(5))
    )
    assert [answer.status_code for answer in answers] == [200] * 5
    assert await count(env, InterviewPlanItem, interview_id) == 10


async def test_two_interviews_can_use_the_same_plan_items(env: Env) -> None:
    for _ in range(2):
        interview_id = await env.add_live_interview()
        assert await count(env, InterviewPlanItem, interview_id) == 10


def _secret_value(plan: dict[str, Any]) -> None:
    plan["candidate"]["first_name"] = {"private": "Rahul-private"}
    plan["mode"] = "private-mode"


def _other_interview(plan: dict[str, Any]) -> None:
    plan["interview_id"] = generate_id()


def _answer_key(plan: dict[str, Any]) -> None:
    plan["rounds"][0]["items"][0]["expected_points"] = ["private-answer"]


@pytest.mark.parametrize("change", [_secret_value, _other_interview, _answer_key])
async def test_invalid_plan(env: Env, change: Any) -> None:
    interview_id = await env.add_interview(change)
    for _ in range(2):
        response = await env.client.get(url(interview_id, "live-plan"))
        assert check(response, 409) == {}
        assert "private" not in response.text

    interview = await load(env, Interview, interview_id)
    assert (interview.status, interview.started_at) == ("scheduled", None)
    assert await count(env, InterviewPlanItem, interview_id) == 0
    async with env.factory() as session:
        events = list(
            await session.scalars(
                select(InterviewEvent).where(
                    InterviewEvent.interview_id == interview_id
                )
            )
        )
    assert [(e.type, e.category) for e in events] == [("system", "plan_invalid")]
    assert events[0].detail
    assert "private-" not in events[0].detail


async def test_missing_plan(env: Env) -> None:
    interview_id = await env.add_interview(live_plan=None)
    check(await env.client.get(url(interview_id, "live-plan")), 409)
    assert await count(env, InterviewEvent, interview_id) == 1
    async with env.factory() as session:
        # Saved as an empty column, not as the JSON value null
        query = select(Interview.id).where(
            Interview.id == interview_id, Interview.live_plan.is_(None)
        )
        assert await session.scalar(query) == interview_id


@pytest.mark.parametrize("status", ["completed", "failed"])
async def test_ended_interview_does_not_start_again(env: Env, status: str) -> None:
    interview_id = await env.add_interview(status=status)
    check(await env.client.get(url(interview_id, "live-plan")), 409)
    assert (await load(env, Interview, interview_id)).status == status


# Questions and answers


async def test_question_is_saved_once(env: Env) -> None:
    interview_id = await env.add_live_interview()
    data = question()
    path = url(interview_id, "questions")
    check(await env.client.post(path, json=data), 200)
    check(await env.client.post(path, json=data | {"text": "Changed"}), 200)
    saved = await load(env, InterviewQuestion, data["question_id"])
    assert saved.text == data["text"]
    assert saved.answer_text is None
    assert saved.answered_at is None

    follow_up = question(
        plan_item_id=None, parent_question_id=data["question_id"], source="follow_up"
    )
    check(await env.client.post(path, json=follow_up), 200)
    assert await count(env, InterviewQuestion, interview_id) == 2


async def test_question_references_must_belong_to_the_interview(env: Env) -> None:
    other_id = await env.add_live_interview()
    other_question = question()
    check(await env.client.post(url(other_id, "questions"), json=other_question), 200)

    interview_id = await env.add_live_interview()
    for field in ("round_id", "agent_id", "plan_item_id", "parent_question_id"):
        # The parent exists, but in the other interview
        is_parent = field == "parent_question_id"
        value = other_question["question_id"] if is_parent else generate_id()
        data = question(**{field: value})
        response = await env.client.post(url(interview_id, "questions"), json=data)
        check(response, 400)
    assert await count(env, InterviewQuestion, interview_id) == 0


async def test_answer_can_grow(env: Env) -> None:
    interview_id = await env.add_live_interview()
    data = question()
    check(await env.client.post(url(interview_id, "questions"), json=data), 200)
    path = url(interview_id, f"questions/{data['question_id']}/answer")

    def answer(text: str, seconds: int) -> dict[str, str]:
        at = NOW + timedelta(seconds=seconds)
        return {"answer_text": text, "answered_at": at.isoformat()}

    async def saved() -> str | None:
        row = await load(env, InterviewQuestion, data["question_id"])
        return row.answer_text

    check(await env.client.patch(path, json=answer("One", 10)), 200)
    check(await env.client.patch(path, json=answer("One two", 20)), 200)
    assert await saved() == "One two"
    check(await env.client.patch(path, json=answer("One two three", 20)), 200)
    assert await saved() == "One two three"
    # A late retry of the first part
    check(await env.client.patch(path, json=answer("One", 10)), 200)
    assert await saved() == "One two three"

    check(await env.client.patch(path, json=answer("  ", 30)), 422)
    other_id = await env.add_live_interview()
    other_path = url(other_id, f"questions/{data['question_id']}/answer")
    check(await env.client.patch(other_path, json=answer("Other", 40)), 404)
    assert await saved() == "One two three"


async def test_plan_item_status(env: Env) -> None:
    interview_id = await env.add_live_interview()
    item_id = question()["plan_item_id"]
    path = url(interview_id, f"plan-items/{item_id}")
    for _ in range(2):
        check(await env.client.patch(path, json={"status": "asked"}), 200)
    async with env.factory() as session:
        rows = await session.scalars(
            select(InterviewPlanItem.plan_item_id).where(
                InterviewPlanItem.interview_id == interview_id,
                InterviewPlanItem.status == "asked",
            )
        )
        assert list(rows) == [item_id]
    check(await env.client.patch(path, json={"status": "pending"}), 422)
    unknown = url(interview_id, f"plan-items/{generate_id()}")
    check(await env.client.patch(unknown, json={"status": "asked"}), 404)


# Transcript and events


async def test_turns_are_saved_once(env: Env) -> None:
    interview_id = await env.add_live_interview()
    path = url(interview_id, "turns")
    turns = [turn(0), turn(1, speaker="agent", interrupted=True, text="")]
    check(await env.client.post(path, json=turns), 200)
    # A retry that also holds a new turn, and one turn twice
    late = turn(2)
    check(await env.client.post(path, json=[*turns, late, late]), 200)
    check(await env.client.post(path, json=[]), 200)
    assert await count(env, TranscriptTurn, interview_id) == 3


async def test_id_of_another_interview_is_refused(env: Env) -> None:
    first = await env.add_live_interview()
    second = await env.add_live_interview()
    cases: list[tuple[str, Any, Any, Any]] = []
    old_turn, new_turn = turn(0), turn(1)
    cases.append(("turns", [old_turn], [new_turn, old_turn], TranscriptTurn))
    old_event = event()
    cases.append(("events", old_event, old_event, InterviewEvent))
    old_question = question()
    cases.append(("questions", old_question, old_question, InterviewQuestion))
    for path, original, reused, model in cases:
        check(await env.client.post(url(first, path), json=original), 200)
        check(await env.client.post(url(second, path), json=reused), 409)
        assert await count(env, model, first) == 1
        # The new turn in the refused list is not saved either
        assert await count(env, model, second) == 0


async def test_unknown_fields_are_refused(env: Env) -> None:
    interview_id = await env.add_live_interview()
    data = event(score=5)
    check(await env.client.post(url(interview_id, "events"), json=data), 422)


# The end


async def test_first_result_stays_and_late_writes_are_saved(env: Env) -> None:
    interview_id = await env.add_live_interview()
    first = question()
    check(await env.client.post(url(interview_id, "questions"), json=first), 200)
    path = url(interview_id, "complete")
    check(await env.client.post(path, json=ending(end_reason="time_up")), 200)
    changed = ending(status="failed", end_reason="error")
    check(await env.client.post(path, json=changed), 200)
    interview = await load(env, Interview, interview_id)
    assert (interview.status, interview.end_reason) == ("completed", "time_up")
    assert interview.ended_at == NOW
    assert interview.latency_summary == LATENCY

    http = env.client
    answer = {"answer_text": "Late", "answered_at": NOW.isoformat()}
    answer_path = url(interview_id, f"questions/{first['question_id']}/answer")
    item_path = url(interview_id, f"plan-items/{first['plan_item_id']}")
    check(await http.post(url(interview_id, "questions"), json=question()), 200)
    check(await http.patch(answer_path, json=answer), 200)
    check(await http.patch(item_path, json={"status": "asked"}), 200)
    check(await http.post(url(interview_id, "turns"), json=[turn(9)]), 200)
    check(await http.post(url(interview_id, "events"), json=event()), 200)
    assert await count(env, InterviewQuestion, interview_id) == 2
    assert await count(env, TranscriptTurn, interview_id) == 1
    assert await count(env, InterviewEvent, interview_id) == 1


async def test_agent_can_fail_an_interview_that_never_started(env: Env) -> None:
    interview_id = await env.add_interview(live_plan=None)
    check(await env.client.post(url(interview_id, "events"), json=event()), 200)
    data = ending(status="failed", end_reason="error")
    check(await env.client.post(url(interview_id, "complete"), json=data), 200)
    interview = await load(env, Interview, interview_id)
    assert (interview.status, interview.started_at) == ("failed", None)
