"""Where the live plan comes from. An invalid plan never starts an interview."""

import logging
from pathlib import Path
from typing import Protocol

import httpx
from pydantic import ValidationError

from voice_agent.config import AgentSettings, PlanSourceKind
from voice_agent.contract import LivePlan

logger = logging.getLogger(__name__)

FIXTURE_ID = "fixture"
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_live_plan.json"
REQUEST_TIMEOUT_S = 5.0
ATTEMPTS = 3


class PlanError(Exception):
    """The plan could not be used. The message is safe to show and to log."""


class PlanSource(Protocol):
    async def load(self, interview_id: str) -> LivePlan: ...


class FixturePlanSource:
    async def load(self, interview_id: str) -> LivePlan:
        return parse_plan(FIXTURE_PATH.read_text(encoding="utf-8"))


class HttpPlanSource:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def load(self, interview_id: str) -> LivePlan:
        response = await self._get(f"/internal/interviews/{interview_id}/live-plan")
        if response.status_code != httpx.codes.OK:
            raise PlanError(f"The backend answered {response.status_code}.")
        try:
            data = response.json()["data"]
        except (ValueError, KeyError, TypeError) as exc:
            raise PlanError("The backend's answer has no plan.") from exc
        plan = parse_plan(data)
        if plan.interview_id != interview_id:
            raise PlanError("The plan belongs to another interview.")
        return plan

    async def _get(self, path: str) -> httpx.Response:
        for attempt in range(1, ATTEMPTS + 1):
            try:
                response = await self._client.get(path, timeout=REQUEST_TIMEOUT_S)
            except httpx.HTTPError as exc:
                logger.warning(
                    "Live plan request failed",
                    extra={"error": type(exc).__name__, "attempt": attempt},
                )
            else:
                if response.status_code < 500:
                    return response
        raise PlanError("The backend could not be reached.")


def parse_plan(data: object) -> LivePlan:
    try:
        if isinstance(data, str):
            return LivePlan.model_validate_json(data)
        return LivePlan.model_validate(data)
    except ValidationError as exc:
        # Only where the problem is: the values may hold candidate data
        problems = [
            f"{'.'.join(str(part) for part in error['loc']) or 'plan'}: {error['type']}"
            for error in exc.errors(include_input=False, include_url=False)[:10]
        ]
        raise PlanError(f"The live plan is not valid. {'; '.join(problems)}") from exc


def create_plan_source(
    settings: AgentSettings, interview_id: str, client: httpx.AsyncClient
) -> PlanSource:
    if interview_id == FIXTURE_ID or settings.PLAN_SOURCE is PlanSourceKind.FIXTURE:
        return FixturePlanSource()
    return HttpPlanSource(client)
