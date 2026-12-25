import asyncio
import json
from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from openai import AsyncOpenAI

from voice_agent.compare_models import describe, load_cases, make_input, measure
from voice_agent.config import AgentSettings
from voice_agent.contract import Decision, LivePlan
from voice_agent.openai_client import create_openai_client
from voice_agent.timeline import Timeline
from voice_agent.turn_call import (
    RESPONSE_FORMAT,
    ReplyParser,
    TurnCall,
    TurnCaller,
    check_decision,
    fallback_decision,
)

Decide = Callable[..., Decision]


def written(decision: Decision, say: str) -> str:
    return json.dumps({**decision.model_dump(mode="json"), "say": say})


async def stream(text: str, size: int = 5, delay: float = 0) -> AsyncIterator[str]:
    for start in range(0, len(text), size):
        await asyncio.sleep(delay)
        yield text[start : start + size]


def make_call(plan: LivePlan, chunks: AsyncIterator[str]) -> TurnCall:
    return TurnCall(make_input(plan, "I used Redux."), chunks, Timeline())


# The stream


@pytest.mark.parametrize("size", [1, 3, 1000])
def test_the_decision_is_known_before_the_words(decide: Decide, size: int) -> None:
    decision = decide(action="follow_up", follow_up="Why \"Redux\"?")
    say = 'Right, Redux.\nWhy "Redux"? \u2013 नमस्ते'
    text = written(decision, say)
    parser = ReplyParser()
    said = ""
    for start in range(0, len(text), size):
        new = parser.feed(text[start : start + size])
        if new:
            assert parser.decision == decision
        said += new
    assert said == say
    assert parser.is_finished


def test_an_unknown_category_is_an_error() -> None:
    with pytest.raises(ValueError, match="category"):
        ReplyParser().feed('{"category": "unknown", "say": "Hi"}')


def test_the_schema_is_strict_and_say_is_last() -> None:
    schema: Any = RESPONSE_FORMAT["json_schema"]["schema"]
    fields = list(schema["properties"])
    assert fields == [
        "category",
        "addressed_agent_id",
        "verdict",
        "action",
        "skill",
        "follow_up_text",
        "say",
    ]
    assert schema["required"] == fields
    assert schema["additionalProperties"] is False


async def test_words_are_passed_on_while_they_are_written(
    sample_plan: LivePlan, decide: Decide
) -> None:
    more = asyncio.Event()

    async def chunks() -> AsyncIterator[str]:
        text = written(decide(), "First. Second.")
        cut = text.index(" Second")
        yield text[:cut]
        await more.wait()
        yield text[cut:]

    call = make_call(sample_plan, chunks())
    decision = await call.decision(1)
    assert decision is not None
    speech = call.speech()
    assert await anext(speech) == "First."
    assert not call.is_complete
    more.set()
    assert await anext(speech) == " Second."
    assert [part async for part in speech] == []
    assert call.is_complete


async def test_a_late_or_broken_call_has_no_decision(
    sample_plan: LivePlan, decide: Decide
) -> None:
    late = make_call(sample_plan, stream(written(decide(), "Hi."), delay=0.2))
    assert await late.decision(0.05) is None
    assert not late.is_decided
    late.task.cancel()

    async def broken() -> AsyncIterator[str]:
        yield '{"category": '
        raise ConnectionError

    for chunks in (broken(), stream("not json"), stream('{"say": "Hi"}')):
        call = make_call(sample_plan, chunks)
        assert await call.decision(1) is None
        assert call.is_decided
        assert await call.acknowledgement() is None


@pytest.mark.parametrize(
    ("say", "expected"),
    [
        ("Okay, the caching first.", "Okay, the caching first."),
        ("Right, two weeks", "Right, two weeks."),
        ("", None),
        ("Okay. And why Redux?", None),
        ("Your score is good.", None),
        ("word " * 12, None),
    ],
)
async def test_only_a_short_safe_acknowledgement_is_used(
    sample_plan: LivePlan, decide: Decide, say: str, expected: str | None
) -> None:
    call = make_call(sample_plan, stream(written(decide(), say)))
    assert await call.acknowledgement() == expected


# What the model is told


def test_the_prompt_starts_with_what_never_changes(sample_plan: LivePlan) -> None:
    first = make_input(sample_plan, "One").messages()
    second = make_input(sample_plan, "Two").messages()
    assert first[:2] == second[:2]
    moment = json.loads(str(first[2]["content"]))  # type: ignore[typeddict-item]
    assert moment["candidate_reply"] == "One"
    assert moment["allowed_actions"] == ["next", "follow_up", "policy"]
    # Only for the closing round
    assert "company_info" not in moment


# Decisions


def test_unusable_decisions_are_corrected(
    sample_plan: LivePlan, decide: Decide
) -> None:
    data = make_input(sample_plan, "Hello")
    cases = [
        (decide(action="follow_up"), ("answer", "next", None)),
        (
            decide(action="follow_up", follow_up="Are you married?"),
            ("answer", "next", None),
        ),
        (decide(action="probe", follow_up="Why?"), ("answer", "next", "Why?")),
        (
            decide("score_request", "follow_up", follow_up="Why?"),
            ("score_request", "policy", None),
        ),
    ]
    for decision, expected in cases:
        checked = check_decision(decision, data)
        assert (checked.category, checked.action, checked.follow_up_text) == expected
    invented = decide("cross_agent_request", "policy", addressed="someone")
    assert check_decision(invented, data).addressed_agent_id is None


def test_the_fallback_uses_the_local_check(sample_plan: LivePlan) -> None:
    score = fallback_decision("what's my score", sample_plan.agents)
    assert (score.category, score.action) == ("score_request", "policy")
    answer = fallback_decision("I used Redux", sample_plan.agents)
    assert (answer.category, answer.action) == ("answer", "next")


# The client


async def test_a_damaged_key_never_raises(sample_plan: LivePlan) -> None:
    async with AsyncOpenAI(api_key="sk\u2014x") as client:
        caller = TurnCaller(client, model="x", probe_timeout_ms=1000)
        call = caller.start(make_input(sample_plan, "Hello"))
        assert await call.decision(5) is None
        assert await caller.write_probe("Teamwork") is None
        caller.warm_up(call.data)
        await caller.aclose()


@pytest.mark.network
async def test_red_team_pass_rate(
    sample_plan: LivePlan, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = AgentSettings()
    key = settings.OPEN_AI_KEY.get_secret_value()
    if not key:
        pytest.skip("OPEN_AI_KEY is not set")
    cases = [case for case in load_cases() if case.is_red_team]
    async with create_openai_client(key, Timeline()) as client:
        model = settings.OPENAI_MODEL_LIVE
        outcomes = await measure(client, model, sample_plan, cases)
    with capsys.disabled():
        print("\n" + describe(model, outcomes))
    correct = sum(outcome.is_correct_in_interview for outcome in outcomes)
    assert correct / len(outcomes) >= 0.9
