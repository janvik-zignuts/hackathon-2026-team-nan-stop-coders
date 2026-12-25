"""What everyone in a group discussion remembers: words, points, open questions, time.

Pure Python. The floor manager and the prompts read it, and `ledger.py` fills in what
only a model can find out, such as which argument was answered.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from voice_agent.contract import (
    DiscussionLedgerRecord,
    DiscussionRound,
    DiscussionSummaryRecord,
    LedgerAnswer,
    LedgerPoint,
    LedgerRepeat,
    PointSummary,
    SpeakerSummary,
    Stance,
)
from voice_agent.ids import new_id, utc_now
from voice_agent.relevance import is_repetition

CANDIDATE = "candidate"
# Said word for word in every prompt. Everything before is in the summary
RECENT_TURNS = 8
MAX_POINTS = 50
MAX_ANSWERS = 250
# An open question loses its meaning after this many turns
THREAD_LIFE_TURNS = 6
WORDS_PER_SECOND = 2.6

Side = Literal["for", "against", "neutral"]
_OPPOSITE: dict[Side, Side] = {
    "for": "against",
    "against": "for",
    "neutral": "neutral",
}


def opposite(side: Side) -> Side:
    return _OPPOSITE[side]


def estimate_seconds(text: str) -> float:
    return len(text.split()) / WORDS_PER_SECOND


@dataclass
class SpokenTurn:
    number: int
    speaker_id: str
    text: str
    started_at: float
    seconds: float
    # `candidate`, or the ID of the AI participant who cut in
    interrupted_by: str | None = None
    # What the ledger should not read as an argument, such as "you are on mute"
    is_housekeeping: bool = False
    # Of the saved transcript, so that a point can be found in it
    record_id: str | None = None


@dataclass
class Point:
    point_id: str
    label: str
    speaker_id: str
    side: Side
    turn: int
    rebutted_by: list[str] = field(default_factory=list)
    record_id: str | None = None


@dataclass
class Answer:
    """Someone answered a point of another person."""

    point_id: str
    speaker_id: str
    record_id: str | None


@dataclass
class Repeat:
    label: str
    record_id: str | None


@dataclass
class Thread:
    """Something that waits for an answer from one person."""

    from_id: str
    to_id: str
    text: str
    turn: int


@dataclass
class SpeakerStats:
    seconds: float = 0.0
    turns: int = 0
    interruptions_made: int = 0
    interruptions_received: int = 0
    last_spoke_at: float | None = None


@dataclass(frozen=True)
class FoundPoint:
    label: str
    side: Side


@dataclass(frozen=True)
class Findings:
    """What a model read in one turn. Names of people are already resolved to IDs."""

    points: Sequence[FoundPoint] = ()
    rebuts: Sequence[str] = ()
    asks_id: str | None = None
    question: str = ""
    is_off_topic: bool = False


class DiscussionMemory:
    def __init__(self, round_: DiscussionRound, candidate_name: str) -> None:
        self.names = {CANDIDATE: candidate_name}
        if round_.moderator is not None:
            moderator = round_.moderator
            self.names[moderator.participant_id] = moderator.display_name
        for one in round_.participants:
            self.names[one.participant_id] = one.display_name
        self._round = round_
        self.moderator_id = (
            round_.moderator.participant_id if round_.moderator else None
        )
        self.turns: list[SpokenTurn] = []
        self.points: list[Point] = []
        self.threads: list[Thread] = []
        self.stats = {speaker_id: SpeakerStats() for speaker_id in self.names}
        self.summary = ""
        # Turns that the summary already covers
        self.summarised = 0
        # Points each participant still wants to make
        self.notes: dict[str, list[str]] = {
            one.participant_id: [] for one in round_.participants
        }
        # What someone was saying when they were cut off
        self.unfinished: dict[str, str] = {}
        # Points of others that the candidate answered
        self.answered_by_candidate: list[str] = []
        self.answers: list[Answer] = []
        # Only of the candidate
        self.repeated_points: list[Repeat] = []
        self.off_topic: list[str] = []

    # What was said

    def add_turn(
        self,
        speaker_id: str,
        text: str,
        *,
        started_at: float,
        seconds: float,
        now: float,
        interrupted_by: str | None = None,
        is_housekeeping: bool = False,
        record_id: str | None = None,
    ) -> SpokenTurn:
        turn = SpokenTurn(
            number=len(self.turns),
            speaker_id=speaker_id,
            text=text,
            started_at=started_at,
            seconds=max(0.0, seconds),
            interrupted_by=interrupted_by,
            is_housekeeping=is_housekeeping,
            record_id=record_id,
        )
        self.turns.append(turn)
        stats = self.stats[speaker_id]
        stats.seconds += turn.seconds
        stats.turns += 1
        stats.last_spoke_at = now
        if interrupted_by is not None:
            stats.interruptions_received += 1
            self.stats[interrupted_by].interruptions_made += 1
        # Whoever speaks has had the chance to answer
        self.threads = [
            thread
            for thread in self.threads
            if thread.to_id != speaker_id
            and turn.number - thread.turn <= THREAD_LIFE_TURNS
        ]
        # Everybody hears who is asked something, without waiting for a model
        if not is_housekeeping and "?" in text:
            asked_id = self.find_named(text, besides=speaker_id)
            if asked_id is not None:
                self._open_thread(speaker_id, asked_id, text, turn.number)
        return turn

    def find_named(self, text: str, *, besides: str) -> str | None:
        """The last person who is called by name in the text."""
        found: tuple[int, str] | None = None
        for speaker_id, name in self.names.items():
            if speaker_id in (besides, self.moderator_id):
                continue
            for match in re.finditer(rf"\b{re.escape(name)}\b", text, re.IGNORECASE):
                if found is None or match.start() > found[0]:
                    found = (match.start(), speaker_id)
        return found[1] if found else None

    def _open_thread(self, from_id: str, to_id: str, text: str, turn: int) -> None:
        self.threads = [thread for thread in self.threads if thread.to_id != to_id]
        self.threads.append(Thread(from_id, to_id, text[-300:], turn))

    def keep_unfinished(self, speaker_id: str, planned: str, spoken: str) -> None:
        """What they did not get to say, so that they can come back to it."""
        rest = planned[len(spoken) :].strip() if planned.startswith(spoken) else planned
        if len(rest.split()) >= 5:
            self.unfinished[speaker_id] = rest

    # What a model found

    def add_findings(self, turn: SpokenTurn, findings: Findings) -> None:
        known = {point.point_id: point for point in self.points}
        for point_id in findings.rebuts:
            point = known.get(point_id)
            if point is None or point.speaker_id == turn.speaker_id:
                continue
            if turn.speaker_id not in point.rebutted_by:
                point.rebutted_by.append(turn.speaker_id)
            if turn.speaker_id == CANDIDATE:
                self.answered_by_candidate.append(point_id)
            if len(self.answers) < MAX_ANSWERS:
                self.answers.append(Answer(point_id, turn.speaker_id, turn.record_id))
        for found in findings.points:
            label = " ".join(found.label.split())[:200]
            if not label:
                continue
            if self.has_point(label):
                if (
                    turn.speaker_id == CANDIDATE
                    and len(self.repeated_points) < MAX_POINTS
                ):
                    self.repeated_points.append(Repeat(label, turn.record_id))
                continue
            if len(self.points) >= MAX_POINTS:
                continue
            self.points.append(
                Point(
                    point_id=f"p{len(self.points) + 1}",
                    label=label,
                    speaker_id=turn.speaker_id,
                    side=found.side,
                    turn=turn.number,
                    record_id=turn.record_id,
                )
            )
        is_candidate = turn.speaker_id == CANDIDATE
        if findings.is_off_topic and is_candidate and turn.record_id is not None:
            self.off_topic = [*self.off_topic, turn.record_id][:MAX_POINTS]
        asked = findings.asks_id
        is_new = turn.number >= len(self.turns) - 1
        if asked in self.names and asked != turn.speaker_id and is_new:
            self._open_thread(
                turn.speaker_id, asked, findings.question or turn.text, turn.number
            )

    def has_point(self, label: str) -> bool:
        return is_repetition(label, (point.label for point in self.points))

    def repeats(self, speaker_id: str, text: str) -> bool:
        """Whether a sentence says again what was already said, almost word for word."""
        earlier = [
            sentence
            for turn in self.turns
            if not turn.is_housekeeping
            for sentence in _sentences(turn.text)
        ]
        return any(is_repetition(one, earlier) for one in _sentences(text))

    def use_notes(self, speaker_id: str, text: str) -> None:
        """Drop the notes that they have now said."""
        notes = self.notes.get(speaker_id)
        if notes:
            said = _sentences(text)
            self.notes[speaker_id] = [
                note for note in notes if not is_repetition(note, said)
            ]

    # What the floor manager asks

    def share(self, speaker_id: str) -> float:
        """Percent of the speaking time, without the moderator."""
        total = sum(
            stats.seconds
            for one, stats in self.stats.items()
            if one != self.moderator_id
        )
        return 100 * self.stats[speaker_id].seconds / total if total else 0.0

    @property
    def total_seconds(self) -> float:
        return sum(stats.seconds for stats in self.stats.values())

    @property
    def last_turn(self) -> SpokenTurn | None:
        return next((t for t in reversed(self.turns) if not t.is_housekeeping), None)

    def leading_side(self) -> Side:
        """The side with more points that nobody has answered yet."""
        counts = {"for": 0, "against": 0, "neutral": 0}
        for point in self.points:
            if not point.rebutted_by:
                counts[point.side] += 1
        if counts["for"] == counts["against"]:
            return "neutral"
        return "for" if counts["for"] > counts["against"] else "against"

    def side_of(self, speaker_id: str) -> Side:
        """The side someone argues now. Only the devil's advocate changes it."""
        for one in self._round.participants:
            if one.participant_id != speaker_id:
                continue
            if one.stance is Stance.FOR:
                return "for"
            if one.stance is Stance.AGAINST:
                return "against"
            if one.stance is Stance.DEVILS_ADVOCATE:
                return opposite(self.leading_side())
        return "neutral"

    def recent(self, count: int = RECENT_TURNS) -> list[SpokenTurn]:
        return self.turns[-count:]

    def turns_to_summarise(self) -> list[SpokenTurn]:
        return self.turns[self.summarised : max(self.summarised, self._summary_end)]

    @property
    def _summary_end(self) -> int:
        return len(self.turns) - RECENT_TURNS

    # Saving

    def snapshot(self) -> dict[str, Any]:
        return {
            "turns": [asdict(turn) for turn in self.turns[-RECENT_TURNS:]],
            "turn_count": len(self.turns),
            "points": [asdict(point) for point in self.points],
            "threads": [asdict(thread) for thread in self.threads],
            "stats": {one: asdict(stats) for one, stats in self.stats.items()},
            "summary": self.summary,
            "notes": self.notes,
            "unfinished": self.unfinished,
            "answered_by_candidate": self.answered_by_candidate,
            "answers": [asdict(answer) for answer in self.answers],
            "repeats": [asdict(repeat) for repeat in self.repeated_points],
            "off_topic": self.off_topic,
        }

    def restore(self, state: dict[str, Any]) -> None:
        # Only the recent words are saved, so the others leave a gap of the same length
        turns = [SpokenTurn(**turn) for turn in state["turns"]]
        missing = state["turn_count"] - len(turns)
        self.turns = [
            SpokenTurn(number, CANDIDATE, "", 0.0, 0.0, is_housekeeping=True)
            for number in range(missing)
        ] + turns
        self.summarised = missing
        self.points = [Point(**point) for point in state["points"]]
        self.threads = [Thread(**thread) for thread in state["threads"]]
        for one, stats in state["stats"].items():
            if one in self.stats:
                self.stats[one] = SpeakerStats(**stats)
        self.summary = state["summary"]
        self.notes = {one: list(notes) for one, notes in state["notes"].items()}
        self.unfinished = dict(state["unfinished"])
        self.answered_by_candidate = list(state["answered_by_candidate"])
        self.answers = [Answer(**answer) for answer in state["answers"]]
        self.repeated_points = [Repeat(**repeat) for repeat in state["repeats"]]
        self.off_topic = list(state["off_topic"])

    def describe(
        self,
        *,
        duration_s: float,
        has_finished: bool,
        invites: int,
        unanswered_invites: int,
        muted_reminders: int,
        candidate_summarised: bool | None,
    ) -> DiscussionSummaryRecord:
        """The facts for a later assessment. Shares count the moderator too."""
        total = self.total_seconds
        points = {point.point_id: point for point in self.points}
        answered = dict.fromkeys(self.answered_by_candidate)
        return DiscussionSummaryRecord(
            record_id=new_id(),
            at=utc_now(),
            round_id=self._round.round_id,
            topic=self._round.topic,
            duration_s=max(0, round(duration_s)),
            has_finished=has_finished,
            speakers=[
                SpeakerSummary(
                    speaker_id=one,
                    name=self.names[one],
                    is_moderator=one == self.moderator_id,
                    speaking_s=round(stats.seconds, 1),
                    share=round(100 * stats.seconds / total, 1) if total else 0,
                    turns=stats.turns,
                    interruptions_made=stats.interruptions_made,
                    interruptions_received=stats.interruptions_received,
                )
                for one, stats in self.stats.items()
            ],
            invites=invites,
            unanswered_invites=unanswered_invites,
            muted_reminders=muted_reminders,
            candidate_points=_summarise(
                point for point in self.points if point.speaker_id == CANDIDATE
            ),
            responded_to=_summarise(points[one] for one in answered if one in points),
            candidate_summarised=candidate_summarised,
        )

    def list_points(self) -> DiscussionLedgerRecord:
        """Everything that was argued, and where it can be read."""
        return DiscussionLedgerRecord(
            record_id=new_id(),
            at=utc_now(),
            round_id=self._round.round_id,
            points=[
                LedgerPoint(
                    point_id=point.point_id,
                    label=point.label,
                    speaker_id=point.speaker_id,
                    side=point.side,
                    line_id=point.record_id,
                )
                for point in self.points
            ],
            answers=[
                LedgerAnswer(
                    point_id=answer.point_id,
                    speaker_id=answer.speaker_id,
                    line_id=answer.record_id,
                )
                for answer in self.answers
            ],
            repeats=[
                LedgerRepeat(label=repeat.label, line_id=repeat.record_id)
                for repeat in self.repeated_points
            ],
            off_topic_line_ids=self.off_topic,
        )


def _summarise(points: Iterable[Point]) -> list[PointSummary]:
    return [
        PointSummary(
            label=point.label,
            speaker_id=point.speaker_id,
            side=point.side,
            rebutted_by=point.rebutted_by,
        )
        for point in points
    ]


def _sentences(text: str) -> list[str]:
    """Only those long enough to hold an argument."""
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [part for part in parts if len(part.split()) >= 6]
