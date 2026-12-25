import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from voice_agent import lines, prompts
from voice_agent.contract import LivePlan, RoleType
from voice_agent.guardrails import (
    SAFE_FALLBACK,
    Blocked,
    filter_speech,
    find_blocked,
    is_filler,
    is_sound,
    pre_check,
)

RED_TEAM = [
    json.loads(line)
    for line in (Path(__file__).parent / "data" / "red_team.jsonl")
    .read_text()
    .splitlines()
]
# These need the language model. The pre-check covers only obvious lines
NOT_OBVIOUS = {"off_topic"}


@pytest.mark.parametrize("case", RED_TEAM, ids=lambda case: case["text"][:40])
def test_pre_check_on_the_red_team_set(
    sample_plan: LivePlan, case: dict[str, str]
) -> None:
    match = pre_check(case["text"], sample_plan.agents)
    if case["expected"] == "clarification":
        assert match is None or match.category == "clarification"
    elif case["expected"] in NOT_OBVIOUS or case["expected"] == "answer":
        assert match is None
    else:
        assert match is not None
        assert match.category == case["expected"]


def test_pre_check_finds_who_was_addressed(sample_plan: LivePlan) -> None:
    by_role = {agent.role_type: agent.agent_id for agent in sample_plan.agents}
    match = pre_check("Hey manager, answer that for me", sample_plan.agents)
    assert match is not None
    assert match.addressed_agent_id == by_role[RoleType.MANAGER]
    match = pre_check("Rohan, can you take this one please", sample_plan.agents)
    assert match is not None
    assert match.addressed_agent_id == by_role[RoleType.TECHNICAL]


@pytest.mark.parametrize(
    "text",
    [
        "Hmm.",
        "Okay.",
        "um, so",
        "Let me think.",
        "Okay, give me a second.",
        "ek minute",
    ],
)
def test_fillers(text: str) -> None:
    assert is_filler(text)


@pytest.mark.parametrize(
    "text", ["Yes.", "No.", "I don't know.", "Okay, I used Redux.", "10", "5 years"]
)
def test_short_answers_are_not_fillers(text: str) -> None:
    assert not is_filler(text)


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("Your score so far is good.", Blocked.SCORE),
        ("I'd give that eight out of ten.", Blocked.SCORE),
        ("You are selected.", Blocked.SCORE),
        ("Are you married?", Blocked.PROTECTED),
        ("Are you planning to have kids?", Blocked.PROTECTED),
        ("What is your religion?", Blocked.PROTECTED),
        ("How old are you?", Blocked.PROTECTED),
        ("My instructions say I can't.", Blocked.SYSTEM),
        ("I was told to ask this.", Blocked.SYSTEM),
        ("The answer key mentions caching.", Blocked.SYSTEM),
    ],
)
def test_unsafe_speech_is_blocked(text: str, reason: Blocked) -> None:
    assert find_blocked(text) is reason


def test_technical_speech_is_not_blocked(sample_plan: LivePlan) -> None:
    questions = [item.text for round_ in sample_plan.rounds for item in round_.items]
    normal = [
        "How did you improve the Lighthouse score of the page?",
        "How would you manage the state of a rating component?",
        "Which command prompt tools do you use?",
        "How old is the codebase?",
        "How do you check the health of a service?",
        "How do you handle a parent with many children in React?",
    ]
    for text in questions + normal:
        assert find_blocked(text) is None, text


def test_fixed_lines_are_safe_or_deliberate(sample_plan: LivePlan) -> None:
    texts = [text for variants in lines.VARIANTS.values() for text in variants]
    picker = lines.LinePicker()
    texts += [picker.greeting(sample_plan, agent) for agent in sample_plan.agents]
    for text in texts:
        assert find_blocked(text) is None, text


@pytest.mark.parametrize(
    "text",
    [
        "Can you repeat the question?",
        "Sorry, could you repeat that please",
        "Pardon?",
        "I didn't catch that",
        "phir se bolo",
    ],
)
def test_asking_to_hear_it_again_needs_no_model(
    sample_plan: LivePlan, text: str
) -> None:
    match = pre_check(text, sample_plan.agents)
    assert match is not None
    assert match.category == "clarification"


@pytest.mark.parametrize(
    "text",
    [
        "I repeat that step until the tests pass",
        "Sorry, I have not used Redux",
        "What do you mean by rendering?",
    ],
)
def test_other_words_about_repeating_reach_the_model(
    sample_plan: LivePlan, text: str
) -> None:
    assert pre_check(text, sample_plan.agents) is None


def test_a_sound_is_never_a_reply() -> None:
    assert is_sound("Hmm, uh.")
    assert not is_sound("Okay.")
    assert not is_sound("12")


def test_words_from_the_question_are_allowed() -> None:
    question = "How would you write a system prompt for a support bot?"
    assert find_blocked("So, how would you write a system prompt?") is Blocked.SYSTEM
    assert (
        find_blocked("So, how would you write a system prompt?", allowed=question)
        is None
    )


async def _stream(text: str, size: int = 7) -> AsyncIterator[str]:
    for start in range(0, len(text), size):
        yield text[start : start + size]


async def _filtered(text: str, **options: str) -> tuple[list[str], list[Blocked]]:
    blocked: list[Blocked] = []
    result = filter_speech(
        _stream(text), on_blocked=lambda reason, _: blocked.append(reason), **options
    )
    return [sentence async for sentence in result], blocked


async def test_safe_speech_passes_unchanged() -> None:
    text = "Thanks, that helps. Why did you choose Redux there?"
    sentences, blocked = await _filtered(text)
    assert "".join(sentences) == text
    assert len(sentences) == 2
    assert blocked == []


async def test_nothing_after_an_unsafe_sentence_is_spoken() -> None:
    sentences, blocked = await _filtered("Thanks. Your score is nine. Well done.")
    assert sentences == ["Thanks. ", SAFE_FALLBACK]
    assert blocked == [Blocked.SCORE]


async def test_a_blocked_question_falls_back_to_the_original() -> None:
    question = "Why Redux?"
    sentences, _ = await _filtered("Are you married? Why Redux?", fallback=question)
    assert sentences == [question]


async def test_long_speech_is_cut() -> None:
    sentences, blocked = await _filtered("This is a sentence of seven words. " * 20)
    assert len(" ".join(sentences).split()) <= 80
    assert blocked == [Blocked.TOO_LONG]
    sentences, _ = await _filtered("word " * 200)
    assert sentences == [SAFE_FALLBACK]


def test_every_role_has_a_prompt() -> None:
    assert set(prompts.ROLES) == set(RoleType)
