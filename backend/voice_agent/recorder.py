"""Writes what happened back to the backend, without ever making speech wait.

Every call only adds to a queue. One worker sends the queue in order, so a question
always arrives before its answer. The agent creates the IDs, so a retry is safe.
"""

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from voice_agent.contract import (
    AnswerUpdate,
    ContractModel,
    EventCreate,
    InterviewComplete,
    PlanItemUpdate,
    QuestionCreate,
    TurnCreate,
)

logger = logging.getLogger(__name__)

TURNS = "/turns"
MAX_BATCH = 50
FLUSH_TIMEOUT_S = 10.0
REQUEST_TIMEOUT_S = 5.0
RETRY_DELAYS_S = (0.5, 1.0, 2.0, 4.0, 8.0)
RETRY_STATUSES = frozenset({408, 425, 429})


@dataclass(frozen=True)
class Record:
    method: str
    path: str
    body: Any


class Recorder(ABC):
    def __init__(self, interview_id: str, folder: Path) -> None:
        self.interview_id = interview_id
        self._folder = folder
        self._queue: asyncio.Queue[Record | None] = asyncio.Queue()
        self._unsent: list[Record] = []
        self._worker: asyncio.Task[None] | None = None
        self._closed = False

    def question(self, data: QuestionCreate) -> None:
        self._add("POST", "/questions", data)

    def answer(self, question_id: str, data: AnswerUpdate) -> None:
        self._add("PATCH", f"/questions/{question_id}/answer", data)

    def plan_item(self, plan_item_id: str, data: PlanItemUpdate) -> None:
        self._add("PATCH", f"/plan-items/{plan_item_id}", data)

    def turn(self, data: TurnCreate) -> None:
        self._add("POST", TURNS, data)

    def event(self, data: EventCreate) -> None:
        self._add("POST", "/events", data)

    def complete(self, data: InterviewComplete) -> None:
        self._add("POST", "/complete", data)

    async def aclose(self, timeout_s: float = FLUSH_TIMEOUT_S) -> None:
        """Send what is left. What cannot be sent in time is saved to a file."""
        if self._closed:
            return
        self._closed = True
        if self._worker is not None:
            self._queue.put_nowait(None)
            _, pending = await asyncio.wait({self._worker}, timeout=timeout_s)
            if pending:
                self._worker.cancel()
                await asyncio.gather(self._worker, return_exceptions=True)
        while not self._queue.empty():
            record = self._queue.get_nowait()
            if record is not None:
                self._unsent.append(record)
        await self._save_unsent()
        await self._close_transport()

    def _add(self, method: str, path: str, data: ContractModel) -> None:
        if self._closed:
            logger.error("Record added after closing", extra={"path": path})
            return
        self._queue.put_nowait(Record(method, path, data.model_dump(mode="json")))
        if self._worker is None:
            self._worker = asyncio.create_task(self._work(), name="recorder")

    async def _work(self) -> None:
        waiting: Record | None = None
        is_last = False
        while not is_last:
            first = waiting or await self._queue.get()
            waiting = None
            if first is None:
                return
            batch = [first]
            # Turns are the only records the contract accepts as a list
            while first.path == TURNS and len(batch) < MAX_BATCH:
                if self._queue.empty():
                    break
                following = self._queue.get_nowait()
                if following is None:
                    is_last = True
                    break
                if following.path != TURNS:
                    waiting = following
                    break
                batch.append(following)
            try:
                sent = await self._send(batch)
            except asyncio.CancelledError:
                self._unsent += batch
                if waiting is not None:
                    self._unsent.append(waiting)
                raise
            except Exception:
                logger.exception("Recorder failed", extra={"path": first.path})
                sent = False
            if not sent:
                self._unsent += batch

    async def _save_unsent(self) -> None:
        if not self._unsent:
            return
        path = self._folder / f"{self.interview_id}.unsent.jsonl"
        logger.error(
            "Records were not sent",
            extra={"count": len(self._unsent), "file": str(path)},
        )
        records, self._unsent = self._unsent, []
        try:
            await asyncio.to_thread(append_lines, path, records)
        except OSError:
            logger.exception("Unsent records could not be saved")

    @abstractmethod
    async def _send(self, batch: Sequence[Record]) -> bool: ...

    async def _close_transport(self) -> None:
        return None


class LocalRecorder(Recorder):
    """Writes JSON lines to a file, for development and tests."""

    @property
    def path(self) -> Path:
        return self._folder / f"{self.interview_id}.jsonl"

    async def _send(self, batch: Sequence[Record]) -> bool:
        await asyncio.to_thread(append_lines, self.path, batch)
        return True


class HttpRecorder(Recorder):
    def __init__(
        self,
        interview_id: str,
        folder: Path,
        client: httpx.AsyncClient,
        *,
        retry_delays_s: Sequence[float] = RETRY_DELAYS_S,
    ) -> None:
        super().__init__(interview_id, folder)
        self._client = client
        self._retry_delays_s = retry_delays_s
        self._backend_is_down = False

    async def _send(self, batch: Sequence[Record]) -> bool:
        first = batch[0]
        body = [record.body for record in batch] if first.path == TURNS else first.body
        # While the backend is down, one attempt is enough to notice that it is back
        delays = () if self._backend_is_down else tuple(self._retry_delays_s)
        for delay in (*delays, None):
            status = await self._request(first, body)
            if status is not None and status < 300:
                self._backend_is_down = False
                return True
            if status is not None and status < 500 and status not in RETRY_STATUSES:
                logger.error(
                    "Record refused", extra={"path": first.path, "status": status}
                )
                return False
            if delay is not None:
                await asyncio.sleep(delay)
        self._backend_is_down = True
        logger.error("Record not sent", extra={"path": first.path})
        return False

    async def _request(self, record: Record, body: Any) -> int | None:
        try:
            response = await self._client.request(
                record.method,
                f"/internal/interviews/{self.interview_id}{record.path}",
                json=body,
                timeout=REQUEST_TIMEOUT_S,
            )
        except httpx.HTTPError as exc:
            logger.warning(
                "Recorder request failed",
                extra={"path": record.path, "error": type(exc).__name__},
            )
            return None
        return response.status_code


def append_lines(path: Path, records: Sequence[Record]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        for record in records:
            line = {"method": record.method, "path": record.path, "body": record.body}
            file.write(json.dumps(line, ensure_ascii=False) + "\n")
