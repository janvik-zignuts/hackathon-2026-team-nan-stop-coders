"""The backend and the agent each have a copy of the contract. They must stay the same."""

import json
from typing import Any

import pytest
from pydantic import BaseModel

from src.voice_interviews import schemas
from tests.voice_interviews.conftest import FIXTURE
from voice_agent import contract

PAIRS = [
    "LivePlan",
    "QuestionCreate",
    "AnswerUpdate",
    "PlanItemUpdate",
    "TurnCreate",
    "EventCreate",
    "InterviewComplete",
]


def shape(value: Any, *, names: bool = False) -> Any:
    """Drop titles and descriptions, but keep fields that have these names."""
    if isinstance(value, dict):
        return {
            key: shape(item, names=key in ("properties", "$defs") and not names)
            for key, item in value.items()
            if names or key not in ("title", "description")
        }
    if isinstance(value, list):
        return [shape(item) for item in value]
    return value


@pytest.mark.parametrize("name", PAIRS)
def test_both_copies_are_the_same(name: str) -> None:
    ours: type[BaseModel] = getattr(schemas, name)
    theirs: type[BaseModel] = getattr(contract, name)
    for mode in ("validation", "serialization"):
        assert shape(ours.model_json_schema(mode=mode)) == shape(
            theirs.model_json_schema(mode=mode)
        )


def test_every_contract_model_is_compared() -> None:
    top_level = {
        name
        for name, model in vars(contract).items()
        if isinstance(model, type)
        and issubclass(model, contract.ContractModel)
        and not name.startswith("Plan")
    }
    parts = {"ContractModel", "LatencySummary", "Decision"}
    assert top_level - parts <= set(PAIRS)


def test_sample_plan_is_valid_on_both_sides() -> None:
    text = FIXTURE.read_text()
    ours = schemas.LivePlan.model_validate_json(text)
    theirs = contract.LivePlan.model_validate_json(text)
    assert ours.model_dump(mode="json") == theirs.model_dump(mode="json")
    # What the API sends is what the agent accepts
    assert contract.LivePlan.model_validate_json(ours.model_dump_json()) == theirs


def _unknown_field(plan: dict[str, Any]) -> None:
    plan["rounds"][0]["items"][0]["expected_points"] = ["x"]


def _unknown_agent(plan: dict[str, Any]) -> None:
    plan["rounds"][0]["lead_agent_id"] = "11111111-1111-4111-8111-111111111111"


def _wrong_order(plan: dict[str, Any]) -> None:
    plan["rounds"].reverse()


def _silence_order(plan: dict[str, Any]) -> None:
    plan["settings"]["silence_prompt_s"] = [30, 12]


def _duplicate_item(plan: dict[str, Any]) -> None:
    items = plan["rounds"][0]["items"]
    items[1]["plan_item_id"] = items[0]["plan_item_id"]


def _only_coding(plan: dict[str, Any]) -> None:
    for round_ in plan["rounds"]:
        round_["type"] = "coding"


@pytest.mark.parametrize(
    "change",
    [
        _unknown_field,
        _unknown_agent,
        _wrong_order,
        _silence_order,
        _duplicate_item,
        _only_coding,
    ],
)
@pytest.mark.parametrize("model", [schemas.LivePlan, contract.LivePlan])
def test_rules_outside_the_schema_match(model: type[BaseModel], change: Any) -> None:
    """A JSON schema does not show these rules, so each side is tried with a bad plan."""
    plan = json.loads(FIXTURE.read_text())
    change(plan)
    with pytest.raises(ValueError):
        model.model_validate(plan)
