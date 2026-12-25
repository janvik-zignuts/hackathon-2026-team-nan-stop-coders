"""The internal API. The worker never opens the database."""

import httpx
from pydantic import BaseModel

from proctor_worker.contract import (
    EventBatch,
    EventRecord,
    ProctoringConfig,
    StateAnswer,
    StateReport,
)

TIMEOUT_SECONDS = 10


class BackendError(Exception):
    """`is_final`: sending the same again gives the same answer."""

    def __init__(self, reason: str, *, is_final: bool) -> None:
        super().__init__(reason)
        self.is_final = is_final


class Backend:
    def __init__(self, url: str, token: str) -> None:
        self._client = httpx.AsyncClient(
            base_url=f"{url.rstrip('/')}/api/v1/internal/interviews",
            headers={"Authorization": f"Bearer {token}"},
            timeout=TIMEOUT_SECONDS,
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def read_config(self, interview_id: str) -> ProctoringConfig:
        data = await self._call("GET", f"/{interview_id}/proctoring-config")
        return ProctoringConfig.model_validate(data)

    async def send_events(self, interview_id: str, events: list[EventRecord]) -> None:
        await self._call(
            "POST", f"/{interview_id}/proctoring-events", EventBatch(events=events)
        )

    async def send_state(self, interview_id: str, report: StateReport) -> StateAnswer:
        data = await self._call("POST", f"/{interview_id}/proctoring-state", report)
        return StateAnswer.model_validate(data)

    async def _call(
        self, method: str, path: str, body: BaseModel | None = None
    ) -> object:
        try:
            response = await self._client.request(
                method,
                path,
                content=body.model_dump_json() if body else None,
                headers={"Content-Type": "application/json"} if body else None,
            )
        except httpx.HTTPError as exc:
            raise BackendError(type(exc).__name__, is_final=False) from exc
        if response.is_success:
            return response.json()["data"]
        raise BackendError(
            str(response.status_code), is_final=response.status_code in (404, 422)
        )
