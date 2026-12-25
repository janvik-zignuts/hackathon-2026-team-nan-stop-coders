"""Measures what the candidate did, and combines it with what the AI read.

Pure functions: the same discussion always gives the same facts.
"""

import re
import statistics
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from src.gd_evaluations.constants import (
    AI_WEIGHT,
    BANDS,
    CONTINUE_SECONDS,
    HIGHEST,
    LOWEST,
    MARK_PER_POINT,
    MAX_DIFFERENCE,
    METRIC_WEIGHT,
    MIN_SPEECH_SECONDS,
    MIN_SUBSTANTIVE_TURNS,
    MIN_TURNS_FOR_SHARE,
    MUTED_LONG_PERCENT,
    RESPONSE_SECONDS,
    SCALES,
    SHARE_ABOVE,
    SHARE_BELOW,
    SUBSTANTIVE_WORDS,
    TYPED_WORDS_PER_SECOND,
    Band,
    Competency,
    Confidence,
    Coverage,
    Metric,
    Unit,
)

CANDIDATE = "candidate"
OPENING = "gd_opening"
_FILLERS = re.compile(
    r"\b(?:u+h+m*|u+m+|e+r+m*|h+m+|you know|i mean|basically|actually)\b", re.IGNORECASE
)


@dataclass(frozen=True)
class Line:
    """Something that was said or typed."""

    id: str
    speaker_id: str
    name: str
    text: str
    started_at: datetime
    ended_at: datetime
    phase: str
    is_moderator: bool = False
    is_fixed: bool = False
    is_typed: bool = False
    interrupted_by: str | None = None
    long_pauses: int | None = None

    @property
    def words(self) -> int:
        return len(self.text.split())

    @property
    def seconds(self) -> float:
        if self.is_typed:
            # As if they had said it, so that typing counts like speaking
            return self.words / TYPED_WORDS_PER_SECOND
        return max(0.0, (self.ended_at - self.started_at).total_seconds())


@dataclass(frozen=True)
class Event:
    category: str
    detail: str
    at: datetime


@dataclass(frozen=True)
class Discussion:
    """Everything that is known about one discussion. Lines and events are in order."""

    lines: Sequence[Line]
    events: Sequence[Event]
    names: Mapping[str, str]
    share_min: int
    share_max: int
    has_ledger: bool = True
    points: int = 0
    # Lines in which the candidate answered a point of someone else
    answered_in: Sequence[str | None] = ()
    repeats: int = 0
    off_topic: int = 0
    # None: nobody asked for a summary
    summarised: bool | None = None

    @property
    def own(self) -> list[Line]:
        return [line for line in self.lines if line.speaker_id == CANDIDATE]

    @property
    def substantive(self) -> list[Line]:
        return [line for line in self.own if line.words >= SUBSTANTIVE_WORDS]

    @property
    def speech_seconds(self) -> float:
        return sum(line.seconds for line in self.own)


@dataclass(frozen=True)
class Measured:
    name: Metric
    value: Decimal | None
    unit: Unit
    opportunities: int | None = None
    competency: Competency | None = None
    score: Decimal | None = None


# Facts


@dataclass
class Absence:
    """When the candidate could not be heard: on mute, in a pause, or away."""

    spans: list[tuple[datetime, datetime]] = field(default_factory=list)

    def covers(self, moment: datetime) -> bool:
        return any(start <= moment < end for start, end in self.spans)

    def seconds(self, start: datetime, end: datetime) -> float:
        """How much of a time they were absent. Overlaps count once."""
        total, reached = 0.0, start
        for begin, finish in sorted(self.spans):
            begin, finish = max(begin, reached), min(finish, end)
            if finish > begin:
                total += (finish - begin).total_seconds()
                reached = finish
        return total


_ABSENT = {
    "muted": "unmuted",
    "paused": "resumed",
    "candidate_disconnected": "candidate_rejoined",
}


def find_absence(
    events: Iterable[Event], start: datetime, kinds: Iterable[str]
) -> Absence:
    absence = Absence()
    events = list(events)
    for begins in kinds:
        ends = _ABSENT[begins]
        since: datetime | None = None
        # Only changes are recorded. If it ends first, it was so from the start
        first = next((e for e in events if e.category in (begins, ends)), None)
        if first is not None and first.category == ends:
            since = start
        for event in events:
            if event.category == begins and since is None:
                since = event.at
            elif event.category == ends and since is not None:
                absence.spans.append((since, event.at))
                since = None
        if since is not None:
            # Still so when the last word was said, and afterwards
            absence.spans.append((since, datetime.max.replace(tzinfo=UTC)))
    return absence


def measure(discussion: Discussion) -> list[Measured]:
    """All facts, in the order in which they are shown."""
    if not discussion.lines:
        return []
    facts = _Facts(discussion)
    return [
        *facts.participation(),
        *facts.initiative(),
        *facts.exchange(),
        *facts.information(),
    ]


class _Facts:
    def __init__(self, discussion: Discussion) -> None:
        self._gd = discussion
        lines = discussion.lines
        self._start = lines[0].started_at
        self._end = max(line.ended_at for line in lines)
        self._absence = find_absence(discussion.events, self._start, _ABSENT)
        self._muted = find_absence(discussion.events, self._start, ["muted"])
        self._own = discussion.own
        self._substantive = discussion.substantive
        # The opening is a script, so nobody can come in there
        self._talk = [line for line in lines if line.phase != OPENING]
        self._others = [
            line
            for line in self._talk
            if line.speaker_id != CANDIDATE and not line.is_moderator
        ]
        # After each of these the candidate could have spoken
        self._chances = [
            line
            for line in self._talk
            if line.speaker_id != CANDIDATE and not self._absence.covers(line.ended_at)
        ]

    def participation(self) -> list[Measured]:
        gd = self._gd
        longest = max(self._own, key=lambda line: line.words, default=None)
        invites = [
            event for event in self._list("candidate_invited") if self._is_here(event)
        ]
        answered = sum(
            self._spoke_within(event.at, RESPONSE_SECONDS) for event in invites
        )
        return [
            _shown(Metric.SPEAKING_TIME, gd.speech_seconds, Unit.SECONDS),
            self._share(),
            _shown(Metric.TURNS, len(self._own), Unit.COUNT),
            _shown(
                Metric.AVERAGE_TURN,
                gd.speech_seconds / len(self._own) if self._own else None,
                Unit.SECONDS,
            ),
            _shown(
                Metric.LONGEST_TURN,
                max((line.seconds for line in self._own), default=None),
                Unit.SECONDS,
            ),
            _scored(
                Metric.LONGEST_TURN_WORDS,
                longest.words if longest else None,
                Unit.WORDS,
                len(self._substantive),
            ),
            _shown(Metric.INVITES, len(invites), Unit.COUNT),
            _scored(
                Metric.INVITE_RESPONSE,
                _percent(answered, len(invites)),
                Unit.PERCENT,
                len(invites),
            ),
        ]

    def _share(self) -> Measured:
        gd = self._gd
        total = sum(line.seconds for line in gd.lines if not line.is_moderator)
        value = 100 * gd.speech_seconds / total if total else 0.0
        length = (self._end - self._start).total_seconds()
        absent = self._absence.seconds(self._start, self._end)
        # Someone who could not be heard for a while cannot reach the full target
        target = gd.share_min * (1 - absent / length) if length else gd.share_min
        score = None
        if len(self._others) >= MIN_TURNS_FOR_SHARE:
            if value <= gd.share_max:
                ratio = value / target if target > 0 else 1.0
                score = _to_score(ratio, SHARE_BELOW, higher_is_better=True)
            else:
                ratio = value / gd.share_max
                score = _to_score(ratio, SHARE_ABOVE, higher_is_better=False)
        return Measured(
            Metric.SPEAKING_SHARE,
            _round(value, 2),
            Unit.PERCENT,
            len(self._others),
            Competency.PARTICIPATION,
            score,
        )

    def initiative(self) -> list[Measured]:
        discussed = [line for line in self._own if line.phase != OPENING]
        invites = self._list("candidate_invited")
        own_start = 0
        previous = self._start
        for line in discussed:
            was_asked = any(previous <= e.at <= line.started_at for e in invites)
            own_start += not was_asked
            previous = line.ended_at
        first = discussed[0] if discussed else None
        begin = self._talk[0].started_at if self._talk else self._start
        until_first = None
        chances = 0
        if self._talk:
            end = first.started_at if first else self._end
            until_first = max(
                0.0,
                (end - begin).total_seconds() - self._absence.seconds(begin, end),
            )
            chances = len(self._chances)
        speakers = [line for line in self._talk if not line.is_moderator]
        return [
            _scored(
                Metric.SELF_STARTED,
                _percent(own_start, len(discussed)),
                Unit.PERCENT,
                len(discussed),
            ),
            _scored(Metric.FIRST_CONTRIBUTION, until_first, Unit.SECONDS, chances),
            _shown(
                Metric.SPOKE_FIRST,
                speakers[0].speaker_id == CANDIDATE if speakers else None,
                Unit.YES_NO,
            ),
            _shown(Metric.SUMMARISED, self._gd.summarised, Unit.YES_NO),
        ]

    def exchange(self) -> list[Measured]:
        gd = self._gd
        made = sum(line.interrupted_by == CANDIDATE for line in self._others)
        cut_ins = [
            event
            for event in self._list("cut_in")
            if event.detail.partition(":")[2] == CANDIDATE
        ]
        continued = sum(
            self._spoke_within(event.at, CONTINUE_SECONDS, enough=True)
            for event in cut_ins
        )
        names = [
            name
            for speaker_id, name in gd.names.items()
            if speaker_id != CANDIDATE and name
        ]
        naming = {
            line.id for line in self._own if any(_has(line.text, n) for n in names)
        }
        answering = {line_id for line_id in gd.answered_in if line_id is not None}
        builds = sum(line.id in naming | answering for line in self._substantive)
        ledger = gd.has_ledger
        return [
            _scored(
                Metric.BUILDS_ON_OTHERS,
                _percent(builds, len(self._substantive)),
                Unit.PERCENT,
                # Without the list of points, most answers would be missed
                len(self._substantive) if ledger else 0,
            ),
            _shown(Metric.NAMES_USED, len(naming), Unit.COUNT),
            _shown(Metric.POINTS, gd.points if ledger else None, Unit.COUNT),
            _shown(Metric.ANSWERS, len(gd.answered_in) if ledger else None, Unit.COUNT),
            _shown(Metric.REPEATS, gd.repeats if ledger else None, Unit.COUNT),
            _shown(Metric.OFF_TOPIC, gd.off_topic if ledger else None, Unit.COUNT),
            _scored(
                Metric.INTERRUPTIONS_MADE,
                _percent(made, len(self._others)),
                Unit.PERCENT,
                len(self._others),
            ),
            _shown(Metric.INTERRUPTED, len(cut_ins), Unit.COUNT),
            _scored(
                Metric.POINT_CONTINUED,
                _percent(continued, len(cut_ins)),
                Unit.PERCENT,
                len(cut_ins),
            ),
        ]

    def information(self) -> list[Measured]:
        """Never scored. It helps a person to understand the rest."""
        spoken = [line for line in self._own if not line.is_typed]
        minutes = sum(line.seconds for line in spoken) / 60
        words = sum(line.words for line in spoken)
        fillers = sum(len(_FILLERS.findall(line.text)) for line in spoken)
        pauses = [n for line in spoken if (n := line.long_pauses) is not None]
        return [
            _shown(
                Metric.WORDS_PER_MINUTE,
                words / minutes if minutes else None,
                Unit.PER_MINUTE,
            ),
            _shown(
                Metric.FILLERS, fillers / minutes if minutes else None, Unit.PER_MINUTE
            ),
            _shown(Metric.LONG_PAUSES, sum(pauses) if pauses else None, Unit.COUNT),
            _shown(
                Metric.MUTED_TIME,
                self._muted.seconds(self._start, self._end),
                Unit.SECONDS,
            ),
            _shown(Metric.TYPED, len(self._own) - len(spoken), Unit.COUNT),
        ]

    def _list(self, category: str) -> list[Event]:
        return [event for event in self._gd.events if event.category == category]

    def _is_here(self, event: Event) -> bool:
        return not self._absence.covers(event.at)

    def _spoke_within(
        self, moment: datetime, seconds: float, *, enough: bool = False
    ) -> bool:
        lines = self._substantive if enough else self._own
        return any(
            0 <= (line.started_at - moment).total_seconds() <= seconds for line in lines
        )


def _has(text: str, name: str) -> bool:
    return re.search(rf"\b{re.escape(name)}\b", text, re.IGNORECASE) is not None


def _percent(part: int, whole: int) -> float | None:
    return 100 * part / whole if whole else None


def _round(value: float | Decimal, digits: int = 1) -> Decimal:
    """Half up, because 2.25 has to become 2.3 for everyone."""
    return Decimal(str(value)).quantize(Decimal(10) ** -digits, ROUND_HALF_UP)


def _shown(name: Metric, value: float | None, unit: Unit) -> Measured:
    return Measured(name, None if value is None else _round(float(value), 2), unit)


def _scored(
    name: Metric, value: float | None, unit: Unit, opportunities: int
) -> Measured:
    scale = SCALES[name]
    score = None
    if value is not None and opportunities >= scale.min_opportunities:
        score = _to_score(value, scale.limits, higher_is_better=scale.higher_is_better)
    return Measured(
        name,
        None if value is None else _round(value, 2),
        unit,
        opportunities,
        scale.competency,
        score,
    )


def _to_score(
    value: float, limits: Sequence[float], *, higher_is_better: bool
) -> Decimal:
    for points, limit in zip((5, 4, 3, 2), limits, strict=True):
        if value >= limit if higher_is_better else value <= limit:
            return Decimal(points)
    return LOWEST


def score_metrics(facts: Iterable[Measured]) -> dict[Competency, Decimal]:
    """The average for each competency that has at least one scored fact."""
    found: dict[Competency, list[Decimal]] = {}
    for fact in facts:
        if fact.competency is not None and fact.score is not None:
            found.setdefault(fact.competency, []).append(fact.score)
    return {
        competency: _round(sum(scores, Decimal(0)) / len(scores))
        for competency, scores in found.items()
    }


def find_limits(
    discussion: Discussion, *, has_finished: bool, is_abusive: bool
) -> tuple[list[Coverage], bool]:
    """What limits the score, and whether there is enough for one at all."""
    limits = []
    is_enough = True
    if discussion.speech_seconds < MIN_SPEECH_SECONDS:
        limits.append(Coverage.LITTLE_SPEECH)
        is_enough = False
    if len(discussion.substantive) < MIN_SUBSTANTIVE_TURNS:
        limits.append(Coverage.FEW_TURNS)
        is_enough = False
    if is_abusive:
        limits.append(Coverage.ABUSIVE_END)
    elif not has_finished:
        limits.append(Coverage.ENDED_EARLY)
    if not discussion.has_ledger:
        limits.append(Coverage.NO_LEDGER)
    if discussion.lines:
        start = discussion.lines[0].started_at
        end = max(line.ended_at for line in discussion.lines)
        muted = find_absence(discussion.events, start, ["muted"])
        length = (end - start).total_seconds()
        if length and 100 * muted.seconds(start, end) / length > MUTED_LONG_PERCENT:
            limits.append(Coverage.MUTED_LONG)
    return limits, is_enough


# Scores


def is_far_apart(scores: Sequence[int]) -> bool:
    return bool(scores) and max(scores) - min(scores) > MAX_DIFFERENCE


def join_passes(scores: Sequence[int]) -> Decimal:
    """The average of two passes, or the middle one when a third had to decide."""
    if len(scores) > 2:
        return _round(statistics.median(scores))
    return _round(Decimal(sum(scores)) / len(scores))


def combine(ai_score: Decimal, metric_score: Decimal | None) -> Decimal:
    if metric_score is None:
        score = ai_score
    else:
        score = AI_WEIGHT * ai_score + METRIC_WEIGHT * metric_score
    return min(HIGHEST, max(LOWEST, _round(score)))


def average(scores: Iterable[tuple[Decimal, int]]) -> Decimal:
    """Of (score, weight)."""
    pairs = list(scores)
    weight = sum(share for _, share in pairs)
    if not weight:
        raise ValueError("The weights must not all be 0.")
    return _round(sum((s * share for s, share in pairs), Decimal(0)) / weight)


def find_band(overall: Decimal) -> Band:
    return next(band for limit, band in BANDS if overall >= limit)


def to_mark(overall: Decimal) -> int:
    """On the 0 to 100 scale of all other marks."""
    return int(_round(overall * MARK_PER_POINT, 0))


def rate_confidence(scores: Sequence[int], evidence: int) -> Confidence:
    """Of one competency: how far the passes agreed, and what supports them."""
    if not evidence or is_far_apart(scores):
        return Confidence.LOW
    if evidence == 1 or len(set(scores)) > 1:
        return Confidence.MEDIUM
    return Confidence.HIGH


def rate_overall_confidence(
    confidences: Sequence[Confidence], limits: Sequence[Coverage]
) -> Confidence:
    low = sum(one is Confidence.LOW for one in confidences)
    if low * 3 >= len(confidences):
        return Confidence.LOW
    high = sum(one is Confidence.HIGH for one in confidences)
    if low or limits or high * 2 < len(confidences):
        return Confidence.MEDIUM
    return Confidence.HIGH


def is_same_text(first: str, second: str) -> bool:
    return " ".join(first.split()).casefold() == " ".join(second.split()).casefold()


def format_offset(seconds: float) -> str:
    minutes, rest = divmod(max(0, int(seconds)), 60)
    return f"{minutes:02}:{rest:02}"
