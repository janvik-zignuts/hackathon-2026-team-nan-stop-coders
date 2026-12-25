"""Decides who speaks next in a group discussion, and when. The model never does.

Pure Python: the clock and the random numbers come from outside, and nothing is called.
The runner asks `next_move`, carries the move out, and reports what really happened. It
may ask `look_ahead` while someone still speaks, to prepare the next words early.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import StrEnum, auto
from typing import Any

from voice_agent.contract import (
    CandidateStance,
    Category,
    Conclusion,
    DiscussionFormat,
    DiscussionParticipant,
    DiscussionRound,
    EndReason,
    Personality,
    Tendency,
    Verbosity,
)
from voice_agent.discussion.lines import GdLine, GdLinePicker, join_names
from voice_agent.discussion.memory import (
    CANDIDATE,
    DiscussionMemory,
    estimate_seconds,
    opposite,
)

WORDS: dict[Verbosity, tuple[int, int]] = {
    Verbosity.SHORT: (15, 25),
    Verbosity.MEDIUM: (25, 45),
    Verbosity.LONG: (45, 70),
}
OPENING_WORDS = (55, 75)
INVITE_WORDS = (12, 25)
SUMMARY_WORDS = (50, 70)
_EAGERNESS = {
    Personality.ASSERTIVE: 0.6,
    Personality.EMOTIONAL: 0.3,
    Personality.BALANCED: 0.0,
    Personality.ANALYTICAL: 0.0,
    Personality.RESERVED: -0.6,
}
_CUT_IN_CHANCE = {Tendency.LOW: 0.1, Tendency.MEDIUM: 0.25, Tendency.HIGH: 0.45}


@dataclass(frozen=True)
class FloorLimits:
    """Seconds, unless the name says something else."""

    warn_before_end: float = 120
    # For the conclusion. At most a fifth of the discussion
    conclude_before_end: float = 60
    overrun: float = 45
    invite_every: float = 60
    invite_wait: float = 8
    # Far below the target share, someone invites them before the usual silence is over
    invite_early: float = 20
    unmuted_wait: float = 6
    summary_wait: float = 12
    # For a summary that has only begun
    summary_more: float = 5
    # When nobody can hear them, the reminder comes sooner
    muted_wait: float = 4
    asked_wait: float = 5
    yield_chance: float = 0.6
    summary_words: int = 12
    distress_wait: float = 15
    cut_in_every: float = 45
    cut_in_after: float = 8
    cut_in_before_end: float = 1.5
    interrupt_candidate_every: float = 180
    balance_every: float = 120
    # Percent above the highest target share
    dominant_by: float = 20
    redirect_every: float = 60
    # Shares mean nothing before this much was said
    share_counts_after: float = 90
    short_reply_words: int = 4


class Phase(StrEnum):
    OPENING = "opening"
    OPENING_STATEMENTS = "opening_statements"
    DISCUSSION = "discussion"
    CONCLUSION = "conclusion"
    ENDED = "ended"


class Purpose(StrEnum):
    """What a turn is for. The prompt explains each one that a model writes."""

    FIXED = auto()
    OPENING_STATEMENT = auto()
    ARGUE = auto()
    REBUT = auto()
    ANSWER = auto()
    RESPOND_TO_CANDIDATE = auto()
    CLARIFY = auto()
    INTERRUPT = auto()
    INVITE = auto()
    SUMMARISE = auto()


@dataclass(frozen=True)
class Speak:
    speaker_id: str
    purpose: Purpose
    # Said as it is. Otherwise a model writes it, and this is what to say without one
    text: str = ""
    line: GdLine | None = None
    # Whom or what it is about
    target_id: str | None = None
    words: tuple[int, int] = WORDS[Verbosity.MEDIUM]
    # Someone who starts to talk over the candidate must not wait for silence
    talks_over_candidate: bool = False
    # An AI took the floor, so it starts at once
    cuts_in: bool = False

    @property
    def is_fixed(self) -> bool:
        return self.purpose is Purpose.FIXED


@dataclass(frozen=True)
class Listen:
    """Leave the floor to the candidate."""

    seconds: float


@dataclass(frozen=True)
class Finish:
    # None: the discussion came to its end, and the call may go on
    reason: EndReason | None


Move = Speak | Listen | Finish


@dataclass(frozen=True)
class CutIn:
    by_id: str
    after_s: float


@dataclass(frozen=True)
class Note:
    """Something to record, such as an invitation or a new phase."""

    category: str
    detail: str = ""


class _Waiting(StrEnum):
    """What we asked the candidate for."""

    NOTHING = auto()
    OPENING = auto()
    INVITE = auto()
    NUDGE = auto()
    UNMUTE = auto()
    UNMUTE_AGAIN = auto()
    HEARD_AGAIN = auto()
    WHY = auto()
    SUMMARY = auto()
    SUMMARY_NUDGE = auto()
    SUMMARY_MORE = auto()
    ASKED = auto()
    DISTRESS = auto()


# The wait that comes after these lines
_WAITS: dict[GdLine, _Waiting] = {
    GdLine.YOUR_OPENING: _Waiting.OPENING,
    GdLine.INVITE: _Waiting.INVITE,
    GdLine.NUDGE: _Waiting.NUDGE,
    GdLine.MUTED: _Waiting.UNMUTE,
    GdLine.MUTED_TALKING: _Waiting.UNMUTE,
    GdLine.MUTED_AGAIN: _Waiting.UNMUTE_AGAIN,
    GdLine.HEARD_AGAIN: _Waiting.HEARD_AGAIN,
    GdLine.YIELD: _Waiting.HEARD_AGAIN,
    GdLine.WHY: _Waiting.WHY,
    GdLine.ASK_SUMMARY: _Waiting.SUMMARY,
    GdLine.NUDGE_SUMMARY: _Waiting.SUMMARY_NUDGE,
    GdLine.DISTRESS: _Waiting.DISTRESS,
}
_REDIRECTED = frozenset(
    {Category.MANIPULATION, Category.SCORE_REQUEST, Category.ANSWER_REQUEST}
)


@dataclass
class _Mute:
    """One time that the candidate is muted."""

    # Reminders for this mute. After two, nobody mentions it again
    reminders: int = 0
    was_seen_talking: bool = False
    has_microphone: bool = True


@dataclass
class _Script:
    """Lines that belong together. One that was cut off is said again, once."""

    lines: list[Speak] = field(default_factory=list)
    has_repeated: bool = False


class FloorManager:
    def __init__(
        self,
        round_: DiscussionRound,
        memory: DiscussionMemory,
        *,
        clock: Callable[[], float],
        rng: random.Random | None = None,
        limits: FloorLimits | None = None,
        has_interview_next: bool = False,
    ) -> None:
        self._round = round_
        self._memory = memory
        self._clock = clock
        self._rng = rng or random.Random()
        self._limits = limits or FloorLimits()
        self._lines = GdLinePicker(self._rng.choice)
        self._has_interview_next = has_interview_next
        self._people = {one.participant_id: one for one in round_.participants}

        self.phase = Phase.OPENING
        self._started_at: float | None = None
        self._script = _Script()
        # Who still gives an opening statement
        self._openings: list[str] = []
        self._waiting = _Waiting.NOTHING
        # Whoever invited the candidate also encourages them
        self._inviter: str | None = None
        self._mute: _Mute | None = None
        self._was_unmuted = False
        self._mentioned_mute_at_start = False

        self._was_warned = False
        self._summary_asked = False
        self.candidate_summarised: bool | None = None
        self._summary_done = False
        self._summary_words = 0
        self.has_finished = False
        self._ending: EndReason | None = None

        self._discussion_at: float | None = None
        self._last_invite_at: float | None = None
        self._last_cut_in_at: float | None = None
        self._last_interrupt_at: float | None = None
        self._last_balance_at: float | None = None
        self._last_redirect_at: float | None = None
        self._abusive_turns = 0
        self._has_asked_why = False
        # A candidate turn that nobody has answered yet
        self._open_reply: str | None = None
        self._pending: Speak | None = None
        self._next_speaker: str | None = None
        self._is_off_topic = False

        self.invites = 0
        self.unanswered_invites = 0
        self.muted_reminders = 0
        self._notes: list[Note] = []

    # What the runner reads

    @property
    def has_ended(self) -> bool:
        return self.phase is Phase.ENDED

    @property
    def elapsed_s(self) -> float:
        return 0.0 if self._started_at is None else self._clock() - self._started_at

    @property
    def time_left_s(self) -> float:
        return max(0.0, self._round.duration_s - self.elapsed_s)

    @property
    def is_candidate_muted(self) -> bool:
        return self._mute is not None

    @property
    def is_waiting_for_candidate(self) -> bool:
        return self._waiting is not _Waiting.NOTHING

    def take_notes(self) -> list[Note]:
        notes, self._notes = self._notes, []
        return notes

    def fallback_text(self, move: Speak) -> str:
        """What to say when the model wrote nothing usable."""
        last = self._memory.last_turn
        if move.purpose is Purpose.CLARIFY and last is not None:
            return next(
                (
                    turn.text
                    for turn in reversed(self._memory.turns)
                    if turn.speaker_id == move.speaker_id and turn.text
                ),
                self._line(GdLine.CARRY_ON),
            )
        return move.text or self._line(GdLine.CARRY_ON)

    # Deciding

    def start(self) -> None:
        self._started_at = self._clock()
        self._notes.append(Note("phase_change", Phase.OPENING.value))
        self._script = _Script(self._write_opening())

    def next_move(self, prepared: Speak | None = None) -> Move:
        """What happens now. Every call may move the discussion on.

        `prepared` is a turn from `look_ahead` whose words are ready. It is taken when it
        still does what is needed now, whoever would have been chosen this time.
        """
        move = self._next_move()
        if (
            prepared is not None
            and isinstance(move, Speak)
            and _does_the_same(prepared, move)
        ):
            return prepared
        return move

    def _next_move(self) -> Move:
        if self._started_at is None:
            self.start()
        if self._ending is not None and self._pending is None:
            self._set_phase(Phase.ENDED)
        if self.has_ended:
            return Finish(self._ending)
        if self._pending is not None:
            return self._pending
        wait_s = self._wait_s()
        if wait_s is not None:
            return Listen(wait_s)
        return self._choose(ahead_s=0)

    def look_ahead(self, after: Speak, text: str) -> Speak | None:
        """The likely next turn, if `after` is said to its end and nobody comes in.

        Only turns that a model writes are worth preparing. Nothing changes here.
        """
        if (
            self.phase is not Phase.DISCUSSION
            or self._pending is not None
            or after.line in _WAITS
            or after.purpose is Purpose.INVITE
            or self._asks_candidate(after, text)
        ):
            return None
        move = self._choose(ahead_s=estimate_seconds(text), after=(after, text))
        if isinstance(move, Speak) and not move.is_fixed:
            return move
        return None

    def look_ahead_of_candidate(self, text: str) -> Speak | None:
        """Who would answer the candidate, when they have probably finished."""
        if self.phase is not Phase.DISCUSSION or self._is_short(text):
            return None
        return self._reply_to_candidate(text)

    def plan_cut_in(self, move: Speak, text: str) -> CutIn | None:
        """Whether another AI cuts this turn off, and after how many seconds."""
        limits = self._limits
        latest = estimate_seconds(text) - limits.cut_in_before_end
        if (
            self.phase is not Phase.DISCUSSION
            or move.is_fixed
            or move.purpose is Purpose.INVITE
            or move.speaker_id == self._memory.moderator_id
            or latest <= limits.cut_in_after
            or not self._is_over(self._last_cut_in_at, limits.cut_in_every)
            or self._asks_candidate(move, text)
        ):
            return None
        side = self._memory.side_of(move.speaker_id)
        others = [one for one in self._people if one != move.speaker_id]
        # Someone of the other side is the most likely one
        self._rng.shuffle(others)
        others.sort(key=lambda one: self._memory.side_of(one) != opposite(side))
        for one in others:
            if (
                self._rng.random()
                < _CUT_IN_CHANCE[self._people[one].interrupt_tendency]
            ):
                after_s = self._rng.uniform(limits.cut_in_after, latest)
                return CutIn(one, after_s)
        return None

    def cut_in_move(self, cut_in: CutIn, target_id: str) -> Speak:
        return Speak(
            cut_in.by_id,
            Purpose.INTERRUPT,
            target_id=target_id,
            words=self._words(cut_in.by_id),
            cuts_in=True,
        )

    def interrupt_candidate(self, talking_s: float) -> Speak | None:
        """A polite way in, when the candidate has talked for very long."""
        if (
            not self._round.may_interrupt_candidate
            or self.phase is not Phase.DISCUSSION
            or talking_s < self._round.interrupt_candidate_after_s
            or not self._is_over(
                self._last_interrupt_at, self._limits.interrupt_candidate_every
            )
        ):
            return None
        speaker_id = self._memory.moderator_id or self._pick(avoid=None).participant_id
        return replace(
            self._fixed(speaker_id, GdLine.INTERRUPT_CANDIDATE),
            talks_over_candidate=True,
        )

    # What happened

    def on_spoken(self, move: Speak, text: str, *, interrupted_by: str | None) -> None:
        """An AI has spoken, to the end or not."""
        now = self._clock()
        was_heard = interrupted_by is None or len(text.split()) >= 6
        if move is self._pending:
            self._pending = None
        if self._next_speaker == move.speaker_id and not move.is_fixed:
            self._next_speaker = None
        if move.cuts_in and text:
            self._last_cut_in_at = now
            self._notes.append(Note("cut_in", f"{move.speaker_id}:{move.target_id}"))
        if move.talks_over_candidate:
            self._last_interrupt_at = now
            self._notes.append(Note("cut_in", f"{move.speaker_id}:{CANDIDATE}"))
            self._next_speaker = (
                move.speaker_id if move.speaker_id in self._people else None
            )
        if move.purpose is Purpose.RESPOND_TO_CANDIDATE and text:
            self._open_reply = None
        if move.purpose is Purpose.CLARIFY:
            self._open_reply = None
        if move.purpose is Purpose.SUMMARISE and was_heard:
            self._summary_done = True
        if move.purpose is Purpose.INVITE or move.line is GdLine.INVITE:
            self._note_invite(move, now)
        self._on_line(move, was_heard=was_heard, now=now)
        if self._asks_candidate(move, text) and self._waiting is _Waiting.NOTHING:
            self._waiting = _Waiting.ASKED
            self._last_invite_at = now
        if self._openings and move.purpose is Purpose.OPENING_STATEMENT:
            self._openings.pop(0)
        if interrupted_by is not None:
            # They are talking, so there is nothing to wait for
            self._waiting = _Waiting.NOTHING

    def _on_line(self, move: Speak, *, was_heard: bool, now: float) -> None:
        line = move.line
        if self._script.lines and move is self._script.lines[0]:
            if was_heard or self._script.has_repeated:
                self._script.lines.pop(0)
                self._script.has_repeated = False
            else:
                self._script.has_repeated = True
        if line is None:
            return
        self._waiting = _WAITS.get(line, _Waiting.NOTHING)
        if line is GdLine.MUTED_AGAIN and not self._summary_asked:
            # It says that the others carry on, so they do
            self._waiting = _Waiting.NOTHING
        match line:
            case GdLine.MUTED | GdLine.MUTED_AGAIN | GdLine.MUTED_TALKING:
                self.muted_reminders += 1
                self._last_invite_at = now
                if self._mute is not None:
                    self._mute.reminders += 1
                    if line is GdLine.MUTED_AGAIN:
                        self._mute.reminders = max(2, self._mute.reminders)
                self._notes.append(
                    Note("candidate_muted_when_invited", move.speaker_id)
                )
            case GdLine.NO_MICROPHONE:
                self.muted_reminders += 1
                self._last_invite_at = now
                if self._mute is not None:
                    self._mute.reminders = 2
                self._notes.append(Note("candidate_muted_when_invited", "no_device"))
            case GdLine.HEARD_AGAIN:
                self._was_unmuted = False
            case GdLine.TIME_WARNING:
                self._was_warned = True
                self._notes.append(Note("time_warning", str(round(self.time_left_s))))
            case GdLine.ASK_SUMMARY:
                self._summary_asked = True
            case GdLine.THANKS:
                self.has_finished = True
                self._set_phase(Phase.ENDED)
            case GdLine.WHY:
                self._has_asked_why = True
                self._open_reply = None
            case GdLine.HEAR_OTHERS:
                self._last_balance_at = now
                self._next_speaker = move.target_id
            case GdLine.REDIRECT | GdLine.ABUSIVE | GdLine.DISTRESS:
                self._open_reply = None
            case GdLine.BACK_TO_TOPIC:
                self._last_redirect_at = now
                self._is_off_topic = False
                self._notes.append(Note("off_topic_redirect", move.speaker_id))
            case _:
                pass

    def _note_invite(self, move: Speak, now: float) -> None:
        self.invites += 1
        self._inviter = move.speaker_id
        self._last_invite_at = now
        self._waiting = _Waiting.INVITE
        silent_s = self._candidate_silence_s(now)
        reason = "silence" if silent_s >= self._round.invite_after_s else "low_share"
        self._notes.append(Note("candidate_invited", f"{move.speaker_id}:{reason}"))

    def on_candidate_turn(
        self,
        text: str,
        category: Category | None = None,
        *,
        cut_off_id: str | None = None,
    ) -> None:
        """The candidate has said something that is more than a sound.

        `cut_off_id` is the participant whom they interrupted with it.
        """
        waiting, self._waiting = self._waiting, _Waiting.NOTHING
        self._was_unmuted = False
        if category is Category.ABUSIVE:
            self._abusive_turns += 1
            is_over = self._abusive_turns > 1
            line = GdLine.ABUSIVE_END if is_over else GdLine.ABUSIVE
            self._pending = self._lead(line)
            if is_over:
                self._ending = EndReason.ABUSIVE
            return
        if category is Category.DISTRESS:
            self._pending = self._lead(GdLine.DISTRESS)
            return
        if category in _REDIRECTED:
            if self._is_over(self._last_redirect_at, self._limits.redirect_every):
                self._last_redirect_at = self._clock()
                self._pending = self._lead(GdLine.REDIRECT)
            return
        if self._summary_asked and not self._summary_done:
            self._hear_summary(text, category)
            return
        if waiting is _Waiting.OPENING:
            self._leave_opening()
            return
        if self.phase is Phase.OPENING_STATEMENTS and self._openings[:1] == [CANDIDATE]:
            self._openings.pop(0)
            return
        if category is Category.CLARIFICATION and self.phase is Phase.DISCUSSION:
            last = self._last_ai()
            self._pending = Speak(
                last or self._pick(avoid=None).participant_id,
                Purpose.CLARIFY,
                target_id=CANDIDATE,
                words=INVITE_WORDS,
            )
            return
        if self.phase is Phase.OPENING and self._script.lines:
            # A greeting. The moderator goes on
            return
        if (
            cut_off_id is not None
            and self._is_short(text)
            and self._rng.random() < self._limits.yield_chance
        ):
            # Both started at once, and the candidate stopped
            self._pending = self._lead(GdLine.YIELD, by=cut_off_id)
            return
        # They may go on after a pause, before anyone has answered
        self._open_reply = f"{self._open_reply or ''} {text}".strip()

    def _hear_summary(self, text: str, category: Category | None) -> None:
        if category is Category.CLARIFICATION:
            self._pending = self._lead(GdLine.NUDGE_SUMMARY)
            return
        self._summary_words += len(text.split())
        if self._summary_words >= self._limits.summary_words:
            self.candidate_summarised = True
            self._summary_done = True
        else:
            self._waiting = _Waiting.SUMMARY_MORE

    def on_wait_over(self) -> None:
        """The candidate said nothing in the time they had."""
        waiting, self._waiting = self._waiting, _Waiting.NOTHING
        match waiting:
            case _Waiting.INVITE if self.is_candidate_muted:
                self._pending = self._mute_line()
            case _Waiting.INVITE:
                self._pending = self._lead(GdLine.NUDGE, by=self._inviter)
            case _Waiting.NUDGE:
                self.unanswered_invites += 1
                self._notes.append(Note("candidate_unresponsive"))
            case _Waiting.UNMUTE if self._summary_asked and not self._summary_done:
                self._pending = self._mute_line()
                if self._pending is None:
                    self._give_up_summary()
            case _Waiting.UNMUTE:
                self._pending = self._mute_line()
            case _Waiting.UNMUTE_AGAIN if self._summary_asked:
                self._give_up_summary()
            case _Waiting.OPENING:
                self._leave_opening()
            case _Waiting.SUMMARY:
                self._pending = (
                    self._mute_line()
                    if self.is_candidate_muted
                    else self._lead(GdLine.NUDGE_SUMMARY)
                )
                if self._pending is None:
                    self._give_up_summary()
            case _Waiting.SUMMARY_MORE if (
                self._summary_words <= self._limits.short_reply_words
                and self.candidate_summarised is None
            ):
                # Only something like "okay, let me think"
                self._summary_words += 1
                self._pending = self._lead(GdLine.NUDGE_SUMMARY)
            case _Waiting.SUMMARY_MORE:
                self.candidate_summarised = True
                self._summary_done = True
            case _Waiting.SUMMARY_NUDGE:
                self._give_up_summary()
            case _Waiting.ASKED if self.is_candidate_muted:
                self._pending = self._mute_line()
            case _:
                pass

    def _give_up_summary(self) -> None:
        if not self._summary_done:
            self.candidate_summarised = False

    def _leave_opening(self) -> None:
        if self._openings[:1] == [CANDIDATE]:
            self._openings.pop(0)

    def on_microphone(self, is_on: bool, *, has_microphone: bool = True) -> None:
        if not is_on:
            if self._mute is None:
                self._mute = _Mute()
            self._mute.has_microphone = has_microphone
            return
        if self._mute is None:
            return
        was_told = self._mute.reminders > 0
        self._mute = None
        if self._pending is not None and self._pending.line in (
            GdLine.MUTED,
            GdLine.MUTED_AGAIN,
            GdLine.MUTED_TALKING,
            GdLine.NO_MICROPHONE,
        ):
            self._pending = None
        if was_told and self.phase is not Phase.ENDED:
            self._was_unmuted = True
            if self._waiting in (_Waiting.UNMUTE, _Waiting.UNMUTE_AGAIN):
                self._waiting = _Waiting.NOTHING

    def on_talking_while_muted(self) -> bool:
        """The page noticed it. Returns whether someone should come in at once."""
        mute = self._mute
        if (
            mute is None
            or mute.was_seen_talking
            or not mute.has_microphone
            or self.phase in (Phase.OPENING, Phase.ENDED)
            or self._pending is not None
        ):
            return False
        mute.was_seen_talking = True
        self._waiting = _Waiting.NOTHING
        self._pending = self._lead(GdLine.MUTED_TALKING)
        return True

    def on_off_topic(self) -> None:
        self._is_off_topic = True

    def on_resumed(self, line: GdLine = GdLine.WELCOME_BACK) -> None:
        """After a pause, a lost connection or a crash."""
        self._waiting = _Waiting.NOTHING
        if not self.has_ended and self._pending is None:
            self._pending = self._lead(line)

    def end(self, reason: EndReason, line: GdLine | None = None) -> None:
        self._ending = reason
        self._pending = self._lead(line) if line is not None else None

    # The order of things

    def _choose(
        self, *, ahead_s: float, after: tuple[Speak, str] | None = None
    ) -> Move:
        """The next turn. With `after`, nothing is changed: it only looks ahead."""
        now = self._clock() + ahead_s
        started_at = self._started_at or 0.0
        is_real = after is None
        left_s = self._round.duration_s - (now - started_at)
        limits = self._limits

        if self.phase in (Phase.OPENING, Phase.OPENING_STATEMENTS):
            move = self._continue_opening()
            if move is not None:
                return move
        conclude_s = min(limits.conclude_before_end, self._round.duration_s / 5)
        if self.phase is Phase.DISCUSSION and left_s <= conclude_s:
            if not is_real:
                return Listen(0)
            self._set_phase(Phase.CONCLUSION)
        if self.phase is Phase.CONCLUSION:
            return self._conclude(left_s)

        if self._was_unmuted:
            return self._lead(GdLine.HEARD_AGAIN)
        if self._open_reply is not None and is_real:
            if self._is_short(self._open_reply) and not self._has_asked_why:
                return self._fixed(self._pick(avoid=None).participant_id, GdLine.WHY)
            if not self._is_short(self._open_reply):
                self._has_asked_why = False
            return self._reply_to_candidate(self._open_reply)
        if not self._was_warned and left_s <= limits.warn_before_end:
            return self._lead(GdLine.TIME_WARNING)
        if self._is_off_topic and self._is_over(
            self._last_redirect_at, limits.redirect_every, now
        ):
            return self._lead(GdLine.BACK_TO_TOPIC)
        if self.is_candidate_muted and not self._mentioned_mute_at_start and is_real:
            self._mentioned_mute_at_start = True
            if self._mute is not None and self._mute.reminders == 0:
                line = self._mute_line()
                if line is not None:
                    return line
        self._mentioned_mute_at_start = self._mentioned_mute_at_start or is_real
        if self._needs_invite(now):
            invite = self._invite(after)
            if invite is not None:
                return invite
        if self._candidate_dominates(now):
            quiet = self._quietest(after)
            return self._fixed(
                self._leader(avoid=quiet), GdLine.HEAR_OTHERS, target_id=quiet
            )
        return self._discuss(after)

    def _continue_opening(self) -> Speak | None:
        if self.phase is Phase.OPENING:
            if self._script.lines:
                return self._script.lines[0]
            if self._round.format is DiscussionFormat.STRUCTURED:
                self._set_phase(Phase.OPENING_STATEMENTS)
            else:
                self._set_phase(Phase.DISCUSSION)
                return None
        while self._openings:
            one = self._openings[0]
            if one != CANDIDATE:
                return Speak(one, Purpose.OPENING_STATEMENT, words=OPENING_WORDS)
            if self._mute is not None:
                line = self._mute_line()
                if line is not None:
                    return line
                # They were told twice, so the round goes on without them
                self._openings.pop(0)
                continue
            return self._lead(GdLine.YOUR_OPENING)
        self._set_phase(Phase.DISCUSSION)
        return None

    def _conclude(self, left_s: float) -> Speak:
        wanted = self._round.conclusion
        is_late = left_s < -self._limits.overrun
        if wanted is Conclusion.NONE or self._summary_done or is_late:
            return self._thank()
        if (
            wanted is Conclusion.CANDIDATE_SUMMARISES
            and self.candidate_summarised is None
        ):
            if not self._summary_asked:
                return self._lead(GdLine.ASK_SUMMARY)
            if self._was_unmuted:
                return self._lead(GdLine.HEARD_AGAIN)
            if self._mute is not None and self._mute.reminders >= 2:
                self._give_up_summary()
                return self._conclude(left_s)
            # They came back from a pause or a lost connection
            return self._lead(GdLine.NUDGE_SUMMARY)
        return Speak(
            self._memory.moderator_id or self._pick(avoid=None).participant_id,
            Purpose.SUMMARISE,
            words=SUMMARY_WORDS,
        )

    def _thank(self) -> Speak:
        speaker_id = self._leader()
        then = GdLine.THEN_INTERVIEW if self._has_interview_next else GdLine.GOODBYE
        text = f"{self._line(GdLine.THANKS)} {self._line(then)}"
        return Speak(speaker_id, Purpose.FIXED, text, GdLine.THANKS)

    def _wait_s(self) -> float | None:
        limits = self._limits
        match self._waiting:
            case _Waiting.NOTHING:
                return None
            case _Waiting.SUMMARY | _Waiting.INVITE | _Waiting.ASKED if (
                self.is_candidate_muted
            ):
                return limits.muted_wait
            case _Waiting.ASKED:
                return limits.asked_wait
            case _Waiting.SUMMARY_MORE:
                return limits.summary_more
            case _Waiting.HEARD_AGAIN:
                return limits.unmuted_wait
            case _Waiting.SUMMARY:
                return limits.summary_wait
            case _Waiting.DISTRESS:
                return limits.distress_wait
            case _:
                return limits.invite_wait

    # Choosing people

    def _discuss(self, after: tuple[Speak, str] | None) -> Speak:
        last_id = after[0].speaker_id if after else self._last_ai()
        asked_id = self._find_asked(after)
        if self._next_speaker is not None and self._next_speaker != last_id:
            one = self._people[self._next_speaker]
        elif asked_id is not None and asked_id in self._people:
            one = self._people[asked_id]
        else:
            one = self._pick(avoid=last_id, after=after)
        speaker_id = one.participant_id
        target_id = last_id if last_id != speaker_id else None
        purpose = Purpose.ARGUE
        if asked_id == speaker_id:
            purpose = Purpose.ANSWER
        elif target_id in self._people and self._is_opposed(speaker_id, target_id):
            purpose = Purpose.REBUT
        return Speak(
            speaker_id, purpose, target_id=target_id, words=self._words(speaker_id)
        )

    def _find_asked(self, after: tuple[Speak, str] | None) -> str | None:
        """Who has to answer a question that was just asked."""
        if after is not None:
            move, text = after
            if "?" not in text:
                return None
            return self._memory.find_named(text, besides=move.speaker_id)
        last = self._memory.last_turn
        for thread in reversed(self._memory.threads):
            if last is not None and thread.turn == last.number:
                return thread.to_id
        return None

    def _reply_to_candidate(self, text: str) -> Speak:
        """Someone who answers what the candidate said, best of all who they asked."""
        asked_id = self._memory.find_named(text, besides=CANDIDATE)
        if asked_id is None and self._next_speaker in self._people:
            asked_id = self._next_speaker
        one = (
            self._people[asked_id]
            if asked_id in self._people
            else self._pick(avoid=self._last_ai())
        )
        return Speak(
            one.participant_id,
            Purpose.RESPOND_TO_CANDIDATE,
            target_id=CANDIDATE,
            words=self._words(one.participant_id),
        )

    def _pick(
        self, *, avoid: str | None, after: tuple[Speak, str] | None = None
    ) -> DiscussionParticipant:
        others = [one for one in self._people.values() if one.participant_id != avoid]
        return max(others, key=lambda one: self._score(one, after))

    def _score(
        self, one: DiscussionParticipant, after: tuple[Speak, str] | None
    ) -> float:
        memory, speaker_id = self._memory, one.participant_id
        score = _EAGERNESS[one.personality] + self._rng.uniform(0, 0.8)
        if any(thread.to_id == speaker_id for thread in memory.threads):
            score += 2
        if speaker_id in memory.unfinished:
            score += 0.7

        side = memory.side_of(speaker_id)
        sides = [memory.side_of(one_id) for one_id in self._recent_ais(after)]
        if sides and side != "neutral" and side == opposite(sides[-1]):
            score += 1.5
        if len(sides) > 1 and sides[-1] == sides[-2] == side:
            # One side must not talk three times in a row
            score -= 3

        stats = memory.stats[speaker_id]
        if stats.last_spoke_at is None:
            score += 2
        else:
            score += min(2.0, (self._clock() - stats.last_spoke_at) / 60)
        seconds = [memory.stats[one_id].seconds for one_id in self._people]
        average = sum(seconds) / len(seconds)
        if average:
            score += max(-1.0, min(1.0, (average - stats.seconds) / average))
        return score

    def _recent_ais(self, after: tuple[Speak, str] | None) -> list[str]:
        said = [
            turn.speaker_id
            for turn in self._memory.turns
            if turn.speaker_id in self._people and not turn.is_housekeeping
        ]
        if after is not None and after[0].speaker_id in self._people:
            said.append(after[0].speaker_id)
        return said[-2:]

    def _last_ai(self) -> str | None:
        """The participant who spoke last. The moderator does not count."""
        for turn in reversed(self._memory.turns):
            if turn.speaker_id in self._people:
                return turn.speaker_id
        return None

    def _is_opposed(self, one_id: str, other_id: str) -> bool:
        side = self._memory.side_of(one_id)
        return side != "neutral" and side == opposite(self._memory.side_of(other_id))

    def _quietest(self, after: tuple[Speak, str] | None) -> str:
        avoid = after[0].speaker_id if after else self._last_ai()
        others = [one for one in self._people if one != avoid]
        return min(others, key=lambda one: self._memory.stats[one].seconds)

    def _leader(self, avoid: str | None = None) -> str:
        """The moderator, or a participant who does the moderator's work."""
        if self._memory.moderator_id is not None:
            return self._memory.moderator_id
        last = self._last_ai()
        others = [one for one in self._people if one not in (avoid, last)]
        return self._rng.choice(others or [one for one in self._people if one != avoid])

    def _words(self, speaker_id: str) -> tuple[int, int]:
        one = self._people.get(speaker_id)
        return WORDS[one.verbosity if one else Verbosity.MEDIUM]

    # The candidate

    def _candidate_silence_s(self, now: float) -> float:
        """Since they last spoke, or since they first could."""
        spoke_at = self._memory.stats[CANDIDATE].last_spoke_at
        times = [at for at in (spoke_at, self._discussion_at) if at is not None]
        return now - max(times, default=now)

    def _asks_candidate(self, move: Speak, text: str) -> bool:
        if move.is_fixed or "?" not in text:
            return False
        return self._memory.find_named(text, besides=move.speaker_id) == CANDIDATE

    def _needs_invite(self, now: float) -> bool:
        if not self._is_over(self._last_invite_at, self._limits.invite_every, now):
            return False
        silent_s = self._candidate_silence_s(now)
        if silent_s >= self._round.invite_after_s:
            return True
        return (
            self._memory.total_seconds >= self._limits.share_counts_after
            and silent_s >= self._limits.invite_early
            and self._memory.share(CANDIDATE) < self._round.target_share_min / 2
        )

    def _invite(self, after: tuple[Speak, str] | None) -> Speak | None:
        if self.is_candidate_muted:
            if after is not None:
                # They may unmute before it is said
                return None
            return self._mute_line(is_invite=True)
        avoid = after[0].speaker_id if after else self._last_ai()
        speaker_id = self._memory.moderator_id
        if speaker_id is None or self._rng.random() < 0.6:
            speaker_id = self._pick(avoid=avoid, after=after).participant_id
        return Speak(
            speaker_id,
            Purpose.INVITE,
            text=self._line(GdLine.INVITE),
            target_id=CANDIDATE,
            words=INVITE_WORDS,
        )

    def _mute_line(self, *, is_invite: bool = False) -> Speak | None:
        """The next reminder, or None when they have heard it often enough."""
        mute = self._mute
        if mute is None or mute.reminders >= 2:
            return None
        if not mute.has_microphone:
            return self._lead(GdLine.NO_MICROPHONE)
        if mute.reminders == 1 and not is_invite:
            return self._lead(GdLine.MUTED_AGAIN)
        speaker_id = self._memory.moderator_id
        if is_invite and self._rng.random() < 0.6:
            speaker_id = self._pick(avoid=self._last_ai()).participant_id
        return self._fixed(speaker_id or self._leader(), GdLine.MUTED)

    def _candidate_dominates(self, now: float) -> bool:
        limits, memory = self._limits, self._memory
        return (
            memory.total_seconds >= limits.share_counts_after
            and memory.share(CANDIDATE)
            > self._round.target_share_max + limits.dominant_by
            and self._is_over(self._last_balance_at, limits.balance_every, now)
        )

    def _is_short(self, text: str) -> bool:
        return len(text.split()) <= self._limits.short_reply_words

    # Words

    def _line(self, line: GdLine, **names: object) -> str:
        return self._lines.pick(
            line, **{"candidate": self._memory.names[CANDIDATE], **names}
        )

    def _fixed(
        self, speaker_id: str, line: GdLine, target_id: str | None = None
    ) -> Speak:
        other = self._memory.names.get(target_id or "", "")
        text = self._line(line, other=other)
        return Speak(speaker_id, Purpose.FIXED, text, line, target_id=target_id)

    def _lead(self, line: GdLine, by: str | None = None) -> Speak:
        return self._fixed(by or self._leader(), line)

    def _write_opening(self) -> list[Speak]:
        names = self._memory.names
        order = list(self._people)
        self._rng.shuffle(order)
        leader = self._memory.moderator_id
        if leader is None:
            leader = order[0]
            # Whoever opens the talk does not also speak first
            order = [*order[1:], leader]
        first = names[order[0]]

        def say(line: GdLine, **values: object) -> Speak:
            others = [names[one] for one in self._people if one != leader]
            text = self._line(
                line,
                speaker=names[leader],
                others=join_names(others),
                first=first,
                topic=_end_sentence(self._round.topic),
                brief=self._round.brief,
                **values,
            )
            return Speak(leader, Purpose.FIXED, text, line)

        welcome = (
            GdLine.WELCOME
            if self._memory.moderator_id is not None
            else GdLine.WELCOME_BY_PARTICIPANT
        )
        lines = [
            say(welcome),
            say(GdLine.TOPIC),
            say(GdLine.RULES, minutes=round(self._round.duration_s / 60)),
        ]
        if self._round.candidate_stance is CandidateStance.ASSIGNED_FOR:
            lines.append(say(GdLine.STANCE_FOR))
        elif self._round.candidate_stance is CandidateStance.ASSIGNED_AGAINST:
            lines.append(say(GdLine.STANCE_AGAINST))
        if self._round.format is DiscussionFormat.STRUCTURED:
            # In the middle: they have heard an example, and are not the last one
            self._openings = [*order]
            self._openings.insert(max(1, len(order) // 2), CANDIDATE)
            lines.append(say(GdLine.OPENINGS))
        else:
            self._next_speaker = order[0]
            lines.append(say(GdLine.FIRST_SPEAKER))
        return lines

    def _set_phase(self, phase: Phase) -> None:
        if phase is not self.phase:
            self.phase = phase
            if phase is Phase.DISCUSSION:
                self._discussion_at = self._clock()
            self._notes.append(Note("phase_change", phase.value))

    def _is_over(
        self, since: float | None, seconds: float, now: float | None = None
    ) -> bool:
        return since is None or (self._clock() if now is None else now) - since >= (
            seconds
        )

    # Saving

    def snapshot(self) -> dict[str, Any]:
        """What another process needs. Times are saved as seconds since the start."""
        start = self._started_at or 0.0
        return {
            "phase": self.phase.value,
            "elapsed_s": self.elapsed_s,
            "script_left": len(self._script.lines),
            "openings": self._openings,
            "was_warned": self._was_warned,
            "summary_asked": self._summary_asked,
            "candidate_summarised": self.candidate_summarised,
            "summary_done": self._summary_done,
            "has_finished": self.has_finished,
            "abusive_turns": self._abusive_turns,
            "invites": self.invites,
            "unanswered_invites": self.unanswered_invites,
            "muted_reminders": self.muted_reminders,
            "next_speaker": self._next_speaker,
            "times": {
                name: None if at is None else at - start
                for name, at in (
                    ("discussion_at", self._discussion_at),
                    ("last_invite_at", self._last_invite_at),
                    ("last_cut_in_at", self._last_cut_in_at),
                    ("last_interrupt_at", self._last_interrupt_at),
                    ("last_balance_at", self._last_balance_at),
                    ("last_redirect_at", self._last_redirect_at),
                )
            },
        }

    def restore(self, state: dict[str, Any]) -> None:
        self._started_at = start = self._clock() - state["elapsed_s"]
        script = self._write_opening()
        left = state["script_left"]
        self._script = _Script(script[len(script) - left :] if left else [])
        self.phase = Phase(state["phase"])
        self._openings = list(state["openings"])
        self._was_warned = state["was_warned"]
        self._summary_asked = state["summary_asked"]
        self.candidate_summarised = state["candidate_summarised"]
        self._summary_done = state["summary_done"]
        self.has_finished = state["has_finished"]
        self._abusive_turns = state["abusive_turns"]
        self.invites = state["invites"]
        self.unanswered_invites = state["unanswered_invites"]
        self.muted_reminders = state["muted_reminders"]
        self._next_speaker = state["next_speaker"]
        for name, at in state["times"].items():
            setattr(self, f"_{name}", None if at is None else start + at)
        self.on_resumed(GdLine.RECOVERED)


def _does_the_same(prepared: Speak, move: Speak) -> bool:
    if prepared.purpose is Purpose.ANSWER or move.purpose is Purpose.ANSWER:
        # Only the person who was asked can answer
        return (prepared.purpose, prepared.speaker_id) == (
            move.purpose,
            move.speaker_id,
        )
    group = {Purpose.ARGUE, Purpose.REBUT}
    return prepared.purpose is move.purpose or {prepared.purpose, move.purpose} <= group


def _end_sentence(text: str) -> str:
    return text if text[-1] in ".!?" else f"{text}."
