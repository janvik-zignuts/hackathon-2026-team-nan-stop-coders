"""The connection to the backend: the plan, the ownership and the recording.

An invalid plan never starts an interview.
"""

import asyncio
import logging
from pathlib import Path
from typing import Any, Protocol

import httpx
from pydantic import ValidationError

from voice_agent.config import AgentSettings, PlanSourceKind
from voice_agent.contract import (
    ClaimRequest,
    ClaimResult,
    Heartbeat,
    HeartbeatResult,
    LivePlan,
    MicrophoneRequest,
    MicrophoneResult,
)

logger = logging.getLogger(__name__)

# The interview_id in the sample plan. Messages to the page accept only a UUID
FIXTURE_ID = "0adbb077-1d0f-5c5a-a04c-08b3a48bee78"
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_live_plan.json"
GD_FIXTURE_ID = "1d2e2e2f-7a2a-5343-b0e3-91d54a9a64e6"
GD_FIXTURE_PATH = Path(__file__).parent / "fixtures" / "sample_gd_plan.json"
FIXTURE_IDS = frozenset({FIXTURE_ID, GD_FIXTURE_ID})
REQUEST_TIMEOUT_S = 5.0
# Together longer than a short restart of the backend
RETRY_DELAYS_S = (0.5, 1.0, 2.0, 4.0)


class PlanError(Exception):
    """The plan could not be used. The message is safe to show and to log."""


class NotOwnerError(Exception):
    """The interview has ended, or another agent runs it. This one must be quiet."""


class PlanSource(Protocol):
    async def claim(self, interview_id: str, worker_id: str) -> ClaimResult: ...

    async def heartbeat(
        self, interview_id: str, epoch: int, *, candidate_present: bool
    ) -> HeartbeatResult | None:
        """None when the backend did not answer."""
        ...

    async def start_recording(self, interview_id: str) -> str | None: ...

    async def choose_microphone(
        self, interview_id: str, request: MicrophoneRequest
    ) -> MicrophoneResult | None:
        """In person. None when the backend did not answer."""
        ...


class FixturePlanSource:
    """The sample interview. It exists only here, so nothing is claimed or recorded."""

    def __init__(self, path: Path = FIXTURE_PATH) -> None:
        self._path = path

    async def claim(self, interview_id: str, worker_id: str) -> ClaimResult:
        return ClaimResult(
            epoch=1,
            lease_s=30,
            plan=parse_plan(self._path.read_text(encoding="utf-8")),
            checkpoint=None,
            recording="off",
        )

    async def heartbeat(
        self, interview_id: str, epoch: int, *, candidate_present: bool
    ) -> HeartbeatResult | None:
        return HeartbeatResult(is_owner=True, recording="off")

    async def start_recording(self, interview_id: str) -> str | None:
        return "off"

    async def choose_microphone(
        self, interview_id: str, request: MicrophoneRequest
    ) -> MicrophoneResult | None:
        # The sample interviews are virtual
        return None


class HttpPlanSource:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def claim(self, interview_id: str, worker_id: str) -> ClaimResult:
        body = ClaimRequest(worker_id=worker_id).model_dump()
        response = await self._post(interview_id, "claim", body)
        if response is None:
            raise PlanError("The backend could not be reached.")
        if response.status_code == httpx.codes.CONFLICT:
            raise NotOwnerError
        if response.status_code != httpx.codes.OK:
            raise PlanError(f"The backend answered {response.status_code}.")
        try:
            result = ClaimResult.model_validate(response.json()["data"])
        except ValidationError as exc:
            raise _plan_error(exc) from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise PlanError("The backend's answer has no plan.") from exc
        if result.plan.interview_id != interview_id:
            raise PlanError("The plan belongs to another interview.")
        return result

    async def heartbeat(
        self, interview_id: str, epoch: int, *, candidate_present: bool
    ) -> HeartbeatResult | None:
        body = Heartbeat(epoch=epoch, candidate_present=candidate_present).model_dump()
        # The next one comes soon, so this one is not repeated
        response = await self._post(interview_id, "heartbeat", body, delays=())
        if response is not None and response.status_code == httpx.codes.NOT_FOUND:
            # The candidate's data was deleted during the call
            return HeartbeatResult(is_owner=False, recording="off")
        if response is None or response.status_code != httpx.codes.OK:
            return None
        return HeartbeatResult.model_validate(response.json()["data"])

    async def start_recording(self, interview_id: str) -> str | None:
        response = await self._post(interview_id, "recording", {})
        if response is None or response.status_code != httpx.codes.OK:
            return None
        return str(response.json()["data"]["recording"])

    async def choose_microphone(
        self, interview_id: str, request: MicrophoneRequest
    ) -> MicrophoneResult | None:
        body = request.model_dump(mode="json")
        # Asked again a moment later, with what is true then
        response = await self._post(interview_id, "microphone", body, delays=())
        if response is None or response.status_code != httpx.codes.OK:
            return None
        return MicrophoneResult.model_validate(response.json()["data"])

    async def _post(
        self,
        interview_id: str,
        action: str,
        body: dict[str, Any],
        *,
        delays: tuple[float, ...] = RETRY_DELAYS_S,
    ) -> httpx.Response | None:
        for delay in (*delays, None):
            try:
                response = await self._client.post(
                    f"/internal/interviews/{interview_id}/{action}",
                    json=body,
                    timeout=REQUEST_TIMEOUT_S,
                )
            except httpx.HTTPError as exc:
                logger.warning(
                    "Backend request failed",
                    extra={"operation": action, "error": type(exc).__name__},
                )
            else:
                if response.status_code < 500:
                    return response
            if delay is not None:
                await asyncio.sleep(delay)
        return None


def parse_plan(data: object) -> LivePlan:
    try:
        if isinstance(data, str):
            return LivePlan.model_validate_json(data)
        return LivePlan.model_validate(data)
    except ValidationError as exc:
        raise _plan_error(exc) from exc


def _plan_error(exc: ValidationError) -> PlanError:
    # Only where the problem is: the values may hold candidate data
    problems = [
        f"{'.'.join(str(part) for part in error['loc']) or 'plan'}: {error['type']}"
        for error in exc.errors(include_input=False, include_url=False)[:10]
    ]
    return PlanError(f"The live plan is not valid. {'; '.join(problems)}")


def create_http_client(settings: AgentSettings) -> httpx.AsyncClient:
    token = settings.INTERNAL_SERVICE_TOKEN.get_secret_value()
    return httpx.AsyncClient(
        base_url=f"{settings.BACKEND_INTERNAL_URL.rstrip('/')}/api/v1",
        headers={"Authorization": f"Bearer {token}"},
    )


def create_plan_source(
    settings: AgentSettings, interview_id: str, client: httpx.AsyncClient
) -> PlanSource:
    if interview_id == GD_FIXTURE_ID:
        return FixturePlanSource(GD_FIXTURE_PATH)
    if interview_id == FIXTURE_ID or settings.PLAN_SOURCE is PlanSourceKind.FIXTURE:
        return FixturePlanSource()
    return HttpPlanSource(client)
