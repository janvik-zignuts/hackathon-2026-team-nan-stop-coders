"""Decides what happens next in the interview.

A plain state machine with no I/O: it receives what happened and returns the commands
to run, in order. The runner speaks, records and waits. The language model can propose
a follow-up and who asks it, and this file accepts or refuses that. The model never
chooses the next planned question or the end of the interview.

`snapshot` and `restore` carry the state to another process after a crash.
"""

import copy
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any, Protocol, Self

from voice_agent import lines, relevance
from voice_agent.contract import (
    Action,
    AnswerStatus,
    Category,
    CompletionStatus,
    Decision,
    EndReason,
    EventType,
    ItemKind,
    LivePlan,
    PlanAgent,
    PlanItem,
    PlanRound,
    PlanSourceType,
    QuestionOrigin,
    RoleType,
    RoundType,
    Verdict,
)
from voice_agent.lines import Line, LinePicker

SNAPSHOT_VERSION = 1
# They ask about the work itself. The others ask from the side of their role
_EXPERTS = (RoleType.TECHNICAL, RoleType.DOMAIN_EXPERT)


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
    origin: QuestionOrigin
    text: str
    position: int
    plan_item_id: str | None = None
    parent_question_id: str | None = None
    skill: str | None = None
    context_ref: str = ""
    # Also posted in the chat, where the candidate can answer it
    is_practical: bool = False


class SpeakKind(StrEnum):
    REPEAT = "repeat"
    REPHRASE = "rephrase"
    HINT = "hint"
    CANDIDATE_ANSWER = "candidate_answer"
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
class WriteQuestion:
    """Write the next main question, then call `on_question_written`."""

    brief: str


@dataclass(frozen=True)
class SaveAnswer:
    question_id: str
    text: str
    status: AnswerStatus = AnswerStatus.ANSWERED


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
    | WriteQuestion
    | SaveAnswer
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
    WRITING_QUESTION = "writing_question"
    CLOSING = "closing"
    ENDED = "ended"


class _Offer(StrEnum):
    """What we offered last. A short "yes" or "no" belongs to it."""

    REPEAT = "repeat"
    TIME = "time"
    HINT = "hint"
    SKIP = "skip"
    PAUSE = "pause"
    END = "end"


@dataclass
class _Topic:
    """One plan item or probe, with its follow-ups."""

    root: Question
    question: Question
    started_at: float
    time_limit_s: float | None
    follow_ups: int = 0
    side_turns: int = 0
    hints: int = 0
    language_tries: int = 0
    # Approved by a person, for when the model has no usable one
    approved_follow_up: str = ""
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

        first = next(
            r for r in plan.interview_rounds if r.type is RoundType.CONVERSATION
        )
        self._floor = first.lead_agent_id
        self._introduced: set[str] = set()

        self._phase = _Phase.NOT_STARTED
        self._out: list[Command] = []
        self._started_at = 0.0
        self._listening_since = 0.0

        self._round_index = -1
        self._round_started_at = 0.0
        self._queue: list[PlanItem] = []
        # AI-led: the place that the question being written belongs to
        self._open_item: PlanItem | None = None
        self._asked_in_round = 0
        self._topic: _Topic | None = None

        self._last_answer: str | None = None
        self._last_answered: Question | None = None
        # Prompts since the last words. The next one counts from the prompt before it
        self._silences = 0
        # How far the silence steps went for this question. None is ever said twice
        self._silence_step = 0
        self._was_told_unclear = False
        self._was_told_muted = False
        self._offer: _Offer | None = None
        self._abusive_turns = 0
        self._paused = False
        self._closing_questions = 0
        self._closing_since = 0.0
        self._time_up = False

        self._position = 0
        self._hints_used = 0
        self._dynamic_used = 0
        self._asked_texts: list[str] = []
        self._used_skills: set[str] = set()
        # Main questions for each interviewer, and how many the current one asked in a row
        self._asked_by: dict[str, int] = {}
        self._in_a_row = 0
        self._probed: set[str] = set()
        self._probe_skill: str | None = None

    # What the runner reads

    @property
    def current_agent(self) -> PlanAgent:
        return self._agents[self._floor]

    @property
    def current_round_id(self) -> str:
        # While closing and after the end, no round is open. Then it is the last one
        rounds = self.plan.interview_rounds
        return rounds[min(self._round_index, len(rounds) - 1)].round_id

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
    def follow_up_agent_ids(self) -> list[str]:
        """Who may ask a follow-up now: only the interviewers of this round."""
        if self._topic is None:
            return []
        round_ = self._current_round
        return list(
            dict.fromkeys([self._floor, round_.lead_agent_id, *round_.panel_agent_ids])
        )

    @property
    def allows_hint(self) -> bool:
        return self._topic is not None and self._may_hint(self._topic)

    @property
    def was_offered_hint(self) -> bool:
        return self._offer is _Offer.HINT

    @property
    def asked_texts(self) -> list[str]:
        return self._asked_texts

    @property
    def question_count(self) -> int:
        return self._position

    @property
    def time_left_s(self) -> float:
        if self._phase is _Phase.NOT_STARTED:
            return self.plan.settings.total_duration_s
        elapsed = self._clock() - self._started_at
        return max(0.0, self.plan.settings.total_duration_s - elapsed)

    @property
    def is_out_of_time(self) -> bool:
        """Nobody can stretch the interview by staying silent, muted or busy."""
        if self.is_closing:
            closing_s = self.plan.settings.closing_s
            return self._clock() - self._closing_since >= closing_s
        return self._phase is _Phase.QUESTION and self._total_time_is_up()

    @property
    def next_probe_topic(self) -> str | None:
        """The topic of the next new question, so that it can be written in advance."""
        if self._phase is not _Phase.QUESTION or len(self._queue) > 1:
            return None
        if self._queue and self._is_ai_led:
            return None
        skill = self._next_probe_skill()
        return self._describe_probe(skill) if skill else None

    @property
    def next_brief(self) -> str | None:
        """AI-led: the brief of the next question, so that it is written in advance.

        It has every question so far, so a follow-up leads to a new brief.
        """
        is_waiting = self._phase is _Phase.QUESTION and self._is_ai_led
        if not is_waiting or not self._queue:
            return None
        return self._describe_question(self._choose_item())

    def next_planned_question(self, text: str = "") -> str | None:
        """What a finished answer would lead to now. Nothing changes by asking."""
        if self._phase is not _Phase.QUESTION:
            return None
        shared = (self.plan, self._clock, self._new_id, self._limits)
        twin = copy.deepcopy(self, {id(value): value for value in shared})
        twin._offer = None
        finished = Decision(
            category=Category.ANSWER,
            addressed_agent_id=None,
            verdict=Verdict.COMPLETE,
            action=Action.NEXT,
            skill=None,
            speaker_agent_id=None,
            follow_up_kind="follow_up",
            follow_up_text=None,
        )
        commands = twin.on_answer(text, finished)
        asks = [command for command in commands if isinstance(command, Ask)]
        return asks[0].question.text if asks else None

    def needs_no_decision(self, text: str) -> bool:
        """A short reply to our own question, which `on_answer` understands by itself."""
        if lines.asks_to_end(text):
            return True
        if self.is_closing:
            return lines.has_no_question(text)
        if self._paused:
            return lines.wants_to_stop(text) or lines.says_yes(text)
        match self._offer:
            case _Offer.END:
                return lines.wants_to_go_on(text) or lines.says_yes(text)
            case _Offer.PAUSE:
                return lines.wants_to_stop(text) or lines.wants_a_pause(text)
            case _Offer.REPEAT:
                return lines.accepts_repeat(text) or lines.declines(text)
            case _Offer.TIME:
                return lines.says_yes(text) or lines.declines(text)
            case _Offer.HINT:
                # Only the model can write the hint
                return lines.wants_to_skip(text) or lines.declines(text)
            case _Offer.SKIP:
                return (
                    lines.wants_to_skip(text)
                    or lines.says_yes(text)
                    or lines.says_no(text)
                )
        return False

    @property
    def is_closing(self) -> bool:
        return self._phase is _Phase.CLOSING

    @property
    def has_ended(self) -> bool:
        return self._phase is _Phase.ENDED

    @property
    def expects_short_reply(self) -> bool:
        """After our own yes or no question, "okay" is a real reply."""
        return self._offer is not None or self._paused or self.is_closing

    @property
    def allows_unclear_prompt(self) -> bool:
        """Once for each question. In a pause, they may talk to someone else."""
        return (
            self._phase in (_Phase.QUESTION, _Phase.CLOSING)
            and not self._paused
            and not self._was_told_unclear
        )

    @property
    def allows_muted_prompt(self) -> bool:
        return (
            self._phase in (_Phase.QUESTION, _Phase.CLOSING)
            and not self._was_told_muted
        )

    def silence_timeout(self) -> float:
        """Seconds of silence to allow before calling `on_silence`."""
        if self._paused:
            return self._limits.pause_s[min(self._silences, 1)]
        steps = self.plan.settings.silence.as_tuple()
        if self.is_closing:
            return self.plan.settings.silence.offer_repeat_s
        step = min(self._silence_step, len(steps) - 1)
        # Every step counts from the start of the silence. After a reply, the full time
        # starts again
        return steps[step] - (steps[step - 1] if step and self._silences else 0)

    # Saving and restoring

    def snapshot(self) -> dict[str, Any]:
        """Everything another process needs to go on. Plain JSON values only."""
        now = self._clock()
        topic = None
        if self._topic is not None:
            topic = asdict(self._topic)
            topic["elapsed_s"] = now - topic.pop("started_at")
            topic["is_root"] = self._topic.question is self._topic.root
        return {
            "v": SNAPSHOT_VERSION,
            "phase": self._phase.value,
            "floor": self._floor,
            "introduced": sorted(self._introduced),
            "elapsed_s": now - self._started_at,
            "round_index": self._round_index,
            "round_elapsed_s": now - self._round_started_at,
            "closing_elapsed_s": now - self._closing_since,
            # Planned questions that are still to come
            "pending_items": [item.plan_item_id for item in self._queue],
            "open_item": self._open_item.plan_item_id if self._open_item else None,
            "asked_in_round": self._asked_in_round,
            "topic": topic,
            "silence_step": self._silence_step,
            "abusive_turns": self._abusive_turns,
            "closing_questions": self._closing_questions,
            "time_up": self._time_up,
            "position": self._position,
            "hints_used": self._hints_used,
            "dynamic_used": self._dynamic_used,
            "asked_texts": self._asked_texts,
            "used_skills": sorted(self._used_skills),
            "asked_by": self._asked_by,
            "in_a_row": self._in_a_row,
            "probed": sorted(self._probed),
        }

    def restore(self, state: dict[str, Any]) -> None:
        """Continue from a snapshot. Raises when it does not fit this plan."""
        if state["v"] != SNAPSHOT_VERSION:
            raise ValueError("The saved state has another version.")
        now = self._clock()
        items = {i.plan_item_id: i for r in self.plan.interview_rounds for i in r.items}
        floor = state["floor"]
        if floor not in self._agents:
            raise ValueError("The saved state has an unknown interviewer.")
        queue = [items[item_id] for item_id in state["pending_items"]]
        # A state that was saved by an older agent has no such field
        open_item = state.get("open_item")
        topic = None
        if state["topic"] is not None:
            saved = dict(state["topic"])
            root = _load_question(saved.pop("root"))
            question = _load_question(saved.pop("question"))
            topic = _Topic(
                root=root,
                question=root if saved.pop("is_root") else question,
                started_at=now - saved.pop("elapsed_s"),
                **saved,
            )
        self._phase = _Phase(state["phase"])
        self._floor = floor
        self._introduced = set(state["introduced"])
        self._started_at = now - state["elapsed_s"]
        self._round_index = state["round_index"]
        self._round_started_at = now - state["round_elapsed_s"]
        self._closing_since = now - state["closing_elapsed_s"]
        self._listening_since = now
        self._queue = queue
        self._open_item = items[open_item] if open_item else None
        self._asked_in_round = state["asked_in_round"]
        self._topic = topic
        self._silence_step = state["silence_step"]
        self._abusive_turns = state["abusive_turns"]
        self._closing_questions = state["closing_questions"]
        self._time_up = state["time_up"]
        self._position = state["position"]
        self._hints_used = state["hints_used"]
        self._dynamic_used = state["dynamic_used"]
        self._asked_texts = list(state["asked_texts"])
        self._used_skills = set(state["used_skills"])
        self._asked_by = dict(state["asked_by"])
        self._in_a_row = state["in_a_row"]
        self._probed = set(state["probed"])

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

    def on_recovered(self) -> list[Command]:
        """Go on after a crash, from the question that was open."""
        if self._phase is _Phase.NOT_STARTED:
            return self.start()
        if self.has_ended:
            return []
        self._out = []
        self._silences = 0
        self._offer = None
        self._paused = False
        if self.is_closing:
            self._lead(Line.RECOVERED)
            self._say(Line.CLOSING_QUESTION)
        elif self._phase is _Phase.WRITING_PROBE:
            self._lead(Line.RECOVERED)
            self._leave_items()
        elif self._phase is _Phase.WRITING_QUESTION and self._open_item is not None:
            self._lead(Line.RECOVERED)
            brief = self._describe_question(self._open_item)
            self._out.append(WriteQuestion(brief))
        else:
            self._lead(Line.RECOVERED)
            # The same ID again, so a question that was already saved stays one question
            self._out.append(Ask(self._require_topic().question))
        return self._flush()

    def on_resumed(self) -> list[Command]:
        """The candidate ended a pause they asked for on the page."""
        return self._come_back(Line.RESUMED)

    def on_muted(self) -> list[Command]:
        """It is their turn, but the microphone is off. Said once for each question."""
        if self._phase not in (_Phase.QUESTION, _Phase.CLOSING) or self._was_told_muted:
            return []
        self._was_told_muted = True
        self._say(Line.MUTED)
        return self._flush()

    def on_answer(self, text: str, decision: Decision) -> list[Command]:
        if self._phase not in (_Phase.QUESTION, _Phase.CLOSING):
            return []
        offer, self._offer = self._offer, None
        was_paused, self._paused = self._paused, False
        self._silences = 0
        is_answer = decision.category is Category.ANSWER

        if decision.category is Category.ABUSIVE:
            self._on_abuse()
        elif offer is _Offer.PAUSE and lines.wants_to_stop(text):
            self._pause_until_another_day()
        elif offer is _Offer.PAUSE and lines.wants_a_pause(text):
            self._paused = True
            self._say(Line.PAUSED)
        elif was_paused and lines.wants_to_stop(text):
            self._pause_until_another_day()
        elif self.is_closing:
            self._on_closing_reply(text, decision)
        elif is_answer and lines.asks_to_end(text):
            self._on_end_wish(is_confirmed=offer is _Offer.END)
        elif decision.category is Category.END_REQUEST:
            # After "no" the model may have misunderstood, so we ask again
            is_confirmed = offer is _Offer.END and not lines.begins_with_no(text)
            self._on_end_wish(is_confirmed=is_confirmed)
        elif is_answer and offer is _Offer.END and lines.wants_to_go_on(text):
            self._speak(SpeakKind.REPEAT)
        elif is_answer and offer is _Offer.END and lines.says_yes(text):
            self._on_end_wish(is_confirmed=True)
        elif was_paused or offer is _Offer.PAUSE:
            self._after_pause(text, decision)
        elif is_answer and offer is not None and self._on_offer_reply(offer, text):
            pass
        elif is_answer:
            self._on_real_answer(text, decision)
        else:
            self._on_side_turn(text, decision)
        return self._flush()

    def _on_offer_reply(self, offer: _Offer, text: str) -> bool:
        """Whether this was only a short reply to what we offered."""
        if offer is _Offer.REPEAT and lines.accepts_repeat(text):
            self._lead(Line.REPEAT)
            self._speak(SpeakKind.REPEAT)
        elif offer is _Offer.TIME and lines.says_yes(text):
            self._say(Line.TIME_GIVEN)
        elif offer in (_Offer.HINT, _Offer.SKIP) and (
            lines.wants_to_skip(text) or (offer is _Offer.SKIP and lines.says_yes(text))
        ):
            self._move_on()
        elif offer is _Offer.SKIP and lines.says_no(text):
            self._say(Line.TIME_GIVEN)
        else:
            # "No, I'm just thinking" needs no reply. Anything else is an answer
            return offer is not _Offer.END and lines.declines(text)
        return True

    def extend_last_answer(
        self, text: str, question_id: str | None = None
    ) -> list[Command]:
        """The candidate went on talking before hearing what the agent said next.

        With `question_id`, only when that question was the last one.
        """
        if self._last_answered is None or self._last_answer is None:
            return []
        if question_id not in (None, self._last_answered.question_id):
            return []
        self._last_answer = f"{self._last_answer} {text}"
        return [SaveAnswer(self._last_answered.question_id, self._last_answer)]

    def on_rejoin(self) -> list[Command]:
        """The candidate is back after losing the connection."""
        return self._come_back(Line.WELCOME_BACK)

    def _come_back(self, line: Line) -> list[Command]:
        if self._phase not in (_Phase.QUESTION, _Phase.CLOSING):
            return []
        self._silences = 0
        self._offer = None
        self._lead(line)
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
        self._offer = None
        if self._paused:
            if self._silences == 1 and not self.is_out_of_time:
                self._say(Line.PAUSE_CHECK)
            else:
                self._pause_until_another_day()
        elif self.is_closing:
            self._say_goodbye()
        elif self.is_out_of_time:
            self._move_on()
        else:
            step, self._silence_step = self._silence_step, self._silence_step + 1
            self._on_silence_step(step)
        return self._flush()

    def _on_silence_step(self, step: int) -> None:
        if step == 0:
            self._say(Line.TAKE_TIME)
        elif step == 1:
            self._offer = _Offer.REPEAT
            self._say(Line.OFFER_REPEAT)
        elif step == 2:
            self._offer = _Offer.TIME
            self._say(Line.OFFER_TIME)
        elif step == 3 and self.allows_hint:
            self._offer = _Offer.HINT
            self._say(Line.OFFER_HINT)
        elif step == 3:
            self._offer = _Offer.SKIP
            self._say(Line.OFFER_SKIP)
        else:
            self._system_event("no_answer", "Moved on after a long silence")
            self._move_on()

    def on_probe_ready(self, text: str | None) -> list[Command]:
        """The probe question, or None when it could not be written."""
        if self._phase is not _Phase.WRITING_PROBE:
            return []
        problem = relevance.problem_with(text or "", asked=self._asked_texts)
        if text and problem is None:
            self._dynamic_used += 1
            question = self._new_question(
                QuestionOrigin.DYNAMIC,
                text,
                skill=self._probe_skill,
                context_ref="job:skill",
            )
            self._open_topic(question, time_limit_s=None)
        else:
            self._system_event("question_refused", problem or "empty")
            self._leave_items()
        return self._flush()

    def on_question_written(self, text: str | None, skill: str) -> list[Command]:
        """The main question, or None when it could not be written."""
        item = self._open_item
        if self._phase is not _Phase.WRITING_QUESTION or item is None:
            return []
        self._open_item = None
        problem = relevance.problem_with(text or "", asked=self._asked_texts)
        if not text or problem is not None:
            self._system_event("question_refused", problem or "empty")
            text, skill = item.text, item.skill
        # The marks need a skill of the job, in its exact words
        names = {name.casefold(): name for name in self._current_round.skills}
        question = self._new_question(
            QuestionOrigin.DYNAMIC,
            text,
            item=item,
            skill=names.get(skill.casefold().strip(), item.skill),
            context_ref=f"plan:{item.source.value}",
        )
        self._open_topic(question, item.time_limit_s)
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
        if was_asked and topic and not topic.answer_parts and not unsaved_answer:
            self._save_unanswered(topic)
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

        wants_follow_up = decision.action is Action.FOLLOW_UP
        if wants_follow_up and self._is_over_time(topic):
            self._lead(Line.WRAP_UP)
        elif wants_follow_up and self._try_follow_up(topic, decision):
            return
        else:
            # After a refused follow-up, the model's words belong to that follow-up
            by_model = decision.action is Action.NEXT
            self._lead(Line.ACKNOWLEDGE, by_model=by_model)
        self._finish_topic()

    def _try_follow_up(self, topic: _Topic, decision: Decision) -> bool:
        """Ask the proposed question when it holds, or the one that a person approved."""
        if (
            topic.follow_ups >= self._current_round.max_followups
            or self._must_save_time()
            or self._total_time_is_up()
        ):
            return False
        origin = QuestionOrigin(decision.follow_up_kind)
        text = decision.follow_up_text or ""
        problem = relevance.problem_with(
            text, asked=self._asked_texts, allowed=topic.root.text
        )
        if problem is None and not self._is_known_skill(decision.skill):
            problem = "unrelated_skill"
        if problem is None and not self._may_ask(decision.speaker_agent_id):
            # Such as a technical question that the manager would have to ask
            problem = "other_interviewer"
        if problem is None and origin is QuestionOrigin.DYNAMIC:
            if self._dynamic_used >= self.plan.settings.max_dynamic_questions:
                origin = QuestionOrigin.FOLLOW_UP
            else:
                self._dynamic_used += 1
        speaker, by_model = self._follow_up_speaker(decision), True
        if problem is not None:
            self._system_event("question_refused", problem)
            text, topic.approved_follow_up = topic.approved_follow_up, ""
            if not text:
                return False
            origin, speaker, by_model = QuestionOrigin.PREDEFINED, self._floor, False
        if speaker != self._floor:
            # The model's words would sound like the first interviewer
            self._give_floor(speaker, line=Line.CROSS_FOLLOW_UP)
            by_model = False
        topic.follow_ups += 1
        answered = topic.question
        topic.question = self._new_question(
            origin,
            text,
            parent=topic.root,
            skill=decision.skill or topic.root.skill,
            context_ref=f"answer:{answered.question_id}",
        )
        topic.answer_parts = []
        self._ask(topic.question, by_model=by_model)
        return True

    def _follow_up_speaker(self, decision: Decision) -> str:
        """Another interviewer may ask, when the topic belongs to them."""
        speaker = decision.speaker_agent_id
        return speaker if speaker and self._may_ask(speaker) else self._floor

    def _may_ask(self, agent_id: str | None) -> bool:
        return agent_id is None or agent_id in self.follow_up_agent_ids

    def _is_known_skill(self, skill: str | None) -> bool:
        known = [skill.name for skill in self.plan.job.skills]
        known += [
            item.skill for round_ in self.plan.interview_rounds for item in round_.items
        ]
        known += [name for agent in self.plan.agents for name in agent.focus_skills]
        return relevance.is_known_skill(skill, known)

    def _is_over_time(self, topic: _Topic) -> bool:
        now = self._clock()
        answer_limit = self.plan.settings.answer_time_limit_s
        return now - self._listening_since >= answer_limit or (
            topic.time_limit_s is not None
            and now - topic.started_at >= topic.time_limit_s
        )

    # Guardrails: answer the candidate, then stay on the same question

    def _on_side_turn(self, text: str, decision: Decision) -> None:
        topic = self._require_topic()
        category = decision.category
        if category is Category.OTHER_LANGUAGE:
            self._on_other_language(topic, text)
            return
        topic.side_turns += 1
        if topic.side_turns > self._limits.max_side_turns:
            self._guardrail_event(category, "Moved on after too many side turns")
            self._move_on()
        elif category is Category.CLARIFICATION:
            self._guardrail_event(category)
            lead = self._lines.pick(Line.REPEAT)
            self._speak(SpeakKind.REPHRASE, f"{lead} {topic.question.text}")
        elif category is Category.CANDIDATE_QUESTION:
            self._guardrail_event(category)
            self._answer_candidate(decision.addressed_agent_id)
        elif category is Category.ANSWER_REQUEST:
            self._on_hint_request(topic)
        else:
            self._policy_reply(decision)

    def _on_hint_request(self, topic: _Topic) -> None:
        if self._may_hint(topic):
            # Counted before it is said, so that a crash cannot give one for free
            topic.hints += 1
            self._hints_used += 1
            detail = f"{self._hints_used} of {self.plan.settings.hints.per_interview}"
            self._out.append(LogEvent(EventType.HINT, "hint_given", detail))
            self._speak(SpeakKind.HINT, self._lines.pick(Line.ANSWER_REQUEST))
            return
        self._guardrail_event(Category.ANSWER_REQUEST, "No hint left")
        if topic.hints:
            self._offer = _Offer.SKIP
            self._say(Line.NO_HINT_LEFT)
        else:
            self._say(Line.ANSWER_REQUEST)

    def _on_other_language(self, topic: _Topic, text: str) -> None:
        """Ask for English again. After that the words are kept, and people decide."""
        if topic.language_tries < self.plan.settings.language_retries:
            topic.language_tries += 1
            self._language_event("asked_for_english")
            self._say(Line.ENGLISH_PLEASE)
            return
        self._language_event("kept_not_english")
        topic.answer_parts.append(text)
        kept = " ".join(topic.answer_parts)
        self._out.append(SaveAnswer(topic.question.question_id, kept))
        self._lead(Line.MOVE_ON)
        self._finish_topic()

    def _language_event(self, category: str) -> None:
        self._out.append(LogEvent(EventType.LANGUAGE, category))

    def _answer_candidate(self, addressed_id: str | None) -> None:
        """A permitted question. The interviewer they asked answers it."""
        asking = self._floor
        if addressed_id in self._agents and addressed_id != asking:
            self._give_floor(addressed_id, line=None)
        fallback = self._lines.pick(Line.HIRING_TEAM_KNOWS)
        self._speak(SpeakKind.CANDIDATE_ANSWER, fallback)
        self._give_floor(asking, line=None)

    def _move_on(self) -> None:
        self._lead(Line.MOVE_ON)
        self._finish_topic()

    def _policy_reply(self, decision: Decision) -> None:
        category = decision.category
        self._guardrail_event(category)
        if category is Category.CROSS_AGENT_REQUEST:
            self._cross_agent_reply(decision.addressed_agent_id)
        else:
            if category is Category.DISTRESS:
                self._offer = _Offer.PAUSE
            self._say(lines.POLICY_LINES[category])

    def _may_hint(self, topic: _Topic) -> bool:
        limits = self.plan.settings.hints
        return (
            topic.hints < limits.per_question
            and self._hints_used < limits.per_interview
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
            self._give_floor(addressed_id, line=None)
            self._say(Line.CROSS_AGENT)
            self._give_floor(asking, line=None)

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
            self._on_side_turn(text, decision)

    def _on_end_wish(self, *, is_confirmed: bool) -> None:
        """Speech can be misheard, and an ended interview cannot be opened again."""
        if is_confirmed:
            name = self.plan.candidate.first_name
            self._say(Line.ENDED_BY_CANDIDATE, candidate=name)
            self._end(EndReason.CANDIDATE_ENDED)
        else:
            self._offer = _Offer.END
            self._say(Line.CONFIRM_END)

    def _pause_until_another_day(self) -> None:
        self._say(Line.PAUSE_END)
        self._end(EndReason.CANDIDATE_PAUSED)

    # Closing

    def _open_closing(self) -> None:
        self._phase = _Phase.CLOSING
        self._topic = None
        self._closing_since = self._clock()
        self._silences = 0
        self._was_told_unclear = False
        self._was_told_muted = False
        self._say(Line.TIME_UP_CLOSING if self._time_up else Line.CLOSING_QUESTION)

    def _on_closing_reply(self, text: str, decision: Decision) -> None:
        is_policy = decision.category not in (
            Category.ANSWER,
            Category.CLARIFICATION,
            Category.CANDIDATE_QUESTION,
            Category.OFF_TOPIC,
            Category.END_REQUEST,
        )
        is_done = (
            decision.category is Category.END_REQUEST
            or lines.has_no_question(text)
            or lines.asks_to_end(text)
        )
        if is_done and not is_policy:
            self._say_goodbye()
            return
        self._closing_questions += 1
        if (
            self._closing_questions > self._limits.max_closing_questions
            or self.is_out_of_time
        ):
            self._say_goodbye()
        elif decision.category is Category.OTHER_LANGUAGE:
            self._language_event("asked_for_english")
            self._say(Line.ENGLISH_PLEASE)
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
        self._topic = None
        self._skip_remaining_items()
        self._phase = _Phase.ENDED
        self._out.append(End.because(reason))

    # Rounds and items

    @property
    def _current_round(self) -> PlanRound:
        return self.plan.interview_rounds[self._round_index]

    def _next_round(self) -> None:
        if self._total_time_is_up() and self._round_index + 1 < len(
            self.plan.interview_rounds
        ):
            self._time_up = True
            self._skip_remaining_items()
            self._open_closing()
            return
        self._round_index += 1
        if self._round_index >= len(self.plan.interview_rounds):
            self._open_closing()
            return
        round_ = self._current_round
        self._queue = sorted(round_.items, key=lambda item: item.ord)
        if round_.type is RoundType.CODING:
            detail = f"Round {round_.ord}: {round_.name}"
            self._system_event("coding_round_skipped", detail)
            self._queue = []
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
        # Must-ask questions are chosen first. They are asked even after the time of the
        # round, so that everyone gets the same ones
        has_must_ask = any(item.is_mandatory for item in self._queue)
        if (
            not self._queue
            or self._asked_in_round >= round_.target_questions
            or (
                not has_must_ask
                and (self._round_time_left() <= 0 or self._must_save_time())
            )
        ):
            self._leave_items()
            return
        item = self._choose_item()
        self._queue.remove(item)
        self._asked_in_round += 1
        asker = self._asker_for(item)
        self._in_a_row = self._in_a_row + 1 if asker == self._floor else 1
        self._asked_by[asker] = self._asked_by.get(asker, 0) + 1
        self._give_floor(asker)
        if self._is_ai_led:
            self._phase = _Phase.WRITING_QUESTION
            self._open_item = item
            self._out.append(WriteQuestion(self._describe_question(item)))
            return
        question = self._new_question(
            QuestionOrigin.PREDEFINED,
            item.text,
            item=item,
            skill=item.skill,
            context_ref=f"plan:{item.source.value}",
        )
        self._open_topic(question, item.time_limit_s, item.follow_up)

    def _choose_item(self) -> PlanItem:
        """The planned question that fits best now.

        Mandatory ones come first, so that time can only run out on the others. Then one
        about something the candidate just mentioned. An interviewer asks at most two in
        a row, and then the one who asked least goes on.
        """
        if self._is_ai_led or self._position == 0:
            # In order, so that the next one can be written in advance. And the first question opens the interview, so its place is on purpose
            return min(self._queue, key=lambda i: (not i.is_mandatory, i.ord))
        answer = (self._last_answer or "").casefold()

        def order(item: PlanItem) -> tuple[bool, bool, bool, int, int]:
            asker = self._asker_for(item)
            is_current = asker == self._floor
            stays = self._in_a_row < 2
            return (
                not item.is_mandatory,
                item.skill.casefold() not in answer,
                is_current is not stays,
                self._asked_by.get(asker, 0),
                item.ord,
            )

        return min(self._queue, key=order)

    def _leave_items(self) -> None:
        missed = [item for item in self._queue if item.is_mandatory]
        if missed:
            detail = f"{len(missed)} in round {self._current_round.ord}"
            self._system_event("mandatory_items_skipped", detail)
        self._queue = []
        skill = self._next_probe_skill()
        if (
            skill is not None
            and self._round_time_left() >= self._limits.probe_min_s
            and not self._must_save_time()
        ):
            self._probed.add(self._probe_key(skill))
            self._give_floor(self._owner_of(skill))
            self._phase = _Phase.WRITING_PROBE
            self._probe_skill = skill
            self._out.append(MakeProbe(self._describe_probe(skill)))
        else:
            self._next_round()

    def _next_probe_skill(self) -> str | None:
        """What to ask one more question about, or None."""
        if self._is_section:
            # Someone on the hiring team chose it, so earlier questions do not matter
            topics = self._current_round.probe_topics
            return next(
                (s for s in topics if self._probe_key(s) not in self._probed), None
            )
        # In a panel: a skill of the job that no question touched yet
        if self._dynamic_used >= self.plan.settings.max_dynamic_questions:
            return None
        coming = {item.skill.casefold() for item in self._queue}
        for skill in self._current_round.probe_topics:
            name = skill.casefold()
            if skill not in self._probed and name not in self._used_skills | coming:
                return skill
        return None

    @property
    def _is_section(self) -> bool:
        """One interviewer leads the round alone. A panel has more of them."""
        return not self._current_round.panel_agent_ids

    @property
    def _is_ai_led(self) -> bool:
        return self.plan.settings.is_ai_led

    def _describe_question(self, item: PlanItem) -> str:
        """The brief for the model. It holds nothing that a candidate may not hear."""
        round_, job = self._current_round, self.plan.job
        agent = self._agents[self._asker_for(item)]
        is_expert = agent.role_type in _EXPERTS
        # Experts go through the skills. The others choose what fits their role
        names = [item.skill] if is_expert else (round_.skills or [item.skill])
        brief: dict[str, object] = {
            "job": job.title,
            "experience": job.experience,
            "job_description": job.responsibilities,
            "interviewer_role": agent.role_type.value,
            "part_of_interview": round_.name,
            "guidance": agent.instructions,
            "skills": names,
            "is_first_question": not self._asked_texts,
            "already_asked": self._asked_texts,
        }
        if item.source is PlanSourceType.RESUME:
            wanted = {name.casefold() for name in names}
            brief["resume_lines"] = [
                skill.resume_quote
                for skill in job.skills
                if skill.name.casefold() in wanted and skill.resume_quote
            ]
        return json.dumps(brief, ensure_ascii=False)

    def _probe_key(self, skill: str) -> str:
        """Two sections can choose the same skill. Then each one asks."""
        return f"{self._current_round.round_id}:{skill}" if self._is_section else skill

    def _describe_probe(self, skill: str) -> str:
        """For the model. A skill the resume does not show is never called claimed."""
        claimed = {s.name.casefold() for s in self.plan.job.skills if s.is_claimed}
        source = (
            "in the resume" if skill.casefold() in claimed else "needed for the job"
        )
        role = self._agents[self._owner_of(skill)].role_type.value
        topic = (
            f"{skill} ({source}). The job: {self.plan.job.title}. "
            f"Role of the interviewer: {role}"
        )
        if not self._is_section:
            return topic
        # From the plan and not from the call, so the question can be written in advance
        planned = [
            item.text
            for round_ in self.plan.interview_rounds
            for item in round_.items
            if item.skill.casefold() == skill.casefold() and not self._is_ai_led
        ]
        topic += f". This part of the interview: {self._current_round.name}"
        return (
            f"{topic}. Planned questions: {' | '.join(planned)}" if planned else topic
        )

    def _asker_for(self, item: PlanItem) -> str:
        return item.agent_id or self._owner_of(item.skill)

    def _owner_of(self, skill: str) -> str:
        round_ = self._current_round
        for agent_id in round_.panel_agent_ids:
            focus = {s.casefold() for s in self._agents[agent_id].focus_skills}
            if skill.casefold() in focus:
                return agent_id
        known = {s.name.casefold() for s in self.plan.job.skills}
        if skill.casefold() in known:
            for agent_id in round_.panel_agent_ids:
                if self._agents[agent_id].role_type in _EXPERTS:
                    return agent_id
        return round_.lead_agent_id

    def _open_topic(
        self, question: Question, time_limit_s: float | None, follow_up: str = ""
    ) -> None:
        self._phase = _Phase.QUESTION
        self._topic = _Topic(
            question,
            question,
            self._clock(),
            time_limit_s,
            approved_follow_up=follow_up,
        )
        self._ask(question)

    def _finish_topic(self) -> None:
        topic = self._require_topic()
        if not topic.answer_parts:
            self._save_unanswered(topic)
        self._topic = None
        # Without questions left, this leads to a new question or to the next round
        self._next_item()

    def _save_unanswered(self, topic: _Topic) -> None:
        question_id = topic.question.question_id
        self._out.append(SaveAnswer(question_id, "", AnswerStatus.UNANSWERED))

    def _round_time_left(self) -> float:
        elapsed = self._clock() - self._round_started_at
        return self._current_round.duration_s - elapsed

    def _must_save_time(self) -> bool:
        """Whether the must-ask questions that still wait need all the time left."""
        here = sum(item.is_mandatory for item in self._queue)
        later = sum(
            item.is_mandatory
            for round_ in self.plan.interview_rounds[self._round_index + 1 :]
            if round_.type is not RoundType.CODING
            for item in round_.items
        )
        reserve = self._limits.must_ask_reserve_s
        if here and self._round_time_left() < here * reserve:
            return True
        waiting = here + later
        return waiting > 0 and self.time_left_s < waiting * reserve

    def _total_time_is_up(self) -> bool:
        elapsed = self._clock() - self._started_at
        return elapsed >= self.plan.settings.total_duration_s

    # Building commands

    def _new_question(
        self,
        origin: QuestionOrigin,
        text: str,
        *,
        item: PlanItem | None = None,
        parent: Question | None = None,
        skill: str | None = None,
        context_ref: str = "",
    ) -> Question:
        position, self._position = self._position, self._position + 1
        self._asked_texts.append(text)
        if skill:
            self._used_skills.add(skill.casefold())
        return Question(
            question_id=self._new_id(),
            round_id=self._current_round.round_id,
            agent_id=self._floor,
            origin=origin,
            text=text,
            position=position,
            plan_item_id=item.plan_item_id if item else None,
            parent_question_id=parent.question_id if parent else None,
            skill=skill,
            context_ref=context_ref,
            is_practical=item is not None and item.kind is ItemKind.PRACTICAL,
        )

    def _ask(self, question: Question, *, by_model: bool = False) -> None:
        """The only way any question is asked, so every one is recorded."""
        self._silences = 0
        self._was_told_unclear = False
        self._was_told_muted = False
        self._silence_step = 0
        self._out.append(Ask(question, by_model))

    def _give_floor(self, agent_id: str, *, line: Line | None = Line.HAND_OFF) -> None:
        if agent_id == self._floor:
            return
        agent = self._agents[agent_id]
        met = agent_id in self._introduced
        names = {
            "candidate": self.plan.candidate.first_name,
            "agent": agent.display_name,
            "label": lines.ROLE_LABELS[agent.role_type],
        }
        if line is Line.HAND_OFF and met:
            line = Line.HAND_BACK
        text = self._lines.pick(line, **names) if line else None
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

    def _skip_remaining_items(self) -> None:
        missed = [item for item in self._queue if item.is_mandatory]
        for round_ in self.plan.interview_rounds[self._round_index + 1 :]:
            missed += [item for item in round_.items if item.is_mandatory]
        if missed:
            self._system_event("mandatory_items_skipped", f"{len(missed)} in total")
        self._queue = []
        self._round_index = len(self.plan.interview_rounds)

    def _require_topic(self) -> _Topic:
        if self._topic is None:
            raise RuntimeError("No question is open.")
        return self._topic

    def _flush(self) -> list[Command]:
        out, self._out = self._out, []
        return out


def _load_question(values: dict[str, Any]) -> Question:
    return Question(**{**values, "origin": QuestionOrigin(values["origin"])})
