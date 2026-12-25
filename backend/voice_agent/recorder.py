"""Writes what happened back to the backend, without ever making speech wait.

Every call only adds to a queue. One worker first writes the records to a journal file
and then sends them in order. A record leaves the journal only when the backend has
answered for it, so a crash or an outage loses nothing that the disk still has:
`replay_journals` sends the rest later. The agent creates the IDs, so sending twice is
safe.

The journal needs a disk that survives a restart. Without one, records are only safe
from outages of the backend, not from the loss of the machine.
"""

import asyncio
import json
import logging
import random
import time
from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from voice_agent.contract import (
    MAX_RECORDS,
    AnyRecord,
    CheckpointRecord,
    RecordOutcome,
    RecordStatus,
)

logger = logging.getLogger(__name__)

FLUSH_TIMEOUT_S = 10.0
REQUEST_TIMEOUT_S = 5.0
RETRY_DELAYS_S = (0.5, 1.0, 2.0, 4.0, 8.0)
# While the backend is down, try again this often
DOWN_DELAY_S = 5.0
RETRY_STATUSES = frozenset({408, 425, 429})
# How often a record may wait for another one that is not there yet
MAX_WAITS = 5

JOURNAL_SUFFIX = ".journal.jsonl"
REJECTED_SUFFIX = ".rejected.jsonl"
# A journal that changed this recently can belong to an interview that is running
IN_USE_S = 120.0
KEEP_REPLAY_S = 3600.0
# After this time, records that could never be sent are deleted: they hold what a
# candidate said
KEEP_JOURNAL_S = 7 * 24 * 3600.0


@dataclass
class _Entry:
    body: dict[str, Any]
    epoch: int
    waits: int = field(default=0, compare=False)


class _NotSentError(Exception):
    """The backend cannot be reached now. Everything stays in the journal."""


class Recorder(ABC):
    def __init__(self, interview_id: str, folder: Path) -> None:
        self.interview_id = interview_id
        self._folder = folder
        self._queue: asyncio.Queue[AnyRecord | None] = asyncio.Queue()
        self._worker: asyncio.Task[None] | None = None
        self._closed = False

    def add(self, record: AnyRecord) -> None:
        if self._closed:
            logger.error("Record added after closing", extra={"kind": record.kind})
            return
        self._queue.put_nowait(record)
        if self._worker is None:
            self._worker = asyncio.create_task(self._work(), name="recorder")

    async def aclose(self, timeout_s: float = FLUSH_TIMEOUT_S) -> None:
        """Send what is left. What cannot be sent in time stays in the journal."""
        if self._closed:
            return
        self._closed = True
        if self._worker is not None:
            self._queue.put_nowait(None)
            _, pending = await asyncio.wait({self._worker}, timeout=timeout_s)
            if pending:
                self._worker.cancel()
                await asyncio.gather(self._worker, return_exceptions=True)
        await self._finish()

    def _take_all(self) -> tuple[list[AnyRecord], bool]:
        """Everything that waits now, and whether that was the last."""
        records: list[AnyRecord] = []
        while not self._queue.empty():
            record = self._queue.get_nowait()
            if record is None:
                return records, True
            records.append(record)
        return records, False

    @abstractmethod
    async def _work(self) -> None: ...

    async def _finish(self) -> None:
        return None


class LocalRecorder(Recorder):
    """Writes JSON lines to a file, for development without the backend."""

    @property
    def path(self) -> Path:
        return self._folder / f"{self.interview_id}.jsonl"

    async def _work(self) -> None:
        is_last = False
        while not is_last:
            first = await self._queue.get()
            if first is None:
                return
            more, is_last = self._take_all()
            lines = [record.model_dump(mode="json") for record in (first, *more)]
            await asyncio.to_thread(append_lines, self.path, lines)


class HttpRecorder(Recorder):
    def __init__(
        self,
        interview_id: str,
        folder: Path,
        client: httpx.AsyncClient,
        *,
        epoch: int,
    ) -> None:
        super().__init__(interview_id, folder)
        self._client = client
        self._epoch = epoch
        # Its own file for each owner, so that two processes never write to one file
        self._journal = folder / f"{interview_id}.{epoch}{JOURNAL_SUFFIX}"
        self._pending: deque[_Entry] = deque()

    async def _work(self) -> None:
        is_last = False
        while not is_last or self._pending:
            records: list[AnyRecord] = []
            if not self._pending:
                first = await self._queue.get()
                if first is None:
                    return
                records.append(first)
            more, ended = self._take_all()
            is_last = is_last or ended
            await self._write_down([*records, *more])
            refused: list[_Entry] = []
            try:
                await _send_pending(
                    self._client, self.interview_id, self._pending, refused
                )
            except _NotSentError:
                await asyncio.sleep(DOWN_DELAY_S)
                continue
            except Exception:
                # An answer nobody expected. The records are still in the journal
                logger.exception("Records could not be sent")
                await asyncio.sleep(DOWN_DELAY_S)
                continue
            finally:
                await _keep_refused(self._journal, refused)
            if not self._pending:
                await asyncio.to_thread(self._journal.unlink, missing_ok=True)

    async def _write_down(self, records: Sequence[AnyRecord]) -> None:
        if not records:
            return
        entries = [
            _Entry(record.model_dump(mode="json"), self._epoch) for record in records
        ]
        if any(isinstance(record, CheckpointRecord) for record in records):
            _keep_last_checkpoint(self._pending, entries)
        self._pending.extend(entries)
        try:
            await asyncio.to_thread(append_entries, self._journal, entries)
        except OSError:
            # Sending can still work, so the interview goes on
            logger.exception("The journal could not be written")

    async def _finish(self) -> None:
        records, _ = self._take_all()
        await self._write_down(records)
        if self._pending:
            logger.error(
                "Records were not sent, and stay in the journal",
                extra={"count": len(self._pending), "file": self._journal.name},
            )


def _keep_last_checkpoint(waiting: deque[_Entry], new: list[_Entry]) -> None:
    """Only the newest state matters, so older ones that still wait are dropped."""
    last = max(
        index for index, entry in enumerate(new) if entry.body["kind"] == "checkpoint"
    )
    new[:] = [
        entry
        for index, entry in enumerate(new)
        if entry.body["kind"] != "checkpoint" or index == last
    ]
    kept = [entry for entry in waiting if entry.body["kind"] != "checkpoint"]
    waiting.clear()
    waiting.extend(kept)


async def _send_pending(
    client: httpx.AsyncClient,
    interview_id: str,
    pending: deque[_Entry],
    refused: list[_Entry],
) -> None:
    """Send in order until nothing is left. Adds what nobody accepts to `refused`."""
    while pending:
        epoch = pending[0].epoch
        batch = []
        for entry in pending:
            if entry.epoch != epoch or len(batch) == MAX_RECORDS:
                break
            batch.append(entry)
        outcomes = await _send(client, interview_id, epoch, batch)
        for _ in batch:
            pending.popleft()
        again: list[_Entry] = []
        for entry in batch:
            outcome = outcomes.get(entry.body["record_id"])
            if outcome is None or outcome.status is RecordStatus.RETRY:
                entry.waits += 1
                if entry.waits <= MAX_WAITS:
                    again.append(entry)
                    continue
                refused.append(entry)
            elif outcome.status is RecordStatus.REFUSED:
                refused.append(entry)
            else:
                # Saved, or a state that a newer owner has replaced
                continue
            reason = outcome.reason if outcome else "no_outcome"
            logger.error(
                "Record given up", extra={"kind": entry.body["kind"], "reason": reason}
            )
        if again:
            # Before the newer ones, so that the order stays
            pending.extendleft(reversed(again))
            await asyncio.sleep(RETRY_DELAYS_S[again[0].waits - 1])


async def _send(
    client: httpx.AsyncClient, interview_id: str, epoch: int, batch: Sequence[_Entry]
) -> dict[str, RecordOutcome]:
    body = {"epoch": epoch, "records": [entry.body for entry in batch]}
    for delay in (*RETRY_DELAYS_S, None):
        try:
            response = await client.post(
                f"/internal/interviews/{interview_id}/records",
                json=body,
                timeout=REQUEST_TIMEOUT_S,
            )
        except httpx.HTTPError as exc:
            logger.warning("Records not sent", extra={"error": type(exc).__name__})
        else:
            status = response.status_code
            if status == httpx.codes.OK:
                outcomes = response.json()["data"]["outcomes"]
                parsed = [RecordOutcome.model_validate(item) for item in outcomes]
                return {outcome.record_id: outcome for outcome in parsed}
            if status == httpx.codes.NOT_FOUND:
                # The candidate's data was deleted, so their words are not kept either
                return {
                    entry.body["record_id"]: RecordOutcome(
                        record_id=entry.body["record_id"], status=RecordStatus.STALE
                    )
                    for entry in batch
                }
            if status < 500 and status not in RETRY_STATUSES:
                if status in (401, 403):
                    # A wrong token can be corrected, so the records wait
                    raise _NotSentError
                if len(batch) > 1:
                    # Find the one that breaks the contract, and save the others
                    found: dict[str, RecordOutcome] = {}
                    for entry in batch:
                        found |= await _send(client, interview_id, epoch, [entry])
                    return found
                record_id = batch[0].body["record_id"]
                return {
                    record_id: RecordOutcome(
                        record_id=record_id,
                        status=RecordStatus.REFUSED,
                        reason=f"http_{status}",
                    )
                }
        if delay is not None:
            await asyncio.sleep(delay * random.uniform(0.8, 1.2))
    raise _NotSentError


# Later


async def _keep_refused(journal: Path, refused: Sequence[_Entry]) -> None:
    if refused:
        name = journal.name.removesuffix(JOURNAL_SUFFIX) + REJECTED_SUFFIX
        await asyncio.to_thread(append_entries, journal.with_name(name), refused)


async def replay_journals(
    folder: Path, client: httpx.AsyncClient, owned: tuple[str, int] | None = None
) -> int:
    """Send what earlier interviews left behind. Returns how many files are done.

    `owned` is the interview and epoch of the caller. Its earlier owners have stopped,
    so their files do not have to wait.
    """
    done = 0
    for path in await asyncio.to_thread(_find_journals, folder):
        age_s = time.time() - path.stat().st_mtime
        interview_id, epoch = path.name.split(".", 2)[:2]
        is_mine = owned is not None and interview_id == owned[0]
        if is_mine and owned is not None and int(epoch) >= owned[1]:
            continue
        if not is_mine and age_s < IN_USE_S:
            continue
        # Only one process may take a file
        taken = path.with_suffix(f".{random.randrange(10**9)}.replay")
        try:
            path.rename(taken)
        except FileNotFoundError:
            continue
        pending = deque(await asyncio.to_thread(read_entries, taken))
        refused: list[_Entry] = []
        try:
            await _send_pending(client, interview_id, pending, refused)
        except _NotSentError:
            if age_s > KEEP_JOURNAL_S:
                logger.error("Journal deleted after 7 days", extra={"file": path.name})
                taken.unlink(missing_ok=True)
            else:
                # Keeps its age, because renaming does not change it
                taken.rename(path)
            continue
        finally:
            await _keep_refused(path, refused)
        taken.unlink(missing_ok=True)
        done += 1
    return done


def _find_journals(folder: Path) -> list[Path]:
    now = time.time()
    for path in folder.glob("*.replay"):
        # A replay that was stopped halfway. Renaming set the time of this change
        if now - path.stat().st_ctime > KEEP_REPLAY_S:
            path.rename(path.with_suffix("").with_suffix(".jsonl"))
    for path in folder.glob(f"*{REJECTED_SUFFIX}"):
        if now - path.stat().st_mtime > KEEP_JOURNAL_S:
            path.unlink(missing_ok=True)
    return sorted(folder.glob(f"*{JOURNAL_SUFFIX}"))


def read_entries(path: Path) -> list[_Entry]:
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            value = json.loads(line)
            entries.append(_Entry(value["record"], value["epoch"]))
        except (ValueError, KeyError, TypeError):
            # The process can stop in the middle of a line
            logger.warning("Damaged journal line skipped", extra={"file": path.name})
    checkpoints = [entry for entry in entries if entry.body.get("kind") == "checkpoint"]
    return [e for e in entries if e not in checkpoints[:-1]]


def append_entries(path: Path, entries: Sequence[_Entry]) -> None:
    append_lines(path, [{"epoch": e.epoch, "record": e.body} for e in entries])


def append_lines(path: Path, lines: Sequence[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Only this user may read what candidates said
    path.touch(mode=0o600, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        for line in lines:
            file.write(json.dumps(line, ensure_ascii=False) + "\n")
