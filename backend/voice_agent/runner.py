"""Runs one interview: carries out the orchestrator's commands on the live session."""

import asyncio
import logging
import re
import time
from collections import deque
from collections.abc import AsyncIterable, AsyncIterator, Coroutine, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum, auto
from typing import Any, Protocol

from livekit.agents import NOT_GIVEN, AgentSession, llm
from livekit.agents.voice import SpeechHandle

from voice_agent.agents import (
    CandidateTurn,
    InterviewerAgent,
    describe_approved_info,
)
from voice_agent.contract import (
    Action,
    AnswerRecord,
    Category,
    Channel,
    ChatPayload,
    ChatRecord,
    CheckpointRecord,
    CompleteRecord,
    Decision,
    EndReason,
    ErrorRecord,
    EventRecord,
    EventType,
    LatencySummary,
    LivePlan,
    PlanAgent,
    QuestionRecord,
    RoomEventType,
    Speaker,
    TranscriptPhase,
    TurnRecord,
    WrittenQuestion,
)
from voice_agent.errors import describe_error
from voice_agent.guardrails import (
    Blocked,
    PreCheck,
    filter_speech,
    is_filler,
    is_sound,
    pre_check,
)
from voice_agent.ids import new_id, utc_now
from voice_agent.language import is_surely_not_english
from voice_agent.lines import Line, asks_to_end, leaves_for_misfit, says_yes
from voice_agent.orchestrator import (
    Ask,
    Command,
    End,
    HandOff,
    Lead,
    LogEvent,
    MakeProbe,
    Orchestrator,
    Question,
    SaveAnswer,
    Say,
    Speak,
    SpeakKind,
    WriteQuestion,
)
from voice_agent.recorder import Recorder
from voice_agent.screen import ScreenReader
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
# Before we say that the microphone is off
MUTED_REMINDER_S = 5.0
# "Typing" ends by itself when the page stops repeating it
TYPING_LIMIT_S = 10.0
# With a shared screen, people work before they talk
SHARING_FACTOR = 2
# Silence that is still allowed when the time is over
LAST_SILENCE_S = 15.0
TIMER_EVERY_S = 10.0
CHAT_PER_MINUTE = 20
# How often one process goes on after an unexpected error
MAX_RECOVERIES = 3
# In person. The computer of the next interviewer needs a moment to start playing
SPEAKER_DELAY_S = 0.2
# In person, the microphone still hears the other computers for a moment after a sentence
ECHO_TAIL_S = 0.4
HINT_WISH = "Yes, please give me a hint."


class Publisher(Protocol):
    """Tells the candidate's page what is going on."""

    async def speaker(self, agent: PlanAgent) -> None: ...

    async def ended(self, reason: EndReason) -> None: ...

    async def send(self, type_: RoomEventType, payload: dict[str, Any]) -> None: ...


class PausableClock:
    """Time that stops while the candidate is disconnected or has paused."""

    def __init__(self) -> None:
        self._stopped_for = 0.0
        self._paused_at = 0.0
        self._reasons: set[str] = set()

    def __call__(self) -> float:
        now = self._paused_at if self._reasons else time.monotonic()
        return now - self._stopped_for

    def pause(self, reason: str) -> None:
        if not self._reasons:
            self._paused_at = time.monotonic()
        self._reasons.add(reason)

    def resume(self, reason: str) -> None:
        if reason in self._reasons:
            self._reasons.remove(reason)
            if not self._reasons:
                self._stopped_for += time.monotonic() - self._paused_at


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
    RESUMED = auto()
    MUTED = auto()


class _CandidateLeftError(Exception):
    pass


class _StationLostError(Exception):
    """In person, a computer did not come back. The candidate cannot help it."""


class _PauseLimitError(Exception):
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
        saved: dict[str, Any] | None = None,
        is_in_person: bool = False,
    ) -> None:
        self._plan = plan
        self._is_in_person = is_in_person
        self._approved_info = describe_approved_info(plan)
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
        # In person: what the interview waits for
        self._missing: list[str] = []
        self._listen_again: asyncio.TimerHandle | None = None
        self._completed = False
        self._is_recovery = saved is not None
        self._checkpoints = 0

        # What the candidate does besides speaking
        self._muted_since: float | None = None
        self._typing_until = 0.0
        self._is_sharing = False
        self._chat_ids: set[str] = set()
        self._asked_ids: set[str] = set()
        self._chat_times: deque[float] = deque(maxlen=CHAT_PER_MINUTE)
        self._channel = Channel.VOICE
        self._running = asyncio.Event()
        self._running.set()
        self._pause_started_at = 0.0
        self._pause_used_s = 0.0
        self._was_resumed = False
        # Reads the shared screen, when that is set up
        self.screen: ScreenReader | None = None
        self._screen_text: str | None = None
        self._recording = "off"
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
        # AI-led: the main questions, by their brief
        self._written: dict[str, asyncio.Task[WrittenQuestion | None]] = {}
        self._background: set[asyncio.Task[Any]] = set()
        if saved is not None:
            self._seq = saved["seq"]
            self._pause_used_s = saved["pause_used_s"]
            # The backend keeps only a higher one than before
            self._checkpoints = saved.get("checkpoints", 0)
            self._last_asked_id = saved["last_asked_id"]
            if self._last_asked_id is not None:
                self._asked_ids.add(self._last_asked_id)
            self._history = [Turn(who, text) for who, text in saved["history"]]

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
        if not self._running.is_set():
            # What they say during a pause is private, so it is not written down
            return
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

    def on_chat(self, message_id: str, payload: ChatPayload) -> None:
        """A typed message. It is an answer like a spoken one."""
        if self._completed or self._flow.has_ended:
            return
        if message_id in self._chat_ids:
            # The page did not get the receipt, so it sent the message again
            self._send(RoomEventType.CHAT_SAVED, {"message_id": message_id})
            return
        now = time.monotonic()
        is_full = len(self._chat_times) == CHAT_PER_MINUTE
        if is_full and now - self._chat_times[0] < 60:
            warning = {"code": "chat_limit", "message_id": message_id}
            self._send(RoomEventType.WARNING, warning)
            return
        self._chat_times.append(now)
        self._chat_ids.add(message_id)
        self._typing_until = 0.0
        # The page knows for which question they wrote. The next one can be open already
        is_known = payload.question_id in self._asked_ids
        question_id = payload.question_id if is_known else self._last_asked_id
        self._recorder.add(
            ChatRecord(
                record_id=message_id,
                at=utc_now(),
                sender=Speaker.CANDIDATE,
                question_id=question_id,
                text=payload.text,
                is_code=payload.is_code,
            )
        )
        self._send(RoomEventType.CHAT_SAVED, {"message_id": message_id})
        self._history.append(Turn(Speaker.CANDIDATE.value, payload.text))
        self._read_screen()
        sent_at = time.time()
        self._turns.put_nowait(
            CandidateTurn(payload.text, sent_at, sent_at, Channel.CHAT, question_id)
        )

    def on_typing(self, is_typing: bool) -> None:
        self._typing_until = time.monotonic() + TYPING_LIMIT_S if is_typing else 0.0

    def on_microphone(self, is_on: bool) -> None:
        """From the track itself, so the page cannot be wrong about it."""
        if is_on == (self._muted_since is None):
            return
        self._muted_since = None if is_on else self._clock()
        if not self._running.is_set():
            # The page mutes them during a pause
            return
        self._record_event(EventType.CONTROL, "unmuted" if is_on else "muted")

    def on_sharing(self, is_sharing: bool) -> None:
        if is_sharing == self._is_sharing:
            return
        self._is_sharing = is_sharing
        if not is_sharing:
            self._screen_text = None
        name = "screen_share_started" if is_sharing else "screen_share_stopped"
        self._record_event(EventType.CONTROL, name)

    def on_screen_read(self, text: str, question_id: str | None) -> None:
        question = self._flow.current_question
        if question is not None and question.question_id == question_id:
            self._screen_text = text
        self._record_event(EventType.EVIDENCE, "screen", text, question_id=question_id)

    def _read_screen(self) -> None:
        question = self._flow.current_question
        if self.screen is not None and self._is_sharing and question is not None:
            self.screen.read(question.question_id, question.text)

    def on_pause(self, reason: str) -> None:
        """Stop the time and the conversation, until the page asks to go on."""
        if self._completed or self._flow.has_ended or not self._running.is_set():
            return
        left_s = self._pause_left_s
        if left_s < 1:
            self._send(RoomEventType.WARNING, {"code": "no_pause_left"})
            return
        self._running.clear()
        self._pause_started_at = time.monotonic()
        self._clock.pause("paused")
        self._latency.cancel()
        if self._speech is not None:
            self._speech.interrupt(force=True)
        self._record_event(EventType.CONTROL, "paused", reason)
        self._send(RoomEventType.PAUSED, {"reason": reason, "left_s": round(left_s)})

    def on_resume(self) -> None:
        if self._running.is_set():
            return
        self._pause_used_s += time.monotonic() - self._pause_started_at
        self._was_resumed = True
        self._clock.resume("paused")
        if self._session is not None:
            self._session.clear_user_turn()
        self._running.set()
        self._record_event(EventType.CONTROL, "resumed")
        self._send(RoomEventType.RESUMED, {"left_s": round(self._pause_left_s)})

    @property
    def is_sharing(self) -> bool:
        return self._is_sharing

    @property
    def _pause_left_s(self) -> float:
        used = self._pause_used_s
        if not self._running.is_set():
            used += time.monotonic() - self._pause_started_at
        return max(0.0, self._plan.settings.max_pause_s - used)

    def on_recording(self, state: str) -> bool:
        """Whether this is news."""
        changed, self._recording = state != self._recording, state
        return changed

    def on_ready(self) -> None:
        """The page joined or was loaded again, so it needs the whole state."""
        question = self._flow.current_question
        agent = self._flow.current_agent
        was_asked = question is not None and question.question_id == self._last_asked_id
        self._send(
            RoomEventType.STATE,
            {
                "phase": "closing" if self._flow.is_closing else "question",
                "agent_id": agent.agent_id,
                "display_name": agent.display_name,
                "role_type": agent.role_type.value,
                "question": _describe(question) if question and was_asked else None,
                "is_recording": self._recording == "active",
                **self._describe_time(),
            },
        )

    def _describe_time(self) -> dict[str, Any]:
        return {
            "time_left_s": round(self._flow.time_left_s),
            "is_paused": not self._running.is_set(),
            "pause_left_s": round(self._pause_left_s),
        }

    async def _keep_page_informed(self) -> None:
        while True:
            await self._publisher.send(RoomEventType.TIMER, self._describe_time())
            await asyncio.sleep(TIMER_EVERY_S)

    def _send(self, type_: RoomEventType, payload: dict[str, Any]) -> None:
        self._run_in_background(self._publisher.send(type_, payload))

    def on_error(
        self, exc: BaseException, component: str, operation: str, *, is_recovered: bool
    ) -> None:
        self._recorder.add(
            describe_error(
                exc,
                component=component,
                operation=operation,
                is_recovered=is_recovered,
                agent_id=self._flow.current_agent.agent_id,
                question_id=self._last_asked_id,
            )
        )

    def on_words(self, text: str) -> None:
        self._last_words_at = time.monotonic()
        if text != self._heard_text:
            self._heard_text = text
            self._new_words_at = self._last_words_at

    def on_candidate_sound(self, is_audible: bool) -> None:
        if (
            is_audible
            and self._is_in_person
            and (self._speech is not None or self._listen_again is not None)
        ):
            # Our own voice from the other computers
            return
        self._sound_since = time.monotonic() if is_audible else None

    def on_turn_started(self) -> None:
        self._is_turn_open = True
        self._turn_closed_at = None
        self._last_words_at = time.monotonic()
        self._caller.keep_connected()
        self._read_screen()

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
            self._clock.pause("away")
            if not self._end_requested.is_set():
                self._record_event(EventType.SYSTEM, "candidate_disconnected", "")

    def on_candidate_joined(self) -> None:
        if not self._present.is_set() and not self._completed:
            self._present.set()
            self._clock.resume("away")
            self._rejoined = True
            self._record_event(EventType.SYSTEM, "candidate_rejoined", "")

    def on_stations(self, missing: Sequence[str]) -> None:
        """In person: wait while a computer or the microphone is missing.

        This is not the candidate's pause, so it takes nothing from their pause time.
        """
        if self._completed:
            return
        before, self._missing = self._missing, list(missing)
        # A lost microphone alone has its own event, when another one takes over
        were_lost = [name for name in before if name != "microphone"]
        are_lost = [name for name in missing if name != "microphone"]
        if new := [name for name in are_lost if name not in were_lost]:
            self._record_event(EventType.SYSTEM, "station_disconnected", ", ".join(new))
        elif were_lost and not are_lost:
            self._record_event(EventType.SYSTEM, "station_back")
        if missing and self._present.is_set():
            self._present.clear()
            self._clock.pause("away")
            self._latency.cancel()
            if self._speech is not None:
                self._speech.interrupt(force=True)
        elif not missing and not self._present.is_set():
            self._present.set()
            self._clock.resume("away")
            self._rejoined = True

    def on_microphone_moved(self, role: str) -> None:
        # The new computer publishes its microphone a moment later. That ends the wait
        # of `on_stations`, and the open question is asked again
        self._sound_since = None
        self._is_turn_open = False
        self._drop_early_call("microphone_moved")
        self._record_event(EventType.CONTROL, "microphone_moved", role)

    @property
    def is_quiet(self) -> bool:
        """Nobody speaks, and no answer is waiting for a reaction."""
        return (
            self._speech is None
            and not self._is_executing
            and self._undecided is None
            and self._turns.empty()
            and not self._is_candidate_talking()
        )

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
        problems = 0
        try:
            await self._show_speaker(self._flow.current_agent)
            self._run_in_background(self._keep_voices_open())
            commands = (
                self._flow.on_recovered() if self._is_recovery else self._flow.start()
            )
            self._run_in_background(self._keep_page_informed())
            self._caller.warm_up(self._turn_input("Hello."))
            while True:
                try:
                    await self._talk(commands)
                    return
                except (_CandidateLeftError, _StationLostError, _PauseLimitError):
                    raise
                except Exception as exc:
                    problems += 1
                    logger.exception("The conversation failed")
                    can_go_on = problems <= MAX_RECOVERIES and not self._flow.has_ended
                    self.on_error(exc, "agent", "conversation", is_recovered=can_go_on)
                    if not can_go_on:
                        await self.stop(EndReason.ERROR)
                        return
                    await asyncio.sleep(problems)
                    commands = await self._recover()
        except _CandidateLeftError:
            await self.stop(EndReason.CANDIDATE_LEFT)
        except _StationLostError as exc:
            self.on_error(exc, "room", "station", is_recovered=False)
            await self.stop(EndReason.ERROR)
        except _PauseLimitError:
            await self.stop(EndReason.PAUSE_LIMIT)
        except Exception as exc:
            logger.exception("The interview failed")
            self.on_error(exc, "agent", "interview", is_recovered=False)
            await self.stop(EndReason.ERROR)
        finally:
            for task in [
                *self._background,
                *self._probes.values(),
                *self._written.values(),
            ]:
                task.cancel()

    async def _talk(self, commands: Sequence[Command]) -> None:
        await self._execute(commands)
        while not self._flow.has_ended:
            if self._end_requested.is_set():
                commands = await self._farewell()
            else:
                commands = await self._next_commands()
            await self._execute(commands)

    async def _recover(self) -> list[Command]:
        """Leave nothing half done, and ask the open question again."""
        self._call = self._early_call = None
        self._lead = ""
        self._is_executing = False
        self._unheard = None
        self._undecided = None
        commands = self._flow.on_recovered()
        agent_id = self._flow.current_agent.agent_id
        if self._agent is not None and self._agent.persona.agent_id != agent_id:
            await self._hand_off(agent_id)
        return commands

    @property
    def is_completed(self) -> bool:
        return self._completed

    def abandon(self) -> None:
        """Say and save nothing more, because another process goes on from here."""
        self._completed = True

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
        if self._completed:
            return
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
        if event is _Signal.REJOINED or event is _Signal.RESUMED:
            # Both say the whole question again
            self._unheard = None
            if event is _Signal.REJOINED and not self._is_in_person:
                return self._flow.on_rejoin()
            return self._flow.on_resumed()
        if event is _Signal.MUTED:
            self._timeline.mark("muted_reminder")
            return self._flow.on_muted()
        assert isinstance(event, CandidateTurn)
        question = self._flow.current_question
        if (
            event.question_id is not None
            and question is not None
            and event.question_id != question.question_id
        ):
            # Written for an earlier question, so it does not answer this one
            return self._flow.extend_last_answer(event.text, event.question_id)
        self._channel = event.channel
        if self._unheard is not None:
            if not asks_to_end(event.text):
                await self._ask_unheard(self._unheard, event.text)
                return []
            # They need not hear the question first
            self._unheard = None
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
        quiet_since = checked_at = busy_at = self._clock()
        busy_s = 0.0
        words_at = self._new_words_at
        unclear_s = 0.0
        while not self._is_cut_short:
            try:
                return await asyncio.wait_for(self._turns.get(), POLL_S)
            except TimeoutError:
                pass
            if self._is_cut_short:
                break
            await self._wait_until_running()
            if self._is_cut_short:
                break
            if self._was_resumed:
                self._was_resumed = self._rejoined = False
                return _Signal.RESUMED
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
                quiet_since = busy_at = now
                busy_s = 0.0
                continue
            quiet_s = now - quiet_since
            if self._flow.is_out_of_time and quiet_s >= LAST_SILENCE_S:
                return _Signal.SILENCE
            if self._muted_since is not None or self._is_typing():
                # They cannot be heard, or they are working. That is not silence
                since = max(quiet_since, self._muted_since or now)
                if (
                    self._flow.allows_muted_prompt
                    and self._muted_since is not None
                    and not self._is_typing()
                    and now - since >= MUTED_REMINDER_S
                ):
                    return _Signal.MUTED
                busy_s += now - busy_at
            busy_at = now
            limit_s = self._flow.silence_timeout() * (
                SHARING_FACTOR if self._is_sharing else 1
            )
            if quiet_s - busy_s >= limit_s:
                self._timeline.mark(
                    "silence",
                    waited_s=round(quiet_s - busy_s, 1),
                    limit_s=limit_s,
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
                decision = fallback_decision(self._model_reply(text), self._plan.agents)
                self._record_turn_failure(timed_out)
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
        if self._model_reply(text) != text:
            return None
        match = self._local_match(text)
        if match is not None:
            return simple_decision(match.category, match.addressed_agent_id)
        if self._flow.needs_no_decision(text):
            return simple_decision()
        if is_surely_not_english(text):
            return simple_decision(Category.OTHER_LANGUAGE)
        return None

    def _model_reply(self, text: str) -> str:
        """After we offered a hint, a plain "yes" says nothing to the model."""
        wants_hint = self._flow.was_offered_hint and says_yes(text)
        return HINT_WISH if wants_hint else text

    def _local_match(self, text: str) -> PreCheck | None:
        if len(text.split()) > LOCAL_CHECK_MAX_WORDS:
            return None
        match = pre_check(text, self._plan.agents)
        if (
            match is not None
            and match.category is Category.ANSWER_REQUEST
            and self._flow.allows_hint
        ):
            # Only the model can write a hint
            return None
        if (
            match is not None
            and match.category is Category.DISTRESS
            and leaves_for_misfit(text)
        ):
            # Not a pause: they want to stop, because the job is not for them
            return None
        return match

    def _needs_model(self, text: str) -> bool:
        return not is_filler(text) and self._decide_locally(text) is None

    def _take_early_call(self, text: str) -> TurnCall | None:
        call = self._early_call
        if call is None:
            return None
        question = self._flow.current_question
        if _plain(call.data.reply) != _plain(
            self._model_reply(text)
        ) or call.data.question != (question.text if question else None):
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
            reply=self._model_reply(reply),
            question=question.text if question else None,
            skill=question.skill if question else None,
            next_question=self._next_question(reply),
            follow_ups_used=self._flow.follow_ups_used,
            allows_follow_up=self._flow.allows_follow_up,
            allows_hint=self._flow.allows_hint,
            is_closing=self._flow.is_closing,
            approved_info=self._approved_info,
            is_practical=question is not None and question.is_practical,
            is_sharing=self._is_sharing,
            shared_screen=self._screen_text,
            agents=self._plan.agents,
            asking_agent_id=self._flow.current_agent.agent_id,
            instructions=self._agents[self._flow.current_agent.agent_id].persona_text,
            recent_turns=self._recent_turns(),
            follow_up_agent_ids=self._flow.follow_up_agent_ids,
        )

    def _next_question(self, reply: str) -> str | None:
        """What comes after a finished answer, when it is known already."""
        brief = self._flow.next_brief
        if brief is None:
            return self._flow.next_planned_question(reply)
        task = self._written.get(brief)
        if task is None or not task.done() or task.cancelled():
            return None
        written = task.result()
        return written.question if written else None

    def _recent_turns(self) -> list[Turn]:
        """Up to what the agent said last. After that comes the reply itself."""
        end = len(self._history)
        while end and self._history[end - 1].speaker != Speaker.AGENT:
            end -= 1
        return self._history[max(0, end - RECENT_TURNS) : end]

    # Commands

    async def _execute(self, commands: Sequence[Command]) -> None:
        is_nested, self._is_executing = self._is_executing, True
        for command in commands:
            if isinstance(command, WriteQuestion):
                # While the lines before it are spoken, such as the greeting
                self._start_writing(command.brief)
        try:
            await self._execute_all(commands)
        finally:
            self._is_executing = is_nested
            if not is_nested:
                self._call = None
        if not is_nested and commands:
            self._checkpoint()
        self._prepare_probe()

    async def _execute_all(self, commands: Sequence[Command]) -> None:
        is_saved = False
        for position, command in enumerate(commands):
            if not is_saved and isinstance(command, _SPEAKING):
                # Before we speak, because that takes long and can break off
                is_saved = True
                self._checkpoint()
            spoken = await self._execute_one(command)
            has_more_speech = any(
                isinstance(later, _SPEAKING) for later in commands[position + 1 :]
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
        if self._is_cut_short and isinstance(command, _SPEAKING):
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
                self._asked_ids.add(question.question_id)
                self._screen_text = None
                self._timeline.mark("ask", source=question.origin.value)
                self._recorder.add(
                    QuestionRecord(
                        record_id=question.question_id,
                        at=utc_now(),
                        position=question.position,
                        round_id=question.round_id,
                        agent_id=question.agent_id,
                        plan_item_id=question.plan_item_id,
                        parent_question_id=question.parent_question_id,
                        origin=question.origin,
                        text=question.text,
                        skill=question.skill,
                        context_ref=question.context_ref,
                    )
                )
                self._send(RoomEventType.QUESTION_STARTED, _describe(question))
                if question.is_practical:
                    self._post_in_chat(question)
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
            case WriteQuestion(brief):
                written = await self._unless_ending(self._written_question(brief))
                if not self._is_cut_short:
                    commands = self._flow.on_question_written(
                        written.question if written else None,
                        written.skill if written else "",
                    )
                    await self._execute(commands)
            case SaveAnswer(question_id, text, status):
                self._recorder.add(
                    AnswerRecord(
                        record_id=new_id(),
                        at=utc_now(),
                        question_id=question_id,
                        text=text,
                        status=status,
                        channel=self._channel,
                    )
                )
                self._send(
                    RoomEventType.QUESTION_COMPLETED,
                    {"question_id": question_id, "status": status.value},
                )
            case LogEvent(type_, category, detail):
                self._record_event(type_, category, detail)
            case End():
                await self._complete(command)
        return None

    def _checkpoint(self) -> None:
        """Save where we are. Another process can go on from here after a crash."""
        if self._completed or self._flow.has_ended:
            return
        self._checkpoints += 1
        self._recorder.add(
            CheckpointRecord(
                record_id=new_id(),
                at=utc_now(),
                sequence=self._checkpoints,
                state={
                    "flow": self._flow.snapshot(),
                    "runner": {
                        "seq": self._seq,
                        "pause_used_s": self._pause_used_s,
                        "last_asked_id": self._last_asked_id,
                        "history": [
                            [turn.speaker, turn.text]
                            for turn in self._history[-RECENT_TURNS:]
                        ],
                    },
                },
            )
        )

    def _post_in_chat(self, question: Question) -> None:
        """A practical question can be read again and answered in writing."""
        message_id = new_id()
        self._recorder.add(
            ChatRecord(
                record_id=message_id,
                at=utc_now(),
                sender=Speaker.AGENT,
                agent_id=question.agent_id,
                question_id=question.question_id,
                text=question.text,
            )
        )
        self._send(
            RoomEventType.CHAT_MESSAGE,
            {
                "message_id": message_id,
                "agent_id": question.agent_id,
                "question_id": question.question_id,
                "text": question.text,
                "is_code": False,
            },
        )

    def _record_turn_failure(self, timed_out: bool) -> None:
        self._recorder.add(
            ErrorRecord(
                record_id=new_id(),
                at=utc_now(),
                component="llm",
                operation="turn",
                error_type="Timeout" if timed_out else "TurnCallFailed",
                question_id=self._last_asked_id,
                is_recovered=True,
            )
        )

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
        await self._show_speaker(agent.persona)

    async def _show_speaker(self, agent: PlanAgent) -> None:
        await self._publisher.speaker(agent)
        if self._is_in_person:
            await asyncio.sleep(SPEAKER_DELAY_S)

    async def _complete(self, end: End) -> None:
        if self._completed:
            return
        self._completed = True
        summary = self._latency.summary()
        self._recorder.add(
            CompleteRecord(
                record_id=new_id(),
                at=utc_now(),
                status=end.status,
                end_reason=end.reason,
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

    async def _ask_aloud(
        self, question: Question, *, by_model: bool = False
    ) -> _Spoken:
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
        """Write what comes next during the answer, so that nobody waits for it."""
        brief = self._flow.next_brief
        if brief is not None:
            self._start_writing(brief)
        topic = self._flow.next_probe_topic
        if topic is not None and topic not in self._probes:
            self._probes[topic] = asyncio.create_task(self._caller.write_probe(topic))

    def _start_writing(self, brief: str) -> asyncio.Task[WrittenQuestion | None]:
        task = self._written.get(brief)
        if task is None:
            task = asyncio.create_task(self._caller.write_question(brief))
            self._written[brief] = task
        return task

    async def _written_question(self, brief: str) -> WrittenQuestion | None:
        return await asyncio.shield(self._start_writing(brief))

    async def _probe(self, topic: str) -> str | None:
        task = self._probes.get(topic)
        if task is None:
            return await self._caller.write_probe(topic)
        return await asyncio.shield(task)

    async def _can_speak(self) -> bool:
        if self._end_requested.is_set():
            # They may have closed the page after pressing End
            return self._flow.has_ended and self._present.is_set()
        await self._wait_until_running()
        return not self._end_requested.is_set()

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
                f"{lead}{text}".strip() if is_fixed else _with_lead(lead, text),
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
        if self._is_in_person:
            self._ignore_echo()
        assert self._agent is not None
        self._agent.voice_was_used()
        if not handle.interrupted:
            # Whatever we said, it was said after they came back
            self._was_resumed = False
            if self._is_in_person:
                self._rejoined = False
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

    def _ignore_echo(self) -> None:
        """During a sentence LiveKit gives silence to Flux. This adds a short tail."""
        assert self._session is not None
        audio = self._session.input
        if self._listen_again is not None:
            self._listen_again.cancel()

        def listen_again() -> None:
            self._listen_again = None
            audio.set_audio_enabled(True)

        audio.set_audio_enabled(False)
        loop = asyncio.get_running_loop()
        self._listen_again = loop.call_later(ECHO_TAIL_S, listen_again)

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
        if self._is_in_person:
            await self._wait_for_stations()
            return
        try:
            await asyncio.wait_for(self._present.wait(), self._rejoin_timeout_s)
        except TimeoutError:
            raise _CandidateLeftError from None

    async def _wait_for_stations(self) -> None:
        """The candidate is still in the room, so they can end the interview meanwhile."""
        deadline = time.monotonic() + self._rejoin_timeout_s
        while not self._present.is_set() and not self._end_requested.is_set():
            if time.monotonic() > deadline:
                raise _StationLostError(", ".join(self._missing))
            try:
                await asyncio.wait_for(self._present.wait(), POLL_S)
            except TimeoutError:
                continue

    async def _wait_until_running(self) -> None:
        await self._wait_until_present()
        while not self._running.is_set() and not self._end_requested.is_set():
            if self._pause_left_s <= 0:
                raise _PauseLimitError
            try:
                await asyncio.wait_for(self._running.wait(), POLL_S)
            except TimeoutError:
                await self._wait_until_present()

    def _is_typing(self) -> bool:
        return time.monotonic() < self._typing_until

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
        self._recorder.add(
            TurnRecord(
                record_id=new_id(),
                at=utc_now(),
                seq=self._seq,
                speaker=speaker,
                agent_id=agent_id,
                question_id=self._last_asked_id,
                text=text,
                interrupted=interrupted,
                started_at=datetime.fromtimestamp(started_at, UTC),
                ended_at=datetime.fromtimestamp(max(started_at, ended_at), UTC),
                round_id=self._flow.current_round_id,
                phase=TranscriptPhase.INTERVIEW,
            )
        )
        self._seq += 1

    def _record_event(
        self,
        type_: EventType,
        category: str,
        detail: str = "",
        *,
        question_id: str | None = None,
    ) -> None:
        self._recorder.add(
            EventRecord(
                record_id=new_id(),
                at=utc_now(),
                type=type_,
                category=category,
                detail=detail,
                question_id=question_id or self._last_asked_id,
            )
        )


_SPEAKING = (Say, Lead, Ask, Speak, HandOff, MakeProbe, WriteQuestion)


def _describe(question: Question) -> dict[str, Any]:
    """For the page. A total is left out, because follow-ups change it."""
    return {
        "question_id": question.question_id,
        "number": question.position + 1,
        "agent_id": question.agent_id,
        "text": question.text,
        "is_practical": question.is_practical,
    }


async def _with_lead(lead: str, text: AsyncIterable[str]) -> AsyncIterator[str]:
    if lead:
        yield lead
    async for part in text:
        yield part


_SILENCE_ACTIONS = {
    Line.TAKE_TIME: "encourage",
    Line.OFFER_REPEAT: "offer to repeat",
    Line.OFFER_TIME: "offer more time",
    Line.OFFER_HINT: "offer a hint",
    Line.OFFER_SKIP: "offer to skip",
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
