"""Runs one interview: carries out the orchestrator's commands on the live session."""

import asyncio
import logging
import re
import time
import uuid
from collections.abc import AsyncIterable, AsyncIterator, Coroutine, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum, auto
from typing import Any, Protocol

from livekit.agents import NOT_GIVEN, AgentSession, llm
from livekit.agents.voice import SpeechHandle

from voice_agent.agents import CandidateTurn, InterviewerAgent
from voice_agent.contract import (
    Action,
    AnswerUpdate,
    Category,
    Decision,
    EndReason,
    EventCreate,
    EventType,
    InterviewComplete,
    LatencySummary,
    LivePlan,
    PlanAgent,
    PlanItemUpdate,
    QuestionCreate,
    Speaker,
    TurnCreate,
)
from voice_agent.guardrails import (
    Blocked,
    PreCheck,
    filter_speech,
    is_filler,
    is_sound,
    pre_check,
)
from voice_agent.lines import Line
from voice_agent.orchestrator import (
    Ask,
    Command,
    End,
    HandOff,
    Lead,
    LogEvent,
    MakeProbe,
    MarkItem,
    Orchestrator,
    Question,
    SaveAnswer,
    Say,
    Speak,
    SpeakKind,
)
from voice_agent.recorder import Recorder
from voice_agent.timeline import Timeline
from voice_agent.turn_call import (
    Turn,
    TurnCall,
    TurnCaller,
    TurnInput,
    fallback_decision,
    simple_decision,
)

logger = logging.getLogger(__name__)

POLL_S = 0.2
RECENT_TURNS = 6
# How long to wait for the rest of a sentence the candidate has started
MORE_SPEECH_TIMEOUT_S = 30.0
# Flux reports words all the time while someone speaks. Without any for this long, a
# turn it has not ended is noise
OPEN_TURN_LIMIT_S = 10.0
TURN_DELIVERY_S = 0.5
HAND_OFF_TIMEOUT_S = 10.0
VOICE_CHECK_S = 5.0
# In a longer reply, words such as "I was so stressed" are part of the story, so the
# model has to judge them
LOCAL_CHECK_MAX_WORDS = 25


class Publisher(Protocol):
    """Tells the candidate's page what is going on."""

    async def speaker(self, agent: PlanAgent) -> None: ...

    async def ended(self, reason: EndReason) -> None: ...


class PausableClock:
    """Time that stops while the candidate is disconnected."""

    def __init__(self) -> None:
        self._stopped_for = 0.0
        self._paused_at: float | None = None

    def __call__(self) -> float:
        now = self._paused_at if self._paused_at is not None else time.monotonic()
        return now - self._stopped_for

    def pause(self) -> None:
        if self._paused_at is None:
            self._paused_at = time.monotonic()

    def resume(self) -> None:
        if self._paused_at is not None:
            self._stopped_for += time.monotonic() - self._paused_at
            self._paused_at = None


class LatencyMeter:
    """From the end of the candidate's turn to the first agent audio."""

    def __init__(self) -> None:
        self.decision_timeouts = 0
        self._values_ms: list[int] = []
        self._turn_ended_at: float | None = None

    def turn_ended(self) -> None:
        self._turn_ended_at = time.monotonic()

    def cancel(self) -> None:
        self._turn_ended_at = None

    def agent_is_audible(self) -> None:
        if self._turn_ended_at is None:
            return
        value = round((time.monotonic() - self._turn_ended_at) * 1000)
        self._turn_ended_at = None
        self._values_ms.append(value)
        logger.info("Turn latency", extra={"latency_ms": value})

    def summary(self) -> LatencySummary:
        values = sorted(self._values_ms)
        count = len(values)
        return LatencySummary(
            turns=count,
            avg_ms=round(sum(values) / count) if count else 0,
            # The smallest value that at least 95% of the turns do not exceed
            p95_ms=values[-(-95 * count // 100) - 1] if count else 0,
            max_ms=values[-1] if count else 0,
            decision_timeouts=self.decision_timeouts,
        )


class _Signal(Enum):
    SILENCE = auto()
    UNCLEAR = auto()
    REJOINED = auto()


class _CandidateLeftError(Exception):
    pass


@dataclass(frozen=True)
class _Spoken:
    text: str
    interrupted: bool


class InterviewRunner:
    def __init__(
        self,
        *,
        plan: LivePlan,
        flow: Orchestrator,
        clock: PausableClock,
        caller: TurnCaller,
        turn_timeout_s: float,
        noise_limit_s: float,
        recorder: Recorder,
        publisher: Publisher,
        rejoin_timeout_s: float,
        timeline: Timeline | None = None,
        unclear_speech_s: float = 0,
    ) -> None:
        self._plan = plan
        self._flow = flow
        self._clock = clock
        self._caller = caller
        self._turn_timeout_s = turn_timeout_s
        self._noise_limit_s = noise_limit_s
        self._unclear_speech_s = unclear_speech_s
        self._recorder = recorder
        self._publisher = publisher
        self._rejoin_timeout_s = rejoin_timeout_s
        self._timeline = timeline or Timeline()

        self._session: AgentSession[None] | None = None
        self._agents: dict[str, InterviewerAgent] = {}
        self._agent: InterviewerAgent | None = None

        self._turns: asyncio.Queue[CandidateTurn] = asyncio.Queue()
        self._history: list[Turn] = []
        self._seq = 0
        self._latency = LatencyMeter()
        self._last_words_at = 0.0
        # Changes only when the text does. For unclear sound, Flux can report the same
        # word again and again
        self._heard_text = ""
        self._new_words_at = 0.0
        # Since when the microphone picks up a sound, or None while it is quiet
        self._sound_since: float | None = None
        # Flux heard words and has not ended the turn
        self._is_turn_open = False
        self._turn_closed_at: float | None = None
        # The question the candidate has not heard, because they were still talking
        self._unheard: Question | None = None
        self._present = asyncio.Event()
        self._present.set()
        self._rejoined = False
        self._completed = False
        self._end_requested = asyncio.Event()
        self._speech: SpeechHandle | None = None
        # An answer whose decision is not ready yet
        self._undecided: str | None = None
        self._last_asked_id: str | None = None

        # The call for the current reply, whose words the commands may use
        self._call: TurnCall | None = None
        # A call that started before the end of the turn was certain
        self._early_call: TurnCall | None = None
        # Fixed words that wait for the next speech
        self._lead = ""
        self._is_executing = False
        self._probes: dict[str, asyncio.Task[str | None]] = {}
        self._background: set[asyncio.Task[Any]] = set()

    def attach(
        self, session: AgentSession[None], agents: dict[str, InterviewerAgent]
    ) -> InterviewerAgent:
        """Connect the live session. Returns the agent it has to start with."""
        self._session = session
        self._agents = agents
        self._agent = agents[self._flow.current_agent.agent_id]
        return self._agent

    # What happens in the room. These never block

    def on_candidate_turn(self, turn: CandidateTurn) -> None:
        self._latency.turn_ended()
        self._is_turn_open = False
        self._last_words_at = time.monotonic()
        self._heard_text = ""
        self._timeline.mark(
            "turn", ended_at=turn.ended_at, words=len(turn.text.split())
        )
        self._record_turn(
            Speaker.CANDIDATE, None, turn.text, False, turn.started_at, turn.ended_at
        )
        self._turns.put_nowait(turn)

    def on_words(self, text: str) -> None:
        self._last_words_at = time.monotonic()
        if text != self._heard_text:
            self._heard_text = text
            self._new_words_at = self._last_words_at

    def on_candidate_sound(self, is_audible: bool) -> None:
        self._sound_since = time.monotonic() if is_audible else None

    def on_turn_started(self) -> None:
        self._is_turn_open = True
        self._turn_closed_at = None
        self._last_words_at = time.monotonic()
        self._caller.keep_connected()

    def on_turn_ended(self) -> None:
        # LiveKit delivers the turn a moment later, unless it had too few words
        self._turn_closed_at = time.monotonic()

    def on_early_end(self, text: str) -> None:
        """The candidate has probably finished, so the call can start already.

        Nothing is said before the end of the turn is certain.
        """
        if self._undecided:
            text = f"{self._undecided} {text}"
        if (
            self._is_executing
            or self._unheard is not None
            or self._flow.has_ended
            or self._end_requested.is_set()
            or not self._needs_model(text)
        ):
            return
        self._drop_early_call("replaced")
        self._timeline.mark("early_call")
        self._early_call = self._caller.start(self._turn_input(text))

    def on_turn_resumed(self) -> None:
        self._drop_early_call("resumed")

    def _drop_early_call(self, reason: str) -> None:
        if self._early_call is not None:
            self._early_call = None
            self._timeline.mark("early_call_unused", reason=reason)

    def on_agent_speaking(self) -> None:
        self._latency.agent_is_audible()

    def on_blocked(self, reason: Blocked, _sentence: str) -> None:
        # The sentence is not logged, because it is exactly what must not be kept
        logger.warning("Agent speech blocked", extra={"reason": reason.value})
        self._record_event(EventType.GUARDRAIL, "output_blocked", reason.value)

    def on_candidate_left(self) -> None:
        if self._present.is_set() and not self._completed:
            self._present.clear()
            self._clock.pause()
            if not self._end_requested.is_set():
                self._record_event(EventType.SYSTEM, "candidate_disconnected", "")

    def on_candidate_joined(self) -> None:
        if not self._present.is_set() and not self._completed:
            self._present.set()
            self._clock.resume()
            self._rejoined = True
            self._record_event(EventType.SYSTEM, "candidate_rejoined", "")

    def on_end_requested(self) -> None:
        """The candidate pressed End. Stops the current speech at once."""
        # When the last words are already being said, they can finish
        if self._flow.has_ended or self._end_requested.is_set():
            return
        self._end_requested.set()
        self._latency.cancel()
        self._record_event(EventType.SYSTEM, "end_requested", "")
        if self._speech is not None:
            # Also a line that the candidate's voice cannot interrupt
            self._speech.interrupt(force=True)

    # The interview

    async def run(self) -> None:
        """Run to the end. The interview is always completed, even after an error."""
        try:
            await self._publisher.speaker(self._flow.current_agent)
            self._run_in_background(self._keep_voices_open())
            commands = self._flow.start()
            self._caller.warm_up(self._turn_input("Hello."))
            await self._execute(commands)
            while not self._flow.has_ended:
                if self._end_requested.is_set():
                    commands = await self._farewell()
                else:
                    commands = await self._next_commands()
                await self._execute(commands)
        except _CandidateLeftError:
            await self.stop(EndReason.CANDIDATE_LEFT)
        except Exception:
            logger.exception("The interview failed")
            await self.stop(EndReason.ERROR)
        finally:
            for task in [*self._background, *self._probes.values()]:
                task.cancel()

    def _run_in_background(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _keep_voices_open(self) -> None:
        """Every voice stays connected, so that no speech waits for a connection."""
        while True:
            for agent in self._agents.values():
                if self._speech is None or agent is not self._agent:
                    agent.warm_up_voice()
            await asyncio.sleep(VOICE_CHECK_S)

    async def stop(self, reason: EndReason) -> None:
        """End without speaking. Does nothing when the interview is already complete."""
        await self._execute(self._flow.abort(reason))
        if not self._completed:
            # The flow had ended, but its last commands did not all run
            await self._complete(End.because(reason))

    async def _next_commands(self) -> list[Command]:
        event = await self._next_event()
        if event is None:
            return []
        if event is _Signal.SILENCE:
            commands = self._flow.on_silence()
            self._timeline.mark("silence_action", action=_silence_action(commands))
            return commands
        if event is _Signal.UNCLEAR:
            self._timeline.mark("unclear_speech")
            return self._flow.on_unclear_speech()
        if event is _Signal.REJOINED:
            return self._flow.on_rejoin()
        assert isinstance(event, CandidateTurn)
        if self._unheard is not None:
            await self._ask_unheard(self._unheard, event.text)
            return []
        if is_sound(event.text) or (
            is_filler(event.text) and not self._flow.expects_short_reply
        ):
            self._latency.cancel()
            self._drop_early_call("filler")
            self._timeline.mark("filler")
            return []
        return await self._reply_to(event)

    async def _ask_unheard(self, question: Question, text: str) -> None:
        """They spoke over the question, so what they said belongs to the last answer."""
        if not is_filler(text) and self._local_match(text) is None:
            await self._execute(self._flow.extend_last_answer(text))
        await self._ask_aloud(question)
        self._flow.on_listening()

    @property
    def _is_cut_short(self) -> bool:
        """End was pressed, so nothing but the farewell may still be said."""
        return self._end_requested.is_set() and not self._flow.has_ended

    async def _farewell(self) -> list[Command]:
        """End at the candidate's request, without losing their last answer."""
        self._lead = ""
        parts = [self._undecided] if self._undecided else []
        while not self._turns.empty():
            parts.append(self._turns.get_nowait().text)
        text: str | None = " ".join(parts)
        if (
            not text
            or is_filler(text)
            or self._flow.expects_short_reply
            or pre_check(text, self._plan.agents) is not None
        ):
            text = None
        if text and self._unheard is not None:
            await self._execute(self._flow.extend_last_answer(text))
            text = None
        question = self._flow.current_question
        was_asked = question is not None and question.question_id == self._last_asked_id
        return self._flow.on_end_requested(
            unsaved_answer=text if was_asked else None, was_asked=was_asked
        )

    async def _unless_ending[T](self, call: Coroutine[Any, Any, T]) -> T | None:
        """The result, or None as soon as the candidate asks to end."""
        task = asyncio.create_task(call)
        ending = asyncio.create_task(self._end_requested.wait())
        try:
            await asyncio.wait({task, ending}, return_when=asyncio.FIRST_COMPLETED)
            return None if self._is_cut_short else task.result()
        finally:
            task.cancel()
            ending.cancel()

    async def _next_event(self) -> CandidateTurn | _Signal | None:
        quiet_since = checked_at = self._clock()
        words_at = self._new_words_at
        unclear_s = 0.0
        while not self._is_cut_short:
            try:
                return await asyncio.wait_for(self._turns.get(), POLL_S)
            except TimeoutError:
                pass
            if self._is_cut_short:
                break
            await self._wait_until_present()
            if self._rejoined:
                self._rejoined = False
                return _Signal.REJOINED
            now = self._clock()
            if self._new_words_at != words_at:
                words_at, unclear_s = self._new_words_at, 0.0
            elif self._sound_since is not None:
                # The sound may stop in between, as it does when someone talks
                unclear_s += now - checked_at
            checked_at = now
            if (
                0 < self._unclear_speech_s <= unclear_s
                and self._flow.allows_unclear_prompt
            ):
                return _Signal.UNCLEAR
            if self._is_candidate_talking():
                quiet_since = self._clock()
            elif self._clock() - quiet_since >= self._flow.silence_timeout():
                self._timeline.mark(
                    "silence",
                    waited_s=round(self._clock() - quiet_since, 1),
                    limit_s=self._flow.silence_timeout(),
                    since_words_s=round(time.monotonic() - self._last_words_at, 1)
                    if self._last_words_at
                    else None,
                )
                return _Signal.SILENCE
        return None

    async def _reply_to(self, turn: CandidateTurn) -> list[Command]:
        text = turn.text
        while True:
            self._undecided = text
            result = await self._unless_ending(self._decide(text))
            if result is None:
                return []
            decision, call = result
            # A pause to think can look like the end. If the candidate goes on before
            # we answer, both parts are one answer
            more = await self._rest_of_the_answer()
            if self._is_cut_short:
                if more is not None:
                    self._undecided = f"{text} {more.text}"
                return []
            if more is None:
                break
            text = f"{text} {more.text}"
        self._undecided = None
        commands = self._flow.on_answer(text, decision)
        if decision.action is Action.FOLLOW_UP and not any(
            isinstance(command, Ask) and command.by_model for command in commands
        ):
            self._timeline.mark("overruled")
        self._call = call
        return commands

    async def _decide(self, text: str) -> tuple[Decision, TurnCall | None]:
        """What to do with the reply, and the call that still writes what to say."""
        started = time.monotonic()
        call: TurnCall | None = None
        timed_out = False
        early = False
        decision = self._decide_locally(text)
        source = "local"
        if decision is None:
            source = "model"
            call = self._take_early_call(text)
            early = call is not None
            if call is None:
                call = self._caller.start(self._turn_input(text))
            decision = await call.decision(self._turn_timeout_s)
            if decision is None:
                source = "fallback"
                timed_out = not call.is_decided
                call = None
                decision = fallback_decision(text, self._plan.agents)
        else:
            self._drop_early_call("local")
        self._latency.decision_timeouts += timed_out
        outcome: dict[str, Any] = {
            "source": source,
            "early": early,
            "category": decision.category.value,
            "verdict": decision.verdict.value,
            "action": decision.action.value,
            "elapsed_ms": round((time.monotonic() - started) * 1000),
            "timed_out": timed_out,
        }
        self._timeline.mark("decision", **outcome)
        logger.info("Decision", extra=outcome)
        return decision, call

    def _decide_locally(self, text: str) -> Decision | None:
        match = self._local_match(text)
        if match is not None:
            return simple_decision(match.category, match.addressed_agent_id)
        if self._flow.needs_no_decision(text):
            return simple_decision()
        return None

    def _local_match(self, text: str) -> PreCheck | None:
        if len(text.split()) > LOCAL_CHECK_MAX_WORDS:
            return None
        match = pre_check(text, self._plan.agents)
        if (
            match is not None
            and match.category is Category.ANSWER_REQUEST
            and self._flow.allows_nudge
        ):
            # Only the model can write a nudge
            return None
        return match

    def _needs_model(self, text: str) -> bool:
        return not is_filler(text) and self._decide_locally(text) is None

    def _take_early_call(self, text: str) -> TurnCall | None:
        call = self._early_call
        if call is None:
            return None
        question = self._flow.current_question
        if (
            _plain(call.data.reply) != _plain(text)
            or call.data.question != (question.text if question else None)
        ):
            self._drop_early_call("changed")
            return None
        self._early_call = None
        ahead_ms = round((time.time() - call.started_at) * 1000)
        self._timeline.mark("early_call_used", ahead_ms=ahead_ms)
        return call

    async def _rest_of_the_answer(self) -> CandidateTurn | None:
        deadline = time.monotonic() + MORE_SPEECH_TIMEOUT_S
        # Only words count here. Waiting for noise would delay the reply
        while not self._is_cut_short and (
            self._is_saying_words() or not self._turns.empty()
        ):
            try:
                return await asyncio.wait_for(self._turns.get(), POLL_S)
            except TimeoutError:
                if time.monotonic() > deadline:
                    break
        return None

    def _is_saying_words(self) -> bool:
        now = time.monotonic()
        if not self._is_turn_open:
            return False
        if self._turn_closed_at is not None:
            return now - self._turn_closed_at < TURN_DELIVERY_S
        return now - self._last_words_at < OPEN_TURN_LIMIT_S

    def _is_candidate_talking(self) -> bool:
        """Any sound counts, because someone who makes a sound is not silent.

        Only steady noise without words, such as a fan, stops counting after a while.
        """
        if self._is_saying_words():
            return True
        if self._sound_since is None:
            return False
        since = max(self._sound_since, self._last_words_at)
        return time.monotonic() - since < self._noise_limit_s

    def _turn_input(self, reply: str) -> TurnInput:
        assert self._agent is not None
        question = self._flow.current_question
        return TurnInput(
            reply=reply,
            question=question.text if question else None,
            skill=question.skill if question else None,
            next_question=self._flow.next_planned_question(),
            follow_ups_used=self._flow.follow_ups_used,
            allows_follow_up=self._flow.allows_follow_up,
            allows_nudge=self._flow.allows_nudge,
            is_closing=self._flow.is_closing,
            company_info=self._plan.company_blurb,
            agents=self._plan.agents,
            asking_agent_id=self._flow.current_agent.agent_id,
            instructions=self._agents[self._flow.current_agent.agent_id].persona_text,
            recent_turns=self._recent_turns(),
        )

    def _recent_turns(self) -> list[Turn]:
        """Up to what the agent said last. After that comes the reply itself."""
        end = len(self._history)
        while end and self._history[end - 1].speaker != Speaker.AGENT:
            end -= 1
        return self._history[max(0, end - RECENT_TURNS) : end]

    # Commands

    async def _execute(self, commands: Sequence[Command]) -> None:
        is_nested, self._is_executing = self._is_executing, True
        try:
            await self._execute_all(commands)
        finally:
            self._is_executing = is_nested
            if not is_nested:
                self._call = None
        self._prepare_probe()

    async def _execute_all(self, commands: Sequence[Command]) -> None:
        for position, command in enumerate(commands):
            spoken = await self._execute_one(command)
            has_more_speech = any(
                isinstance(later, Say | Lead | Ask | Speak | HandOff | MakeProbe)
                for later in commands[position + 1 :]
            )
            if (
                spoken is not None
                and spoken.interrupted
                and has_more_speech
                and not self._is_cut_short
            ):
                await self._hear_interjection(spoken)
        if commands:
            self._flow.on_listening()

    async def _execute_one(self, command: Command) -> _Spoken | None:
        # Records still have to be sent, but nothing new is said or asked
        if self._is_cut_short and isinstance(
            command, Say | Lead | Ask | Speak | HandOff | MakeProbe
        ):
            return None
        match command:
            case Say(text, Line.UNCLEAR_SPEECH):
                # LiveKit holds other speech back until the candidate is quiet. This line
                # is for someone who is talking
                return await self._say(text, waits=False)
            case Say(text):
                return await self._say(text)
            case Lead():
                self._lead += f"{await self._lead_text(command)} "
            case Ask(question, by_model):
                self._last_asked_id = question.question_id
                self._timeline.mark("ask", source=question.source.value)
                self._recorder.question(
                    QuestionCreate(
                        question_id=question.question_id,
                        round_id=question.round_id,
                        agent_id=question.agent_id,
                        plan_item_id=question.plan_item_id,
                        parent_question_id=question.parent_question_id,
                        source=question.source,
                        text=question.text,
                        skill=question.skill,
                        difficulty=question.difficulty,
                        asked_at=utc_now(),
                    )
                )
                return await self._ask_aloud(question, by_model=by_model)
            case Speak(kind, question, fallback):
                self._timeline.mark("speak", kind=kind.value)
                if kind is SpeakKind.REPEAT:
                    return await self._say(fallback)
                allowed = question.text if question else ""
                return await self._say_model_words(fallback, allowed=allowed)
            case HandOff(agent_id, line):
                spoken = await self._say(line or "") if line or self._lead else None
                if self._is_cut_short:
                    return None
                await self._hand_off(agent_id)
                return spoken
            case MakeProbe(topic):
                probe = await self._unless_ending(self._probe(topic))
                if not self._is_cut_short:
                    await self._execute(self._flow.on_probe_ready(probe))
            case SaveAnswer(question_id, text):
                update = AnswerUpdate(answer_text=text, answered_at=utc_now())
                self._recorder.answer(question_id, update)
            case MarkItem(item_id, status):
                self._recorder.plan_item(item_id, PlanItemUpdate(status=status))
            case LogEvent(type_, category, detail):
                self._record_event(type_, category, detail)
            case End():
                await self._complete(command)
        return None

    async def _hand_off(self, agent_id: str) -> None:
        assert self._session is not None
        agent = self._agents[agent_id]
        self._timeline.mark("handoff", to=agent.persona.display_name)
        agent.entered.clear()
        self._session.update_agent(agent)
        async with asyncio.timeout(HAND_OFF_TIMEOUT_S):
            await agent.entered.wait()
        self._agent = agent
        self._timeline.mark("handoff_done", to=agent.persona.display_name)
        await self._publisher.speaker(agent.persona)

    async def _complete(self, end: End) -> None:
        if self._completed:
            return
        self._completed = True
        summary = self._latency.summary()
        self._recorder.complete(
            InterviewComplete(
                status=end.status,
                end_reason=end.reason,
                ended_at=utc_now(),
                latency_summary=summary,
            )
        )
        logger.info(
            "Interview ended",
            extra={"end_reason": end.reason.value, **summary.model_dump()},
        )
        self._timeline.mark("ended", reason=end.reason.value, **summary.model_dump())
        await self._publisher.ended(end.reason)

    # Speech

    async def _lead_text(self, lead: Lead) -> str:
        if lead.by_model and self._call is not None:
            words = await self._call.acknowledgement()
            if words is not None:
                return words
            self._timeline.mark("fixed_acknowledgement")
        return lead.text

    async def _ask_aloud(self, question: Question, *, by_model: bool = False) -> _Spoken:
        self._unheard = None
        if by_model:
            spoken = await self._say_model_words(question.text, allowed=question.text)
            was_heard = bool(spoken.text)
        else:
            spoken = await self._say(question.text)
            was_heard = _contains_start(spoken.text, question.text)
        if spoken.interrupted and not was_heard:
            self._unheard = question
        return spoken

    def _prepare_probe(self) -> None:
        """Write the probe while the round is still going on, so nobody waits for it."""
        topic = self._flow.next_probe_topic
        if topic is not None and topic not in self._probes:
            self._probes[topic] = asyncio.create_task(self._caller.write_probe(topic))

    async def _probe(self, topic: str) -> str | None:
        task = self._probes.get(topic)
        if task is None:
            return await self._caller.write_probe(topic)
        return await asyncio.shield(task)

    async def _can_speak(self) -> bool:
        if self._end_requested.is_set():
            # They may have closed the page after pressing End
            return self._flow.has_ended and self._present.is_set()
        await self._wait_until_present()
        return True

    async def _say(
        self, text: str | AsyncIterable[str], *, waits: bool = True
    ) -> _Spoken:
        lead, self._lead = self._lead, ""
        if not await self._can_speak():
            return _Spoken("", interrupted=True)
        assert self._session is not None
        is_fixed = isinstance(text, str)
        self._timeline.mark("speech", kind="fixed" if is_fixed else "model")
        return await self._play(
            self._session.say(
                f"{lead}{text}".strip() if is_fixed else text,
                allow_interruptions=NOT_GIVEN if waits else False,
            )
        )

    async def _say_model_words(self, fallback: str, *, allowed: str) -> _Spoken:
        """Speak what the model is writing, or the fallback when it wrote nothing."""
        if self._call is None:
            return await self._say(fallback)
        spoken = await self._say(self._model_words(self._call, fallback, allowed))
        if not spoken.text and not spoken.interrupted:
            logger.warning("Nothing was said, so the fallback is spoken")
            return await self._say(fallback)
        return spoken

    async def _model_words(
        self, call: TurnCall, fallback: str, allowed: str
    ) -> AsyncIterator[str]:
        is_blocked = False
        has_words = False

        def on_blocked(reason: Blocked, sentence: str) -> None:
            nonlocal is_blocked
            is_blocked = True
            self.on_blocked(reason, sentence)

        async for sentence in filter_speech(
            call.speech(), fallback=fallback, allowed=allowed, on_blocked=on_blocked
        ):
            has_words = True
            yield sentence
        # The candidate must always hear the question, even when the call broke off
        if not is_blocked and not (has_words and call.is_complete):
            yield f" {fallback}" if has_words else fallback

    async def _play(self, handle: SpeechHandle) -> _Spoken:
        started = time.time()
        self._speech = handle
        await handle
        self._speech = None
        assert self._agent is not None
        self._agent.voice_was_used()
        texts: list[str] = []
        for item in handle.chat_items:
            if not isinstance(item, llm.ChatMessage) or item.role != "assistant":
                continue
            text = (item.text_content or "").strip()
            if not text:
                continue
            texts.append(text)
            self._record_turn(
                Speaker.AGENT,
                self._agent.persona.agent_id,
                text,
                item.interrupted,
                item.metrics.get("started_speaking_at", started),
                item.metrics.get("stopped_speaking_at", time.time()),
            )
        return _Spoken(" ".join(texts), handle.interrupted)

    async def _hear_interjection(self, spoken: _Spoken) -> None:
        """The candidate spoke over a line that is not the end of what we say."""
        turn = await self._rest_of_the_answer()
        if turn is None:
            return
        self._latency.cancel()
        if not spoken.text and not is_filler(turn.text):
            # They never heard us, so they were still answering
            for command in self._flow.extend_last_answer(turn.text):
                await self._execute_one(command)

    async def _wait_until_present(self) -> None:
        if self._present.is_set():
            return
        try:
            await asyncio.wait_for(self._present.wait(), self._rejoin_timeout_s)
        except TimeoutError:
            raise _CandidateLeftError from None

    # Records

    def _record_turn(
        self,
        speaker: Speaker,
        agent_id: str | None,
        text: str,
        interrupted: bool,
        started_at: float,
        ended_at: float,
    ) -> None:
        self._history.append(Turn(speaker.value, text))
        self._recorder.turn(
            TurnCreate(
                turn_id=new_id(),
                seq=self._seq,
                speaker=speaker,
                agent_id=agent_id,
                text=text,
                interrupted=interrupted,
                started_at=datetime.fromtimestamp(started_at, UTC),
                ended_at=datetime.fromtimestamp(max(started_at, ended_at), UTC),
            )
        )
        self._seq += 1

    def _record_event(self, type_: EventType, category: str, detail: str) -> None:
        self._recorder.event(
            EventCreate(
                event_id=new_id(),
                type=type_,
                category=category,
                detail=detail,
                at=utc_now(),
            )
        )


_SILENCE_ACTIONS = {
    Line.OFFER_REPEAT: "offer to repeat",
    Line.MOVE_ON: "move on",
    Line.PAUSE_CHECK: "check on pause",
}


def _silence_action(commands: Sequence[Command]) -> str:
    for command in commands:
        if isinstance(command, Say | Lead):
            return _SILENCE_ACTIONS.get(command.line, "end the interview")
    return "none"


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def _contains_start(spoken: str, question: str) -> bool:
    """Whether at least the first half of the question was audible."""
    words = _plain(question).split()
    return " ".join(words[: max(1, len(words) // 2)]) in _plain(spoken)


def new_id() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(UTC)


def create_flow(plan: LivePlan, clock: PausableClock) -> Orchestrator:
    return Orchestrator(plan, clock=clock, new_id=new_id)
