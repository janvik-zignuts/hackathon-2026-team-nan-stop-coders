"""Builds discussions, and drives a floor manager without any voice."""

import copy
import json
import random
from pathlib import Path
from typing import Any

from voice_agent import contract
from voice_agent.contract import Category, DiscussionRound
from voice_agent.discussion.floor import FloorManager, Listen, Move, Speak
from voice_agent.discussion.memory import (
    CANDIDATE,
    DiscussionMemory,
    Side,
    estimate_seconds,
)

FIXTURES = Path(contract.__file__).parent / "fixtures"
MODERATOR = "abb0a85e-9191-5325-ae37-be5f33299a92"
NANDINI = "858c840b-c247-5be0-bbdc-fb8fca1db59a"  # for
ARJUN = "17628f98-0b1e-5338-9f71-460066657145"  # against
RIYA = "49acb2fc-73d2-56a0-9aba-422587ae4845"  # devil's advocate


def gd_data() -> dict[str, Any]:
    return json.loads((FIXTURES / "sample_gd_plan.json").read_text())


def gd_round(count: int = 3, **changes: Any) -> DiscussionRound:
    data = copy.deepcopy(gd_data()["rounds"][0])
    people = data["participants"]
    for number, stance in enumerate(("for", "neutral")):
        extra = copy.deepcopy(people[0])
        extra |= {
            "participant_id": f"0000000{number}-0000-4000-8000-000000000000",
            "display_name": ("Meera", "Kabir")[number],
            "voice": f"flux-extra{number}-en",
            "stance": stance,
        }
        people.append(extra)
    data["participants"] = people[:count]
    return DiscussionRound.model_validate(data | changes)


def interview_with_gd() -> dict[str, Any]:
    """The sample interview with the sample discussion in front of it."""
    data = json.loads((FIXTURES / "sample_live_plan.json").read_text())
    discussion = gd_data()["rounds"][0]
    for round_ in data["rounds"]:
        round_["ord"] += 1
    data["contract_version"] = 4
    data["rounds"].insert(0, discussion | {"ord": 0, "duration_s": 300})
    data["settings"]["total_duration_s"] += 300
    return data


class Room:
    """A pretend call. AIs say numbered sentences, and time passes as they speak."""

    def __init__(
        self,
        clock: Any,
        round_: DiscussionRound | None = None,
        *,
        seed: int = 1,
        cut_ins: bool = False,
        **floor_options: Any,
    ) -> None:
        self.clock = clock
        self.round = round_ or gd_round()
        self.memory = DiscussionMemory(self.round, "Rahul")
        self.floor = FloorManager(
            self.round,
            self.memory,
            clock=clock,
            rng=random.Random(seed),
            **floor_options,
        )
        self.cut_ins = cut_ins
        self.said: list[tuple[Speak, str]] = []
        self.notes: list[Any] = []
        self.moves: list[Move] = []
        self._count = 0

    def words(self, move: Speak) -> str:
        if move.is_fixed:
            return move.text
        self._count += 1
        count = sum(move.words) // 2
        return " ".join(f"w{self._count}x{n}" for n in range(count)) + "."

    def speak(
        self, move: Speak, text: str | None = None, interrupted_by: str | None = None
    ) -> str:
        text = self.words(move) if text is None else text
        cut = self.floor.plan_cut_in(move, text) if self.cut_ins else None
        seconds = estimate_seconds(text)
        if cut is not None:
            seconds = cut.after_s
            interrupted_by = cut.by_id
        started = self.clock.now
        self.clock.advance(seconds)
        self.memory.add_turn(
            move.speaker_id,
            text,
            started_at=started,
            seconds=seconds,
            now=self.clock.now,
            interrupted_by=interrupted_by,
            is_housekeeping=move.is_fixed,
        )
        self.floor.on_spoken(move, text, interrupted_by=interrupted_by)
        self.said.append((move, text))
        self.notes += self.floor.take_notes()
        self.clock.advance(0.4)
        if cut is not None:
            self.cut_ins = False
            self.speak(self.floor.cut_in_move(cut, move.speaker_id))
            self.cut_ins = True
        return text

    def step(self) -> Move:
        """One move, with a candidate who does nothing."""
        move = self.floor.next_move()
        self.notes += self.floor.take_notes()
        self.moves.append(move)
        if isinstance(move, Speak):
            self.speak(move)
        elif isinstance(move, Listen):
            self.clock.advance(move.seconds)
            self.floor.on_wait_over()
            self.notes += self.floor.take_notes()
        return move

    def run_until(self, wanted: Any, limit: int = 300) -> Move:
        """Go on until a move fits, and return it before it is carried out."""
        for _ in range(limit):
            move = self.floor.next_move()
            self.notes += self.floor.take_notes()
            if wanted(move):
                return move
            self.step()
        raise AssertionError("It never happened.")

    def candidate(
        self,
        text: str,
        category: Category | None = Category.ANSWER,
        seconds: float | None = None,
        cut_off_id: str | None = None,
    ) -> None:
        started = self.clock.now
        self.clock.advance(estimate_seconds(text) if seconds is None else seconds)
        self.memory.add_turn(
            CANDIDATE,
            text,
            started_at=started,
            seconds=self.clock.now - started,
            now=self.clock.now,
        )
        self.floor.on_candidate_turn(text, category, cut_off_id=cut_off_id)
        self.notes += self.floor.take_notes()

    def lines(self) -> list[Any]:
        return [move.line for move, _ in self.said if move.line]

    def categories(self) -> list[str]:
        return [note.category for note in self.notes]

    def side(self, speaker_id: str) -> Side:
        return self.memory.side_of(speaker_id)
