"""Reads every turn in the background and keeps the notes of the discussion.

Speech never waits for it. When a call fails, the discussion goes on with older notes.
"""

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Literal, Protocol

from openai import AsyncOpenAI

from voice_agent import prompts
from voice_agent.contract import ContractModel, DiscussionRound
from voice_agent.discussion.memory import (
    DiscussionMemory,
    Findings,
    FoundPoint,
    Side,
    SpokenTurn,
)

logger = logging.getLogger(__name__)

CALL_LIMIT_S = 12.0
SUMMARISE_AFTER = 4
MIN_WORDS = 4

Concern = Literal["none", "abusive", "distress", "manipulation"]


class _Point(ContractModel):
    label: str
    side: Side


class TurnNotes(ContractModel):
    points: list[_Point]
    rebuts: list[str]
    asks: str | None
    question: str
    is_off_topic: bool
    concern: Concern


class _Preparation(ContractModel):
    name: str
    arguments: list[str]


class _Preparations(ContractModel):
    participants: list[_Preparation]


class _Summary(ContractModel):
    summary: str


class NotesModel(Protocol):
    """Fills in one form."""

    async def fill[T: ContractModel](
        self, form: type[T], instructions: str, data: dict[str, object]
    ) -> T: ...


class OpenAINotesModel:
    def __init__(self, client: AsyncOpenAI, *, model: str) -> None:
        self._client = client.with_options(max_retries=1)
        self._model = model

    async def fill[T: ContractModel](
        self, form: type[T], instructions: str, data: dict[str, object]
    ) -> T:
        completion = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": form.__name__.strip("_").lower(),
                    "strict": True,
                    "schema": form.model_json_schema(),
                },
            },
            reasoning_effort="none",
            max_completion_tokens=900,
            prompt_cache_key="verviq-gd-notes",
        )
        return form.model_validate_json(completion.choices[0].message.content or "")


class Ledger:
    def __init__(
        self,
        round_: DiscussionRound,
        memory: DiscussionMemory,
        model: NotesModel,
        *,
        on_notes: Callable[[SpokenTurn, TurnNotes], None] = lambda _turn, _notes: None,
    ) -> None:
        self._round = round_
        self._memory = memory
        self._model = model
        self._on_notes = on_notes
        self._waiting: asyncio.Queue[SpokenTurn] = asyncio.Queue()
        self._tasks: list[asyncio.Task[None]] = []

    def start(self) -> None:
        self._tasks.append(asyncio.create_task(self._work()))
        if not any(self._memory.notes.values()):
            self._tasks.append(asyncio.create_task(self.prepare()))

    def add(self, turn: SpokenTurn) -> None:
        if not turn.is_housekeeping and len(turn.text.split()) >= MIN_WORDS:
            self._waiting.put_nowait(turn)

    async def _work(self) -> None:
        # One after the other, because each turn is compared with the points before it
        while True:
            turn = await self._waiting.get()
            try:
                await self.read(turn)
                await self.summarise()
            finally:
                self._waiting.task_done()

    async def read(self, turn: SpokenTurn) -> None:
        memory = self._memory
        notes = await self._fill(
            TurnNotes,
            prompts.GD_LEDGER,
            {
                "topic": self._round.topic,
                "people": list(memory.names.values()),
                "known_points": [
                    {
                        "id": point.point_id,
                        "point": point.label,
                        "by": memory.names[point.speaker_id],
                        "side": point.side,
                    }
                    for point in memory.points
                ],
                "speaker": memory.names[turn.speaker_id],
                "turn": turn.text[:4000],
            },
        )
        if notes is None:
            return
        ids = {name.casefold(): one for one, name in memory.names.items()}
        memory.add_findings(
            turn,
            Findings(
                points=[FoundPoint(p.label, p.side) for p in notes.points[:2]],
                rebuts=notes.rebuts,
                asks_id=ids.get((notes.asks or "").casefold()),
                question=notes.question[:300],
                is_off_topic=notes.is_off_topic,
            ),
        )
        memory.use_notes(turn.speaker_id, turn.text)
        self._on_notes(turn, notes)

    async def summarise(self) -> None:
        memory = self._memory
        turns = memory.turns_to_summarise()
        if len(turns) < SUMMARISE_AFTER:
            return
        result = await self._fill(
            _Summary,
            prompts.GD_SUMMARY,
            {
                "topic": self._round.topic,
                "summary_so_far": memory.summary,
                "turns": [
                    [memory.names[turn.speaker_id], turn.text]
                    for turn in turns
                    if turn.text and not turn.is_housekeeping
                ],
            },
        )
        if result is not None:
            memory.summary = result.summary[:1200]
            memory.summarised = turns[-1].number + 1

    async def prepare(self) -> None:
        """Arguments for each participant, so that they do not all say the same."""
        result = await self._fill(
            _Preparations,
            prompts.GD_NOTES,
            {
                "topic": self._round.topic,
                "background": self._round.brief,
                "participants": [
                    {"name": one.display_name, "side": one.stance.value}
                    for one in self._round.participants
                ],
            },
        )
        if result is None:
            return
        ids = {one.display_name: one.participant_id for one in self._round.participants}
        for one in result.participants:
            if one.name in ids:
                self._memory.notes[ids[one.name]] = [
                    " ".join(text.split())[:200] for text in one.arguments[:5]
                ]

    async def _fill[T: ContractModel](
        self, form: type[T], instructions: str, data: dict[str, object]
    ) -> T | None:
        try:
            async with asyncio.timeout(CALL_LIMIT_S):
                return await self._model.fill(form, instructions, data)
        except Exception as exc:
            # The message can contain what was said, so only the type is logged
            logger.warning("Notes not written", extra={"error": type(exc).__name__})
            return None

    async def finish(self, limit_s: float) -> None:
        """Wait a moment for the last turns, then stop."""
        try:
            async with asyncio.timeout(limit_s):
                await self._waiting.join()
        except TimeoutError:
            logger.warning("The last turns have no notes")
        await self.aclose()

    async def aclose(self) -> None:
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
