from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from voice_agent import contract
from voice_agent.contract import (
    Action,
    Category,
    Decision,
    LivePlan,
    Verdict,
)

FIXTURE = Path(contract.__file__).parent / "fixtures" / "sample_live_plan.json"


@pytest.fixture
def sample_plan() -> LivePlan:
    return LivePlan.model_validate_json(FIXTURE.read_text())


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def decide() -> Callable[..., Decision]:
    def build(
        category: str = "answer", action: str = "next", **values: Any
    ) -> Decision:
        return Decision(
            category=Category(category),
            action=Action(action),
            addressed_agent_id=values.get("addressed"),
            verdict=Verdict(values.get("verdict", "complete")),
            follow_up_text=values.get("follow_up"),
            skill=values.get("skill"),
        )

    return build
