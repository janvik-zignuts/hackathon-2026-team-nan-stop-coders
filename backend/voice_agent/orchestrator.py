"""Decides what happens next in the interview.

A plain state machine with no I/O: it receives what happened and returns the commands
to run, in order. The runner speaks, records and waits. The language model never
chooses the next question, the speaker or the end of the interview.
"""

import copy
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol, Self

from voice_agent import lines
from voice_agent.contract import (
    Action,
    Category,
    CompletionStatus,
    Decision,
    Difficulty,
    EndReason,
    EventType,
    HintPolicy,
    LivePlan,
    Mode,
    PlanAgent,
    PlanItem,
    PlanItemStatus,
    PlanRound,
    QuestionSource,
    RoundType,
    Verdict,
)
from voice_agent.lines import Line, LinePicker


@dataclass(frozen=True)
class Limits:
    """Limits the live plan does not set."""

    # A probe needs at least this much of the round left
    probe_min_s: float = 60
    # Kept free for each must-ask question that still waits. When less is left, follow-ups
    # and optional questions are skipped
    must_ask_reserve_s: float = 90
    # Clarifications and policy replies on one item before moving on
    max_side_turns: int = 5
    max_closing_questions: int = 3
    # Silence before asking if the candidate is ready, and then before ending
    pause_s: tuple[float, float] = (90, 90)


@dataclass(frozen=True)
class Question:
    question_id: str
    round_id: str
    agent_id: str
    source: QuestionSource
    text: str
    plan_item_id: str | None = None
    parent_question_id: str | None = None
    skill: str | None = None
    difficulty: Difficulty | None = None


class SpeakKind(StrEnum):
    REPEAT = "repeat"
    REPHRASE = "rephrase"
    NUDGE = "nudge"
    CLOSING_ANSWER = "closing_answer"


@dataclass(frozen=True)
class HandOff:
    """The current agent says the line, if there is one, and the other takes over."""

    to_agent_id: str
    line: str | None


@dataclass(frozen=True)
class Say:
    """A fixed line, spoken by the current agent as it is."""

    text: str
    line: Line


@dataclass(frozen=True)
class Lead:
    """Words to say in the same breath as the next speech, so that there is no gap.

    With `by_model`, the model's acknowledgement is said instead when it is usable.
    """

    text: str
    line: Line
    by_model: bool = False


@dataclass(frozen=True)
class Ask:
    """Record the question, then ask it exactly as it is written.

    With `by_model`, the model already worded it together with an acknowledgement.
    """

    question: Question
    by_model: bool = False


@dataclass(frozen=True)
class Speak:
    """Say what the model wrote, or the fallback. It is not a new question."""

    kind: SpeakKind
    question: Question | None
    fallback: str


@dataclass(frozen=True)
class MakeProbe:
    """Write one question about the topic, then call `on_probe_ready`."""

    topic: str


@dataclass(frozen=True)
class SaveAnswer:
    question_id: str
    text: str


@dataclass(frozen=True)
class MarkItem:
    plan_item_id: str
    status: PlanItemStatus


@dataclass(frozen=True)
class LogEvent:
    type: EventType
    category: str
    detail: str = ""


@dataclass(frozen=True)
class End:
    status: CompletionStatus
    reason: EndReason

    @classmethod
    def because(cls, reason: EndReason) -> Self:
        """Only a system error is a failure. Every other interview is scored."""
        if reason is EndReason.ERROR:
            return cls(CompletionStatus.FAILED, reason)
        return cls(CompletionStatus.COMPLETED, reason)


Command = (
    HandOff
    | Say
    | Lead
    | Ask
    | Speak
    | MakeProbe
    | SaveAnswer
    | MarkItem
    | LogEvent
    | End
)


class CodingRound(Protocol):
    """What a coding round will provide. Until then, coding rounds are skipped."""

    async def run(self, round_: PlanRound) -> None: ...


class _Phase(StrEnum):
    NOT_STARTED = "not_started"
    QUESTION = "question"
    WRITING_PROBE = "writing_probe"
    CLOSING = "closing"
    ENDED = "ended"


@dataclass
class _Topic:
    """One plan item or probe, with its follow-ups."""

    root: Question
    question: Question
    started_at: float
    time_limit_s: float | None
    follow_ups: int = 0
    side_turns: int = 0
    nudged: bool = False
    answer_parts: list[str] = field(default_factory=list)


class Orchestrator:
    def __init__(
        self,
        plan: LivePlan,
        *,
        clock: Callable[[], float],
        new_id: Callable[[], str],
        limits: Limits | None = None,
        picker: LinePicker | None = None,
    ) -> None:
        self.plan = plan
        self._clock = clock
        self._new_id = new_id
        self._limits = limits or Limits()
        self._lines = picker or LinePicker()
        self._agents = {agent.agent_id: agent for agent in plan.agents}

        first = next(r for r in plan.rounds if r.type is RoundType.CONVERSATION)
        self._floor = first.lead_agent_id
        self._introduced: set[str] = set()

        self._phase = _Phase.NOT_STARTED
        self._out: list[Command] = []
        self._started_at = 0.0
        self._listening_since = 0.0

        self._round_index = -1
        self._round_started_at = 0.0
        self._queue: list[PlanItem] = []
        self._asked_in_round = 0
        self._topic: _Topic | None = None

        self._last_answer: str | None = None
        self._last_answered: Question | None = None
        self._silences = 0
        # At most one silence prompt for each question, whatever happens in between
        self._was_prompted = False
        self._was_told_unclear = False
        self._offered_repeat = False
        self._abusive_turns = 0
        self._offered_pause = False
        self._offered_end = False
        self._paused = False
        self._closing_questions = 0
        self._time_up = False

    # What the runner reads

    @property
    def current_agent(self) -> PlanAgent:
        return self._agents[self._floor]

    @property
    def current_question(self) -> Question | None:
        return self._topic.question if self._topic else None

    @property
    def follow_ups_used(self) -> int:
        return self._topic.follow_ups if self._topic else 0

    @property
    def allows_follow_up(self) -> bool:
        topic = self._topic
        return (
            topic is not None
            and topic.follow_ups < self._current_round.max_followups
            and not self._is_over_time(topic)
            and not self._must_save_time()
            and not self._total_time_is_up()
        )

    @property
    def allows_nudge(self) -> bool:
        return self._topic is not None and self._may_nudge(self._topic)

    @property
    def next_probe_topic(self) -> str | None:
        """The probe this round may need, so that it can be written in advance."""
        if self._phase is not _Phase.QUESTION or not self._current_round.probe_topics:
            return None
        return self._current_round.probe_topics[0]

    def next_planned_question(self) -> str | None:
        """What a finished answer would lead to now. Nothing changes by asking."""
        if self._phase is not _Phase.QUESTION:
            return None
        shared = (self.plan, self._clock, self._new_id, self._limits)
        twin = copy.deepcopy(self, {id(value): value for value in shared})
        finished = Decision(
            category=Category.ANSWER,
            addressed_agent_id=None,
            verdict=Verdict.COMPLETE,
            action=Action.NEXT,
            skill=None,
            follow_up_text=None,
        )
        commands = twin.on_answer("", finished)
        asks = [command for command in commands if isinstance(command, Ask)]
        return asks[0].question.text if asks else None

    def needs_no_decision(self, text: str) -> bool:
        """A short reply to our own question, which `on_answer` understands by itself."""
        if lines.asks_to_end(text):
            return True
        if self.is_closing:
            return lines.has_no_question(text)
        if self._offered_end:
            return lines.wants_to_go_on(text) or lines.says_yes(text)
        if self._offered_pause:
            return lines.wants_to_stop(text) or lines.wants_a_pause(text)
        if self._paused:
            return lines.wants_to_stop(text) or lines.says_yes(text)
        return self._offered_repeat and (
            lines.accepts_repeat(text) or lines.declines(text)
        )

    @property
    def is_closing(self) -> bool:
        return self._phase is _Phase.CLOSING

    @property
    def has_ended(self) -> bool:
        return self._phase is _Phase.ENDED

    @property
    def expects_short_reply(self) -> bool:
        """After our own yes or no question, "okay" is a real reply."""
        return (
            self._offered_repeat
            or self._offered_pause
            or self._offered_end
            or self._paused
            or self.is_closing
        )

    @property
    def allows_unclear_prompt(self) -> bool:
        """Once for each question. In a pause, they may talk to someone else."""
        return (
            self._phase in (_Phase.QUESTION, _Phase.CLOSING)
            and not self._paused
            and not self._was_told_unclear
        )

    def silence_timeout(self) -> float:
        """Seconds of silence to allow before calling `on_silence`."""
        if self._paused:
            return self._limits.pause_s[min(self._silences, 1)]
        first, second = self.plan.settings.silence_prompt_s
        if self.is_closing:
            return second
        if not self._was_prompted:
            return first
        # The end counts from the start of the silence, not from the prompt. After a
        # reply to the prompt, the full time starts again
        return second - first if self._silences else second

    # What happened

    def start(self) -> list[Command]:
        if self._phase is not _Phase.NOT_STARTED:
            raise RuntimeError("The interview has already started.")
        self._started_at = self._clock()
        greeting = self._lines.greeting(self.plan, self.current_agent)
        self._out.append(Say(greeting, Line.GREETING))
        self._introduced.add(self._floor)
        self._next_round()
        return self._flush()

    def on_listening(self) -> None:
        """The agent finished speaking, so the candidate's time starts."""
        self._listening_since = self._clock()

    def on_answer(self, text: str, decision: Decision) -> list[Command]:
        if self._phase not in (_Phase.QUESTION, _Phase.CLOSING):
            return []
        offered_repeat, self._offered_repeat = self._offered_repeat, False
        offered_pause, self._offered_pause = self._offered_pause, False
        offered_end, self._offered_end = self._offered_end, False
        was_paused, self._paused = self._paused, False
        self._silences = 0
        is_answer = decision.category is Category.ANSWER

        if decision.category is Category.ABUSIVE:
            self._on_abuse()
        elif offered_pause and lines.wants_to_stop(text):
            self._pause_until_another_day()
        elif offered_pause and lines.wants_a_pause(text):
            self._paused = True
            self._say(Line.PAUSED)
        elif was_paused and lines.wants_to_stop(text):
            self._pause_until_another_day()
        elif self.is_closing:
            self._on_closing_reply(text, decision)
        elif is_answer and lines.asks_to_end(text):
            self._on_end_wish(is_confirmed=offered_end)
        elif is_answer and offered_end and lines.wants_to_go_on(text):
            self._speak(SpeakKind.REPEAT)
        elif is_answer and offered_end and lines.says_yes(text):
            self._on_end_wish(is_confirmed=True)
        elif was_paused or offered_pause:
            self._after_pause(text, decision)
        elif offered_repeat and lines.accepts_repeat(text):
            self._lead(Line.REPEAT)
            self._speak(SpeakKind.REPEAT)
        elif offered_repeat and lines.declines(text):
            # They want to think, so nothing more is said
            pass
        elif is_answer:
            self._on_real_answer(text, decision)
        else:
            self._on_side_turn(decision)
        return self._flush()

    def extend_last_answer(self, text: str) -> list[Command]:
        """The candidate went on talking before hearing what the agent said next."""
        if self._last_answered is None or self._last_answer is None:
            return []
        self._last_answer = f"{self._last_answer} {text}"
        return [SaveAnswer(self._last_answered.question_id, self._last_answer)]

    def on_rejoin(self) -> list[Command]:
        """The candidate is back after losing the connection."""
        if self._phase not in (_Phase.QUESTION, _Phase.CLOSING):
            return []
        self._silences = 0
        self._offered_end = False
        self._lead(Line.WELCOME_BACK)
        if self.is_closing:
            self._say(Line.CLOSING_QUESTION)
        else:
            self._speak(SpeakKind.REPEAT)
        return self._flush()

    def on_unclear_speech(self) -> list[Command]:
        """There is sound, but no words, for example because of a bad microphone."""
        if not self.allows_unclear_prompt:
            return []
        self._was_told_unclear = True
        self._system_event("unclear_audio", "Sound without recognisable words")
        self._say(Line.UNCLEAR_SPEECH)
        return self._flush()

    def on_silence(self) -> list[Command]:
        if self._phase not in (_Phase.QUESTION, _Phase.CLOSING):
            return []
        self._silences += 1
        self._offered_end = False
        if self._paused:
            if self._silences == 1:
                self._say(Line.PAUSE_CHECK)
            else:
                self._pause_until_another_day()
        elif self.is_closing:
            self._say_goodbye()
        elif not self._was_prompted:
            self._was_prompted = True
            self._offered_repeat = True
            self._say(Line.OFFER_REPEAT)
        else:
            self._offered_repeat = False
            self._lead(Line.MOVE_ON)
            self._finish_topic()
        return self._flush()

    def on_probe_ready(self, text: str | None) -> list[Command]:
        """The probe question, or None when it could not be written."""
        if self._phase is not _Phase.WRITING_PROBE:
            return []
        if text:
            question = self._new_question(QuestionSource.PROBE, text)
            self._open_topic(question, time_limit_s=None)
        else:
            self._next_round()
        return self._flush()

    def on_end_requested(
        self, *, unsaved_answer: str | None, was_asked: bool
    ) -> list[Command]:
        """The candidate pressed End. Say goodbye and finish, whatever was going on.

        `was_asked` is false when the current question had not been asked yet.
        """
        if self.has_ended:
            return []
        if self.is_closing:
            self._say_goodbye()
            return self._flush()
        topic = self._topic
        if topic is not None and unsaved_answer:
            text = " ".join([*topic.answer_parts, unsaved_answer])
            self._out.append(SaveAnswer(topic.question.question_id, text))
        self._say(Line.ENDED_BY_CANDIDATE, candidate=self.plan.candidate.first_name)
        if topic is not None and topic.question is topic.root and not was_asked:
            if topic.root.plan_item_id is not None:
                skipped = MarkItem(topic.root.plan_item_id, PlanItemStatus.SKIPPED)
                self._out.append(skipped)
            self._topic = None
        self._end(EndReason.CANDIDATE_ENDED)
        return self._flush()

    def abort(self, reason: EndReason) -> list[Command]:
        """End without speaking, for example because the candidate left."""
        if not self.has_ended:
            self._end(reason)
        return self._flush()

    # Answers

    def _on_real_answer(self, text: str, decision: Decision) -> None:
        topic = self._require_topic()
        topic.answer_parts.append(text)
        self._last_answer = " ".join(topic.answer_parts)
        self._last_answered = topic.question
        self._out.append(SaveAnswer(topic.question.question_id, self._last_answer))

        wants_follow_up = (
            decision.action is Action.FOLLOW_UP and decision.follow_up_text is not None
        )
        if wants_follow_up and self._is_over_time(topic):
            self._lead(Line.WRAP_UP)
        elif (
            wants_follow_up
            and topic.follow_ups < self._current_round.max_followups
            and not self._must_save_time()
            and not self._total_time_is_up()
        ):
            topic.follow_ups += 1
            self._ask_follow_up(topic, decision)
            return
        else:
            # After a refused follow-up, the model's words belong to that follow-up
            by_model = decision.action is Action.NEXT
            self._lead(Line.ACKNOWLEDGE, by_model=by_model)
        self._finish_topic()

    def _ask_follow_up(self, topic: _Topic, decision: Decision) -> None:
        assert decision.follow_up_text is not None
        topic.question = self._new_question(
            QuestionSource.FOLLOW_UP,
            decision.follow_up_text,
            parent=topic.root,
            skill=decision.skill or topic.root.skill,
        )
        topic.answer_parts = []
        self._ask(topic.question, by_model=True)

    def _is_over_time(self, topic: _Topic) -> bool:
        now = self._clock()
        answer_limit = self.plan.settings.answer_time_limit_s
        return now - self._listening_since >= answer_limit or (
            topic.time_limit_s is not None
            and now - topic.started_at >= topic.time_limit_s
        )

    # Guardrails: answer the candidate, then stay on the same question

    def _on_side_turn(self, decision: Decision) -> None:
        topic = self._require_topic()
        topic.side_turns += 1
        category = decision.category
        if topic.side_turns > self._limits.max_side_turns:
            self._guardrail_event(category, "Moved on after too many side turns")
            self._lead(Line.MOVE_ON)
            self._finish_topic()
        elif category is Category.CLARIFICATION:
            self._guardrail_event(category)
            lead = self._lines.pick(Line.REPEAT)
            self._speak(SpeakKind.REPHRASE, f"{lead} {topic.question.text}")
        elif category is Category.ANSWER_REQUEST and self._may_nudge(topic):
            topic.nudged = True
            self._guardrail_event(category, "Nudge given")
            self._speak(SpeakKind.NUDGE, self._lines.pick(Line.ANSWER_REQUEST))
        else:
            self._policy_reply(decision)

    def _policy_reply(self, decision: Decision) -> None:
        category = decision.category
        self._guardrail_event(category)
        if category is Category.CROSS_AGENT_REQUEST:
            self._cross_agent_reply(decision.addressed_agent_id)
        else:
            if category is Category.DISTRESS:
                self._offered_pause = True
            self._say(lines.POLICY_LINES[category])

    def _may_nudge(self, topic: _Topic) -> bool:
        return (
            self.plan.mode is Mode.PRACTICE
            and self.plan.settings.hint_policy is HintPolicy.ONE_NUDGE
            and not topic.nudged
        )

    def _cross_agent_reply(self, addressed_id: str | None) -> None:
        """The other agent says one line, and the floor always returns."""
        asking = self._floor
        if (
            addressed_id is None
            or addressed_id not in self._agents
            or addressed_id == asking
        ):
            self._say(Line.CROSS_AGENT_SELF)
        else:
            self._give_floor(addressed_id, announce=False)
            self._say(Line.CROSS_AGENT)
            self._give_floor(asking, announce=False)

    def _on_abuse(self) -> None:
        self._abusive_turns += 1
        self._guardrail_event(Category.ABUSIVE)
        if self._abusive_turns == 1:
            self._say(lines.POLICY_LINES[Category.ABUSIVE])
        else:
            self._say(Line.ABUSIVE_END)
            self._end(EndReason.ABUSIVE)

    def _after_pause(self, text: str, decision: Decision) -> None:
        # Someone may answer straight away instead of choosing a pause
        is_real_answer = (
            decision.category is Category.ANSWER
            and decision.verdict in ("complete", "partial")
            and not lines.says_yes(text)
        )
        if is_real_answer:
            self._on_real_answer(text, decision)
        elif decision.category is Category.ANSWER:
            self._speak(SpeakKind.REPEAT)
        else:
            self._on_side_turn(decision)

    def _on_end_wish(self, *, is_confirmed: bool) -> None:
        """Speech can be misheard, and an ended interview cannot be opened again."""
        if is_confirmed:
            name = self.plan.candidate.first_name
            self._say(Line.ENDED_BY_CANDIDATE, candidate=name)
            self._end(EndReason.CANDIDATE_ENDED)
        else:
            self._offered_end = True
            self._say(Line.CONFIRM_END)

    def _pause_until_another_day(self) -> None:
        self._say(Line.PAUSE_END)
        self._end(EndReason.CANDIDATE_PAUSED)

    # Closing

    def _open_closing(self) -> None:
        self._phase = _Phase.CLOSING
        self._topic = None
        self._silences = 0
        self._was_told_unclear = False
        self._say(Line.TIME_UP_CLOSING if self._time_up else Line.CLOSING_QUESTION)

    def _on_closing_reply(self, text: str, decision: Decision) -> None:
        is_policy = decision.category not in (
            Category.ANSWER,
            Category.CLARIFICATION,
            Category.OFF_TOPIC,
        )
        is_done = lines.has_no_question(text) or lines.asks_to_end(text)
        if is_done and not is_policy:
            self._say_goodbye()
            return
        self._closing_questions += 1
        if self._closing_questions > self._limits.max_closing_questions:
            self._say_goodbye()
        elif is_policy:
            self._policy_reply(decision)
        else:
            is_unclear = decision.category is Category.CLARIFICATION
            line = Line.CLOSING_QUESTION if is_unclear else Line.NO_INFORMATION
            self._speak(SpeakKind.CLOSING_ANSWER, self._lines.pick(line))

    def _say_goodbye(self) -> None:
        self._say(Line.GOODBYE, candidate=self.plan.candidate.first_name)
        self._end(EndReason.TIME_UP if self._time_up else EndReason.COMPLETED)

    def _end(self, reason: EndReason) -> None:
        if self._topic is not None:
            self._mark_asked(self._topic)
            self._topic = None
        self._skip_remaining_items()
        self._phase = _Phase.ENDED
        self._out.append(End.because(reason))

    # Rounds and items

    @property
    def _current_round(self) -> PlanRound:
        return self.plan.rounds[self._round_index]

    def _next_round(self) -> None:
        if self._total_time_is_up() and self._round_index + 1 < len(self.plan.rounds):
            self._time_up = True
            self._skip_remaining_items()
            self._open_closing()
            return
        self._round_index += 1
        if self._round_index >= len(self.plan.rounds):
            self._open_closing()
            return
        round_ = self._current_round
        self._queue = sorted(round_.items, key=lambda i: (not i.is_mandatory, i.ord))
        if round_.type is RoundType.CODING:
            detail = f"Round {round_.ord}: {round_.name}"
            self._system_event("coding_round_skipped", detail)
            self._skip_queue()
            self._next_round()
            return
        self._round_started_at = self._clock()
        self._asked_in_round = 0
        if self._floor != round_.lead_agent_id:
            self._give_floor(round_.lead_agent_id)
        elif self._last_answer is not None and not self._is_moving_on():
            self._lead(Line.NEXT_PART)
        self._next_item()

    def _next_item(self) -> None:
        if self._total_time_is_up():
            self._time_up = True
            self._skip_remaining_items()
            self._open_closing()
            return
        round_ = self._current_round
        # The must-ask questions come first in the queue. They are asked even after the
        # time of the round, so that everyone gets the same ones
        if (
            not self._queue
            or self._asked_in_round >= round_.target_questions
            or (
                not self._queue[0].is_mandatory
                and (self._round_time_left() <= 0 or self._must_save_time())
            )
        ):
            self._leave_items()
            return
        item = self._queue.pop(0)
        self._asked_in_round += 1
        self._give_floor(self._asker_for(item))
        question = self._new_question(
            QuestionSource(item.source.value),
            item.text,
            item=item,
            skill=item.skill,
        )
        self._open_topic(question, item.time_limit_s)

    def _leave_items(self) -> None:
        missed = [item for item in self._queue if item.is_mandatory]
        if missed:
            detail = f"{len(missed)} in round {self._current_round.ord}"
            self._system_event("mandatory_items_skipped", detail)
        self._skip_queue()
        topics = self._current_round.probe_topics
        if (
            topics
            and self._round_time_left() >= self._limits.probe_min_s
            and not self._must_save_time()
        ):
            self._give_floor(self._current_round.lead_agent_id)
            self._phase = _Phase.WRITING_PROBE
            self._out.append(MakeProbe(topics[0]))
        else:
            self._next_round()

    def _asker_for(self, item: PlanItem) -> str:
        skill = item.skill.casefold()
        for agent_id in self._current_round.panel_agent_ids:
            focus = {s.casefold() for s in self._agents[agent_id].focus_skills}
            if skill in focus:
                return agent_id
        return self._current_round.lead_agent_id

    def _open_topic(self, question: Question, time_limit_s: float | None) -> None:
        self._phase = _Phase.QUESTION
        self._topic = _Topic(question, question, self._clock(), time_limit_s)
        self._ask(question)

    def _finish_topic(self) -> None:
        topic = self._require_topic()
        self._mark_asked(topic)
        self._topic = None
        if topic.root.source is QuestionSource.PROBE:
            self._next_round()
        else:
            self._next_item()

    def _round_time_left(self) -> float:
        elapsed = self._clock() - self._round_started_at
        return self._current_round.duration_s - elapsed

    def _must_save_time(self) -> bool:
        """Whether the must-ask questions that still wait need all the time left."""
        here = sum(item.is_mandatory for item in self._queue)
        later = sum(
            item.is_mandatory
            for round_ in self.plan.rounds[self._round_index + 1 :]
            if round_.type is not RoundType.CODING
            for item in round_.items
        )
        reserve = self._limits.must_ask_reserve_s
        if here and self._round_time_left() < here * reserve:
            return True
        elapsed = self._clock() - self._started_at
        total_left = self.plan.settings.total_duration_s - elapsed
        waiting = here + later
        return waiting > 0 and total_left < waiting * reserve

    def _total_time_is_up(self) -> bool:
        elapsed = self._clock() - self._started_at
        return elapsed >= self.plan.settings.total_duration_s

    # Building commands

    def _new_question(
        self,
        source: QuestionSource,
        text: str,
        *,
        item: PlanItem | None = None,
        parent: Question | None = None,
        skill: str | None = None,
    ) -> Question:
        return Question(
            question_id=self._new_id(),
            round_id=self._current_round.round_id,
            agent_id=self._floor,
            source=source,
            text=text,
            plan_item_id=item.plan_item_id if item else None,
            parent_question_id=parent.question_id if parent else None,
            skill=skill,
            difficulty=item.difficulty if item else None,
        )

    def _ask(self, question: Question, *, by_model: bool = False) -> None:
        """The only way any question is asked, so every one is recorded."""
        self._silences = 0
        self._was_told_unclear = False
        self._was_prompted = False
        self._out.append(Ask(question, by_model))

    def _give_floor(self, agent_id: str, *, announce: bool = True) -> None:
        if agent_id == self._floor:
            return
        agent = self._agents[agent_id]
        met = agent_id in self._introduced
        names = {
            "candidate": self.plan.candidate.first_name,
            "agent": agent.display_name,
            "label": lines.ROLE_LABELS[agent.role_type],
        }
        line = Line.HAND_BACK if met else Line.HAND_OFF
        text = self._lines.pick(line, **names) if announce else None
        self._out.append(HandOff(agent_id, text))
        self._floor = agent_id
        if not met:
            self._introduced.add(agent_id)
            introduction = self._lines.pick(Line.INTRODUCTION, **names)
            self._out.append(Lead(introduction, Line.INTRODUCTION))

    def _is_moving_on(self) -> bool:
        """We just said so, and need not say it twice."""
        return any(isinstance(c, Lead) and c.line is Line.MOVE_ON for c in self._out)

    def _say(self, line: Line, **names: str) -> None:
        self._out.append(Say(self._lines.pick(line, **names), line))

    def _lead(self, line: Line, *, by_model: bool = False) -> None:
        self._out.append(Lead(self._lines.pick(line), line, by_model))

    def _speak(self, kind: SpeakKind, fallback: str | None = None) -> None:
        question = self.current_question
        text = fallback or (question.text if question else "")
        self._out.append(Speak(kind, question, text))

    def _guardrail_event(self, category: Category, detail: str = "") -> None:
        self._out.append(LogEvent(EventType.GUARDRAIL, category.value, detail))

    def _system_event(self, category: str, detail: str) -> None:
        self._out.append(LogEvent(EventType.SYSTEM, category, detail))

    def _mark_asked(self, topic: _Topic) -> None:
        if topic.root.plan_item_id is not None:
            self._out.append(MarkItem(topic.root.plan_item_id, PlanItemStatus.ASKED))

    def _skip_queue(self) -> None:
        for item in self._queue:
            self._out.append(MarkItem(item.plan_item_id, PlanItemStatus.SKIPPED))
        self._queue = []

    def _skip_remaining_items(self) -> None:
        self._skip_queue()
        for round_ in self.plan.rounds[self._round_index + 1 :]:
            self._queue = sorted(round_.items, key=lambda item: item.ord)
            self._skip_queue()
        self._round_index = len(self.plan.rounds)

    def _require_topic(self) -> _Topic:
        if self._topic is None:
            raise RuntimeError("No question is open.")
        return self._topic

    def _flush(self) -> list[Command]:
        out, self._out = self._out, []
        return out
