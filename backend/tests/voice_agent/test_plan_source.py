import json
from typing import Any

import httpx
import pytest

from tests.voice_agent.conftest import FIXTURE
from voice_agent.config import AgentSettings, PlanSourceKind
from voice_agent.plan_source import (
    FixturePlanSource,
    HttpPlanSource,
    PlanError,
    create_plan_source,
)

PLAN: dict[str, Any] = json.loads(FIXTURE.read_text())


def source(*answers: httpx.Response | Exception) -> tuple[HttpPlanSource, list[str]]:
    paths: list[str] = []
    waiting = list(answers)

    def handle(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        answer = waiting.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handle), base_url="http://test"
    )
    return HttpPlanSource(client), paths


def ok(plan: dict[str, Any]) -> httpx.Response:
    return httpx.Response(200, json={"status_code": 200, "message": "", "data": plan})


async def test_plan_is_read_from_the_response_wrapper_after_a_retry() -> None:
    plans, paths = source(httpx.ConnectError("down"), httpx.Response(503), ok(PLAN))
    plan = await plans.load(PLAN["interview_id"])
    assert plan.candidate.first_name == "Rahul"
    assert paths == [f"/internal/interviews/{PLAN['interview_id']}/live-plan"] * 3


async def test_unusable_answers_raise_a_plan_error() -> None:
    interview_id = PLAN["interview_id"]
    broken = {**PLAN, "expected_points": ["secret"]}
    for answers in (
        [httpx.Response(409, json={})],
        [httpx.Response(200, json={"data": None})],
        [httpx.Response(200, text="oops")],
        [httpx.ConnectError("down")] * 3,
        [ok(broken)],
    ):
        plans, _ = source(*answers)
        with pytest.raises(PlanError) as error:
            await plans.load(interview_id)
        assert "secret" not in str(error.value)
    plans, _ = source(ok(PLAN))
    with pytest.raises(PlanError, match="another interview"):
        await plans.load("550e8400-e29b-41d4-a716-446655440000")


async def test_the_fixture_id_always_uses_the_fixture() -> None:
    settings = AgentSettings(_env_file=None)  # type: ignore[call-arg]
    async with httpx.AsyncClient() as client:
        fixture = create_plan_source(settings, "fixture", client)
        assert isinstance(fixture, FixturePlanSource)
        assert await fixture.load("fixture")
        assert isinstance(create_plan_source(settings, "x", client), HttpPlanSource)
        settings.PLAN_SOURCE = PlanSourceKind.FIXTURE
        assert isinstance(create_plan_source(settings, "x", client), FixturePlanSource)
