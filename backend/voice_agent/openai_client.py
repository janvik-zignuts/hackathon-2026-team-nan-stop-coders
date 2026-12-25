"""The OpenAI client of the agent. It reports what is sent and how long it takes."""

import itertools
import json
import logging
import time
from typing import Any

import httpx2
from openai import AsyncOpenAI, DefaultAsyncHttpxClient

from voice_agent.timeline import Timeline

logger = logging.getLogger(__name__)

# The default is 5 seconds, so every turn would wait for a new connection
KEEP_ALIVE_S = 120.0


def create_openai_client(api_key: str, timeline: Timeline) -> AsyncOpenAI:
    numbers = itertools.count(1)

    async def on_request(request: httpx2.Request) -> None:
        call = _Call(next(numbers), timeline)
        call.start(request)
        request.extensions = {**request.extensions, "trace": call}

    async def on_response(response: httpx2.Response) -> None:
        call = response.request.extensions.get("trace")
        if isinstance(call, _Call):
            call.first_byte(response)

    return AsyncOpenAI(
        api_key=api_key,
        http_client=DefaultAsyncHttpxClient(
            limits=httpx2.Limits(
                max_connections=100,
                max_keepalive_connections=20,
                keepalive_expiry=KEEP_ALIVE_S,
            ),
            event_hooks={"request": [on_request], "response": [on_response]},
        ),
    )


class _Call:
    """Follows one request. The HTTP library calls it at every step."""

    def __init__(self, number: int, timeline: Timeline) -> None:
        self._number = number
        self._timeline = timeline
        self._connecting_since: float | None = None
        self._connect_ms: int | None = None
        self._ended = False

    def start(self, request: httpx2.Request) -> None:
        body: dict[str, Any] = {}
        try:
            body = json.loads(request.content)
        except (ValueError, httpx2.RequestNotRead):
            logger.debug("The request to OpenAI has no JSON body")
        if request.method == "GET":
            purpose = "connection"
        elif str(body.get("prompt_cache_key", "")).startswith("verviq-gd"):
            purpose = "discussion" if body.get("stream") else "discussion_notes"
        elif body.get("stream"):
            purpose = "turn"
        elif "response_format" in body:
            purpose = "warm_up"
        else:
            purpose = "probe"
        self._timeline.mark(
            "llm_start",
            call=self._number,
            purpose=purpose,
            model=body.get("model"),
            effort=body.get("reasoning_effort"),
            max_tokens=body.get("max_completion_tokens"),
        )

    def first_byte(self, response: httpx2.Response) -> None:
        self._timeline.mark(
            "llm_first_byte",
            call=self._number,
            status=response.status_code,
            new_connection=self._connecting_since is not None,
            connect_ms=self._connect_ms,
            # OpenAI's own time. The rest is the network
            server_ms=response.headers.get("openai-processing-ms"),
        )

    async def __call__(self, name: str, _info: dict[str, Any]) -> None:
        step = name.partition(".")[2]
        if step == "connect_tcp.started":
            self._connecting_since = time.monotonic()
        elif step == "start_tls.complete" and self._connecting_since is not None:
            elapsed = time.monotonic() - self._connecting_since
            self._connect_ms = round(elapsed * 1000)
        elif step in ("connect_tcp.failed", "start_tls.failed"):
            self._end(while_connecting=True)
        elif step == "response_closed.complete":
            self._end(while_connecting=False)

    def _end(self, *, while_connecting: bool) -> None:
        if not self._ended:
            self._ended = True
            self._timeline.mark(
                "llm_end",
                call=self._number,
                while_connecting=while_connecting,
                new_connection=self._connecting_since is not None,
                connect_ms=self._connect_ms,
            )
