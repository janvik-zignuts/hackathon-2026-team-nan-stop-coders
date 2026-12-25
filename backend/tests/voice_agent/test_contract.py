import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from voice_agent import contract

FIXTURE = (
    Path(contract.__file__).parent / "fixtures" / "sample_live_plan.json"
).read_text()
NOW = "2026-12-25T10:00:00Z"
ID = "550e8400-e29b-41d4-a716-446655440000"


@pytest.fixture
def plan() -> dict[str, Any]:
    return json.loads(FIXTURE)


def test_fixture_is_a_valid_plan(plan: dict[str, Any]) -> None:
    parsed = contract.LivePlan.model_validate(plan)

    assert [agent.role_type for agent in parsed.agents] == [
        "hr",
        "technical",
        "manager",
    ]
    assert len({agent.voice for agent in parsed.agents}) == 3
    assert len(parsed.rounds) == 4
    assert parsed.settings.silence_prompt_s == (12, 30)
    items = [item for round_ in parsed.rounds for item in round_.items]
    assert {item.source for item in items} == {"bank", "resume", "jd"}
    assert any(round_.probe_topics for round_ in parsed.rounds)
    # A plan survives the round trip the HTTP plan source makes
    assert contract.LivePlan.model_validate_json(parsed.model_dump_json()) == parsed


@pytest.mark.parametrize("field", ["expected_points", "answer_key", "rubric", "weight"])
def test_answer_content_is_rejected_at_every_level(
    plan: dict[str, Any], field: str
) -> None:
    targets: list[Callable[[dict[str, Any]], dict[str, Any]]] = [
        lambda p: p,
        lambda p: p["candidate"],
        lambda p: p["settings"],
        lambda p: p["agents"][0],
        lambda p: p["rounds"][0],
        lambda p: p["rounds"][0]["items"][0],
    ]
    for target in targets:
        broken = copy.deepcopy(plan)
        target(broken)[field] = ["memoisation"]
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            contract.LivePlan.model_validate(broken)


def _unknown_lead(plan: dict[str, Any]) -> None:
    plan["rounds"][0]["lead_agent_id"] = ID


def _unknown_panel(plan: dict[str, Any]) -> None:
    plan["rounds"][0]["panel_agent_ids"] = [ID]


def _no_agents(plan: dict[str, Any]) -> None:
    plan["agents"] = []


def _six_agents(plan: dict[str, Any]) -> None:
    for number in range(3):
        extra = {**plan["agents"][0], "agent_id": f"{ID[:-1]}{number}"}
        plan["agents"].append(extra)


def _unsorted_rounds(plan: dict[str, Any]) -> None:
    plan["rounds"].reverse()


def _repeated_item(plan: dict[str, Any]) -> None:
    items = plan["rounds"][1]["items"]
    items[1]["plan_item_id"] = items[0]["plan_item_id"]


def _only_coding(plan: dict[str, Any]) -> None:
    for round_ in plan["rounds"]:
        round_["type"] = "coding"


def _silence_reversed(plan: dict[str, Any]) -> None:
    plan["settings"]["silence_prompt_s"] = [30, 12]


def _other_version(plan: dict[str, Any]) -> None:
    plan["contract_version"] = 1


def _invalid_id(plan: dict[str, Any]) -> None:
    plan["interview_id"] = "fixture"


@pytest.mark.parametrize(
    "break_plan",
    [
        _unknown_lead,
        _unknown_panel,
        _no_agents,
        _six_agents,
        _unsorted_rounds,
        _repeated_item,
        _only_coding,
        _silence_reversed,
        _other_version,
        _invalid_id,
    ],
)
def test_invalid_plans_are_rejected(
    plan: dict[str, Any], break_plan: Callable[[dict[str, Any]], None]
) -> None:
    break_plan(plan)
    with pytest.raises(ValidationError):
        contract.LivePlan.model_validate(plan)


# The field names are written out here, so a change to a model that breaks the
# contract document fails this test.
PAYLOADS: list[tuple[type[contract.ContractModel], dict[str, Any]]] = [
    (
        contract.QuestionCreate,
        {
            "question_id": ID,
            "round_id": ID,
            "agent_id": ID,
            "plan_item_id": None,
            "parent_question_id": ID,
            "source": "follow_up",
            "text": "Which selector was slow?",
            "skill": "performance",
            "difficulty": None,
            "asked_at": NOW,
        },
    ),
    (contract.AnswerUpdate, {"answer_text": "The list one.", "answered_at": NOW}),
    (contract.PlanItemUpdate, {"status": "skipped"}),
    (
        contract.TurnCreate,
        {
            "turn_id": ID,
            "seq": 0,
            "speaker": "agent",
            "agent_id": ID,
            "text": "Hello Rahul.",
            "interrupted": True,
            "started_at": NOW,
            "ended_at": NOW,
        },
    ),
    (
        contract.EventCreate,
        {
            "event_id": ID,
            "type": "guardrail",
            "category": "answer_request",
            "detail": "",
            "at": NOW,
        },
    ),
    (
        contract.InterviewComplete,
        {
            "status": "completed",
            "end_reason": "time_up",
            "ended_at": NOW,
            "latency_summary": {
                "turns": 2,
                "avg_ms": 900,
                "p95_ms": 1200,
                "max_ms": 1200,
                "decision_timeouts": 0,
            },
        },
    ),
    (
        contract.Decision,
        {
            "category": "answer",
            "addressed_agent_id": None,
            "verdict": "vague",
            "action": "follow_up",
            "follow_up_text": "Can you give an example?",
            "skill": None,
            "reason": "No specifics",
        },
    ),
]


@pytest.mark.parametrize(("model", "payload"), PAYLOADS)
def test_payloads_match_the_contract(
    model: type[contract.ContractModel], payload: dict[str, Any]
) -> None:
    assert model.model_validate(payload).model_dump(mode="json") == payload
    assert set(model.model_fields) == set(payload)


def test_times_must_have_a_time_zone() -> None:
    with pytest.raises(ValidationError):
        contract.AnswerUpdate.model_validate(
            {"answer_text": "Yes", "answered_at": "2026-12-25T10:00:00"}
        )
