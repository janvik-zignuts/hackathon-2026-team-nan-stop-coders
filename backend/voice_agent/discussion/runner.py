"""Runs a group discussion: carries out the floor manager's moves on the live session."""

import asyncio
import contextlib
import logging
import random
import re
import time
from collections import deque
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from livekit.agents import NOT_GIVEN, Agent, AgentSession, StopResponse, llm
from livekit.agents.voice import SpeechHandle

from voice_agent.agents import CandidateTurn, Pauses
from voice_agent.contract import (
    Category,
    Channel,
    ChatPayload,
    ChatRecord,
    CheckpointRecord,
    CompleteRecord,
    CompletionStatus,
    EndReason,
    EventRecord,
    EventType,
    LivePlan,
    RoomEventType,
    Speaker,
    TranscriptPhase,
    TurnRecord,
)
from voice_agent.discussion.floor import (
    CutIn,
    Finish,
    FloorManager,
    Listen,
    Phase,
    Speak,
)
from voice_agent.discussion.ledger import Ledger, NotesModel, TurnNotes
from voice_agent.discussion.lines import GdLine
from voice_agent.discussion.memory import CANDIDATE, DiscussionMemory, SpokenTurn
from voice_agent.discussion.utterance import Heard, TextModel, Utterance, Writer
from voice_agent.discussion.voices import Voices
from voice_agent.errors import describe_error
from voice_agent.guardrails import Blocked, is_filler, pre_check
from voice_agent.ids import new_id, utc_now
from voice_agent.recorder import Recorder
from voice_agent.runner import LatencyMeter, PausableClock
from voice_agent.timeline import Timeline

logger = logging.getLogger(__name__)

POLL_S = 0.05
# Between two AI turns, counted from the end of the first one
GAP_S = (0.15, 0.55)
# Flux reports words all the time while someone speaks. Without any for this long, a
# turn it has not ended is noise
OPEN_TURN_LIMIT_S = 10.0
TURN_DELIVERY_S = 0.5
# After a shorter silence, the candidate is still holding the same speech
SAME_SPEECH_S = 4.0
# Sound without words does not hold the discussion longer than this
NOISE_LIMIT_S = 6.0
# Such words in a longer turn are part of an argument, so the ledger judges them
LOCAL_CHECK_MAX_WORDS = 25
# The candidate spoke over an AI that had only just begun
STARTED_TOGETHER_S = 1.5
WARM_UP_EVERY_S = 5.0
TIMER_EVERY_S = 10.0
TYPING_LIMIT_S = 10.0
CHAT_PER_MINUTE = 20
MAX_RECOVERIES = 3
MAX_VOICE_FAILURES = 3
LAST_NOTES_S = 3.0
# A turn that is said again after a "hmm" needs at least this much left
MIN_REST_WORDS = 4


class DiscussionPublisher(Protocol):
    """Tells the candidate's page what is going on."""

    async def participant(
        self, participant_id: str, name: str, *, is_moderator: bool
    ) -> None: ...

    async def stage(self, stage: str, *, phase: str = "", topic: str = "") -> None: ...

    async def ended(self, reason: EndReason) -> None: ...

    async def send(self, type_: RoomEventType, payload: dict[str, Any]) -> None: ...


_PHASES = {
    Phase.OPENING: TranscriptPhase.GD_OPENING,
    Phase.OPENING_STATEMENTS: TranscriptPhase.GD_OPENING,
    Phase.DISCUSSION: TranscriptPhase.GD_DISCUSSION,
    Phase.CONCLUSION: TranscriptPhase.GD_CONCLUSION,
    # The last goodbye
    Phase.ENDED: TranscriptPhase.GD_CONCLUSION,
}


class DiscussionAgent(Agent):
    """All AI participants in one. It never replies by itself and has no voice."""

    def __init__(self, on_turn: Callable[[CandidateTurn], None]) -> None:
        super().__init__(instructions="", id="group-discussion")
        self._on_turn = on_turn

    async def on_user_turn_completed(
        self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage
    ) -> None:
        text = (new_message.text_content or "").strip()
        if text:
            now = time.time()
            started_at = new_message.metrics.get("started_speaking_at", now)
            ended_at = new_message.metrics.get("stopped_speaking_at", now)
            words_s = getattr(self.session.stt, "last_words_s", None)
            if words_s is not None:
                # LiveKit counts from the first sound, which can be noise long before
                started_at = max(started_at, ended_at - words_s)
            self._on_turn(
                CandidateTurn(
                    text,
                    started_at=started_at,
                    ended_at=ended_at,
                    pauses=getattr(self.session.stt, "last_pauses", None),
                )
            )
        # The runner replies
        raise StopResponse


class _CandidateLeftError(Exception):
    pass


class _PauseLimitError(Exception):
    pass


class _VoiceGoneError(Exception):
    """Nobody can be heard any more."""


@dataclass(frozen=True)
class _Played:
    text: str
    seconds: float
    started_at: float
    # `candidate`, an AI participant, or `control` for a pause and the end
    stopped_by: str | None
    record_id: str | None = None


CONTROL = "control"


class DiscussionRunner:
    def __init__(
        self,
        *,
        plan: LivePlan,
        clock: PausableClock,
        text_model: TextModel,
        notes_model: NotesModel,
        voices: Voices | None,
        recorder: Recorder,
        publisher: DiscussionPublisher,
        utterance_timeout_s: float,
        rejoin_timeout_s: float,
        timeline: Timeline | None = None,
        saved: dict[str, Any] | None = None,
        rng: random.Random | None = None,
    ) -> None:
        round_ = plan.discussion
        if round_ is None:
            raise ValueError("The plan has no group discussion.")
        self._plan = plan
        self._round = round_
        self._clock = clock
        self._voices = voices
        self._recorder = recorder
        self._publisher = publisher
        self._rejoin_timeout_s = rejoin_timeout_s
        self._timeline = timeline or Timeline()
        self._rng = rng or random.Random()
        self._has_interview = plan.interview_part() is not None

        self.memory = DiscussionMemory(round_, plan.candidate.first_name)
        self.floor = FloorManager(
            round_,
            self.memory,
            clock=clock,
            rng=self._rng,
            has_interview_next=self._has_interview,
        )
        self._writer = Writer(
            round_,
            self.memory,
            text_model,
            timeout_s=utterance_timeout_s,
            voices=voices,
            fallback=self.floor.fallback_text,
            time_left_s=lambda: self.floor.time_left_s,
            on_blocked=self._on_blocked,
            on_failure=lambda exc: self.on_error(
                exc, "llm", "discussion_turn", is_recovered=True
            ),
            timeline=self._timeline,
        )
        self._ledger = Ledger(round_, self.memory, notes_model, on_notes=self._on_notes)

        self._session: AgentSession[None] | None = None
        self._turns: asyncio.Queue[CandidateTurn] = asyncio.Queue()
        self._seq = 0
        self._checkpoints = 0
        self._latency = LatencyMeter()
        self._completed = False

        # The candidate's speech
        self._is_turn_open = False
        self._turn_closed_at: float | None = None
        self._last_words_at = 0.0
        self._sound_since: float | None = None
        self._talking_since: float | None = None
        self._heard_text = ""
        # Whom the candidate talked over, when both had just begun
        self._cut_off_id: str | None = None
        self._typing_until = 0.0
        self._chat_ids: set[str] = set()
        self._chat_times: deque[float] = deque(maxlen=CHAT_PER_MINUTE)

        # Our speech
        self._speech: SpeechHandle | None = None
        # A line that comes in on the candidate is said to its end
        self._is_coming_in = False
        self._audible = asyncio.Event()
        self._prepared: Utterance | None = None
        # An AI that took the floor from another one
        self._cut_in: Speak | None = None
        self._ai_ended_at: float | None = None
        self._voice_failures = 0

        # The call
        self._present = asyncio.Event()
        self._present.set()
        self._running = asyncio.Event()
        self._running.set()
        self._came_back = False
        self._pause_started_at = 0.0
        self._pause_used_s = 0.0
        self._end_requested = asyncio.Event()
        self._is_leaving = False
        self._recording = "off"
        # Something happened that a waiting floor has to know
        self._changed = asyncio.Event()
        self._background: set[asyncio.Task[Any]] = set()
        if saved is not None:
            self._seq = int(saved["seq"])
            self._checkpoints = int(saved["checkpoints"])
            self._pause_used_s = float(saved["pause_used_s"])
            self.memory.restore(saved["memory"])
            self.floor.restore(saved["floor"])

    def attach(self, session: AgentSession[None]) -> DiscussionAgent:
        """Connect the live session. Returns the agent it has to start with."""
        self._session = session
        return DiscussionAgent(self.on_candidate_turn)

    def carry_over(self) -> dict[str, Any]:
        """What the interview after it goes on with, as if it were its own past."""
        return {
            "seq": self._seq,
            "pause_used_s": self._pause_used_s,
            "last_asked_id": None,
            "history": [],
            "checkpoints": self._checkpoints,
        }

    # What happens in the room. These never block

    def on_candidate_turn(self, turn: CandidateTurn) -> None:
        if not self._running.is_set() or self._completed:
            # What they say during a pause is private, so it is not written down
            return
        self._latency.turn_ended()
        self._is_turn_open = False
        self._last_words_at = time.monotonic()
        self._timeline.mark(
            "turn", ended_at=turn.ended_at, words=len(turn.text.split())
        )
        self._turns.put_nowait(turn)

    def on_turn_started(self) -> None:
        """Flux heard a word, so whoever speaks stops for the candidate."""
        now = time.monotonic()
        if self._talking_since is None or now - self._last_words_at > SAME_SPEECH_S:
            self._talking_since = now
        self._is_turn_open = True
        self._turn_closed_at = None
        self._last_words_at = now
        self._heard_text = ""
        speech = self._speech
        if speech is not None and not self._is_coming_in and not speech.done():
            self._timeline.mark("gd_stopped", by=CANDIDATE)
            self._unprotect(speech)
            speech.interrupt(force=True)

    def on_turn_ended(self) -> None:
        # LiveKit delivers the turn a moment later, but it would drop one that ends while
        # a protected line is being said
        self._turn_closed_at = time.monotonic()
        if self._speech is not None:
            self._unprotect(self._speech)

    def _unprotect(self, speech: SpeechHandle) -> None:
        # Not possible any more once it was interrupted
        with contextlib.suppress(RuntimeError):
            speech.allow_interruptions = True

    def on_early_end(self, text: str) -> None:
        """The candidate has probably finished, so an answer can be prepared."""
        if (
            self._completed
            or self._is_leaving
            or is_filler(text)
            or _check(text) is not None
        ):
            return
        move = self.floor.look_ahead_of_candidate(text)
        if move is not None:
            self._prepare(move, Heard(CANDIDATE, text), for_text=text)

    def on_turn_resumed(self) -> None:
        if self._prepared is not None and self._prepared.for_text is not None:
            self._drop_prepared("resumed")

    def on_words(self, text: str) -> None:
        self._last_words_at = time.monotonic()
        self._heard_text = text

    def on_candidate_sound(self, is_audible: bool) -> None:
        self._sound_since = time.monotonic() if is_audible else None

    def on_agent_speaking(self) -> None:
        if self._ai_ended_at is not None:
            gap_ms = round((time.monotonic() - self._ai_ended_at) * 1000)
            self._timeline.mark("gd_gap", gap_ms=gap_ms)
            self._ai_ended_at = None
        self._latency.agent_is_audible()
        self._audible.set()

    def on_microphone(self, is_on: bool, *, has_microphone: bool = True) -> None:
        """From the track itself, so the page cannot be wrong about it."""
        was_muted = self.floor.is_candidate_muted
        self.floor.on_microphone(is_on, has_microphone=has_microphone)
        if is_on != was_muted:
            # Nothing new
            return
        self._changed.set()
        if self._running.is_set():
            self._record_event(EventType.CONTROL, "unmuted" if is_on else "muted")

    def on_speaking_while_muted(self) -> None:
        """The page noticed it. It sends no sound, only that there is some."""
        if self._running.is_set() and self.floor.on_talking_while_muted():
            self._changed.set()

    def on_typing(self, is_typing: bool) -> None:
        self._typing_until = time.monotonic() + TYPING_LIMIT_S if is_typing else 0.0

    def on_chat(self, message_id: str, payload: ChatPayload) -> None:
        """Whoever cannot speak can still take part."""
        if self._completed or self.floor.has_ended:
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
        self._recorder.add(
            ChatRecord(
                record_id=message_id,
                at=utc_now(),
                sender=Speaker.CANDIDATE,
                text=payload.text,
                is_code=payload.is_code,
            )
        )
        self._send(RoomEventType.CHAT_SAVED, {"message_id": message_id})
        sent_at = time.time()
        self._turns.put_nowait(
            CandidateTurn(
                payload.text, sent_at, sent_at, Channel.CHAT, record_id=message_id
            )
        )

    def on_sharing(self, is_sharing: bool) -> None:
        """Nobody looks at a screen in a discussion."""

    @property
    def is_sharing(self) -> bool:
        return False

    @property
    def is_completed(self) -> bool:
        return self._completed

    def on_recording(self, state: str) -> bool:
        """Whether this is news."""
        changed, self._recording = state != self._recording, state
        return changed

    def on_pause(self, reason: str) -> None:
        """Stop the time and the conversation, until the page asks to go on."""
        if self._completed or not self._running.is_set():
            return
        left_s = self._pause_left_s
        if left_s < 1:
            self._send(RoomEventType.WARNING, {"code": "no_pause_left"})
            return
        self._running.clear()
        self._pause_started_at = time.monotonic()
        self._clock.pause("paused")
        self._latency.cancel()
        self._stop_speech()
        self._record_event(EventType.CONTROL, "paused", reason)
        self._send(RoomEventType.PAUSED, {"reason": reason, "left_s": round(left_s)})

    def on_resume(self) -> None:
        if self._running.is_set():
            return
        self._pause_used_s += time.monotonic() - self._pause_started_at
        self._clock.resume("paused")
        self._came_back = True
        self._forget_open_turn()
        if self._session is not None:
            self._session.clear_user_turn()
        self._running.set()
        self._record_event(EventType.CONTROL, "resumed")
        self._send(RoomEventType.RESUMED, {"left_s": round(self._pause_left_s)})

    @property
    def _pause_left_s(self) -> float:
        used = self._pause_used_s
        if not self._running.is_set():
            used += time.monotonic() - self._pause_started_at
        return max(0.0, self._plan.settings.max_pause_s - used)

    def on_candidate_left(self) -> None:
        if self._present.is_set() and not self._completed:
            self._present.clear()
            self._clock.pause("away")
            self._stop_speech()
            if not self._end_requested.is_set():
                self._record_event(EventType.SYSTEM, "candidate_disconnected")

    def on_candidate_joined(self) -> None:
        if not self._present.is_set() and not self._completed:
            self._forget_open_turn()
            self._present.set()
            self._clock.resume("away")
            self._came_back = True
            self._record_event(EventType.SYSTEM, "candidate_rejoined")

    def on_end_requested(self) -> None:
        """The candidate pressed End, which ends the whole call."""
        if self._completed or self._end_requested.is_set():
            return
        self._end_requested.set()
        self._changed.set()
        self._latency.cancel()
        self._record_event(EventType.SYSTEM, "end_requested")
        self._stop_speech()

    def on_ready(self) -> None:
        """The page joined or was loaded again, so it needs the whole state."""
        self._send(
            RoomEventType.STATE,
            {
                "phase": "discussion",
                "question": None,
                "is_recording": self._recording == "active",
                **self._describe_time(),
            },
        )
        self._send_state()

    def on_error(
        self, exc: BaseException, component: str, operation: str, *, is_recovered: bool
    ) -> None:
        self._recorder.add(
            describe_error(
                exc,
                component=component,
                operation=operation,
                is_recovered=is_recovered,
            )
        )

    def _on_blocked(self, reason: Blocked) -> None:
        # The sentence is not logged, because it is exactly what must not be kept
        logger.warning("Agent speech blocked", extra={"reason": reason.value})
        self._record_event(EventType.GUARDRAIL, "output_blocked", reason.value)

    def _on_notes(self, turn: SpokenTurn, notes: TurnNotes) -> None:
        """What only a model notices, a moment after the turn."""
        if turn.speaker_id != CANDIDATE or self._completed:
            return
        if notes.is_off_topic:
            self.floor.on_off_topic()
        if notes.concern == "none" or _check(turn.text) is not None:
            # The local check has dealt with it already
            return
        category = Category(notes.concern)
        self._record_event(EventType.GUARDRAIL, category.value, "found_later")
        if category is not Category.MANIPULATION:
            # The prompts already keep the participants from following it
            self.floor.on_candidate_turn("", category)
            self._changed.set()

    def _stop_speech(self) -> None:
        if self._speech is not None:
            # Also a line that the candidate's voice cannot interrupt
            self._speech.interrupt(force=True)

    def _forget_open_turn(self) -> None:
        self._is_turn_open = False
        self._talking_since = None
        self._sound_since = None

    # The discussion

    async def run(self) -> bool:
        """Run to the end. Returns whether the call goes on with the interview."""
        problems = 0
        reason: EndReason | None = EndReason.ERROR
        try:
            await self._publisher.stage(
                "discussion", phase=self.floor.phase.value, topic=self._round.topic
            )
            self._ledger.start()
            self._run_in_background(self._keep_voices_open())
            self._run_in_background(self._keep_page_informed())
            while True:
                try:
                    reason = await self._discuss()
                    break
                except (_CandidateLeftError, _PauseLimitError, _VoiceGoneError):
                    raise
                except Exception as exc:
                    problems += 1
                    logger.exception("The discussion failed")
                    can_go_on = problems <= MAX_RECOVERIES
                    self.on_error(exc, "agent", "discussion", is_recovered=can_go_on)
                    if not can_go_on:
                        break
                    await asyncio.sleep(problems)
                    self._speech = None
                    self._cut_in = None
                    self.floor.on_resumed(GdLine.RECOVERED)
        except _CandidateLeftError:
            reason = EndReason.CANDIDATE_LEFT
        except _PauseLimitError:
            reason = EndReason.PAUSE_LIMIT
        except Exception as exc:
            logger.exception("The discussion ended early")
            self.on_error(exc, "agent", "discussion", is_recovered=False)
        finally:
            self._drop_prepared("ended")
            for task in self._background:
                task.cancel()
        try:
            return await self._finish(reason)
        finally:
            await self._ledger.aclose()

    async def _discuss(self) -> EndReason | None:
        while True:
            self._checkpoint()
            if self._end_requested.is_set() and not self._is_leaving:
                self._is_leaving = True
                self._cut_in = None
                self.floor.end(EndReason.CANDIDATE_ENDED, GdLine.ENDED_BY_CANDIDATE)
            if self._is_leaving:
                if not self._present.is_set():
                    # They closed the page, so nobody hears a goodbye
                    return EndReason.CANDIDATE_ENDED
            else:
                await self._wait_until_running()
                if self._end_requested.is_set():
                    continue
                if self._came_back:
                    self._came_back = False
                    self._cut_in = None
                    self._drop_prepared("came back")
                    self.floor.on_resumed()
                if await self._hear_candidate():
                    self._cut_in = None
                    continue
            cut_in, self._cut_in = self._cut_in, None
            prepared = self._prepared.move if self._prepared else None
            move = cut_in or self.floor.next_move(prepared)
            self._tell_what_happened()
            if isinstance(move, Finish):
                return move.reason
            if isinstance(move, Listen):
                await self._listen(move.seconds)
            else:
                await self._speak(move)
            self._tell_what_happened()

    async def _finish(self, reason: EndReason | None) -> bool:
        """Save the facts. The call is over when there is a reason or no interview."""
        while not self._turns.empty():
            self._record_candidate(self._turns.get_nowait())
        await self._ledger.finish(LAST_NOTES_S)
        if self._completed:
            return False
        floor = self.floor
        self._recorder.add(
            self.memory.describe(
                duration_s=floor.elapsed_s,
                has_finished=floor.has_finished,
                invites=floor.invites,
                unanswered_invites=floor.unanswered_invites,
                muted_reminders=floor.muted_reminders,
                candidate_summarised=floor.candidate_summarised,
            )
        )
        self._recorder.add(self.memory.list_points())
        summary = self._latency.summary()
        self._timeline.mark(
            "gd_ended",
            reason=reason.value if reason else None,
            speaking_s={
                CANDIDATE if one == CANDIDATE else self.memory.names[one]: round(
                    stats.seconds, 1
                )
                for one, stats in self.memory.stats.items()
            },
            invites=floor.invites,
            unanswered_invites=floor.unanswered_invites,
            muted_reminders=floor.muted_reminders,
            cut_ins=sum(s.interruptions_made for s in self.memory.stats.values()),
            **summary.model_dump(),
        )
        goes_on = reason is None and self._has_interview
        await self._publisher.send(
            RoomEventType.GD_COMPLETED,
            {
                "has_finished": floor.has_finished,
                "next": "interview" if goes_on else "end",
            },
        )
        if goes_on:
            # Whoever goes on after a crash now begins with the interview
            self._checkpoint()
            return True
        self._completed = True
        end_reason = reason or EndReason.COMPLETED
        has_failed = end_reason is EndReason.ERROR
        self._recorder.add(
            CompleteRecord(
                record_id=new_id(),
                at=utc_now(),
                status=CompletionStatus.FAILED
                if has_failed
                else CompletionStatus.COMPLETED,
                end_reason=end_reason,
                latency_summary=summary,
            )
        )
        logger.info("Call ended", extra={"end_reason": end_reason.value})
        await self._publisher.ended(end_reason)
        return False

    def abandon(self) -> None:
        """Say and save nothing more, because another process goes on from here."""
        self._completed = True

    # Listening

    @property
    def _is_saying_words(self) -> bool:
        now = time.monotonic()
        if not self._is_turn_open:
            return False
        if self._turn_closed_at is not None:
            return now - self._turn_closed_at < TURN_DELIVERY_S
        return now - self._last_words_at < OPEN_TURN_LIMIT_S

    @property
    def _is_making_sound(self) -> bool:
        """Someone who begins to speak. Steady noise stops counting after a while."""
        if self._sound_since is None:
            return False
        since = max(self._sound_since, self._last_words_at)
        return time.monotonic() - since < NOISE_LIMIT_S

    async def _hear_candidate(self) -> bool:
        """Let the candidate finish. Returns whether they said something."""
        was_heard = False
        while self._is_saying_words or not self._turns.empty():
            if self._is_interrupted:
                return True
            try:
                turn = await asyncio.wait_for(self._turns.get(), POLL_S)
            except TimeoutError:
                await self._maybe_interrupt_candidate()
                continue
            was_heard = self._take_turn(turn) or was_heard
        return was_heard

    @property
    def _is_interrupted(self) -> bool:
        if self._is_leaving:
            # The goodbye is said even during a pause
            return not self._present.is_set()
        return (
            self._end_requested.is_set()
            or not self._running.is_set()
            or not self._present.is_set()
        )

    async def _maybe_interrupt_candidate(self) -> None:
        if self._talking_since is None:
            return
        talking_s = time.monotonic() - self._talking_since
        move = self.floor.interrupt_candidate(talking_s)
        if move is not None:
            await self._speak(move)
            self._tell_what_happened()

    def _take_turn(self, turn: CandidateTurn) -> bool:
        """Pass on what the candidate said. Returns whether it was more than a sound."""
        cut_off_id, self._cut_off_id = self._cut_off_id, None
        record_id = self._record_candidate(turn)
        if is_filler(turn.text):
            self._latency.cancel()
            self._drop_prepared("filler")
            return False
        spoken = self.memory.add_turn(
            CANDIDATE,
            turn.text,
            started_at=turn.started_at,
            seconds=turn.ended_at - turn.started_at,
            now=self._clock(),
            record_id=record_id,
        )
        self._ledger.add(spoken)
        category = _check(turn.text)
        if category is not None and category is not Category.CLARIFICATION:
            self._record_event(EventType.GUARDRAIL, category.value)
        prepared = self._prepared
        if prepared is not None and (
            category is not None or _plain(prepared.for_text or "") != _plain(turn.text)
        ):
            self._drop_prepared("changed")
        self.floor.on_candidate_turn(turn.text, category, cut_off_id=cut_off_id)
        return True

    async def _listen(self, seconds: float) -> None:
        """Leave the floor to the candidate, for this long at most."""
        self._latency.cancel()
        self._changed.clear()
        deadline = self._clock() + seconds
        while self._clock() < deadline or self._is_making_sound:
            if (
                self._is_interrupted
                or self._changed.is_set()
                or self._is_saying_words
                or not self._turns.empty()
            ):
                return
            if time.monotonic() < self._typing_until:
                deadline = self._clock() + seconds
            await asyncio.sleep(POLL_S)
        self.floor.on_wait_over()

    # Speaking

    def _prepare(
        self,
        move: Speak,
        heard: Heard,
        *,
        for_text: str | None = None,
    ) -> Utterance:
        self._drop_prepared("replaced")
        self._timeline.mark("gd_prepared", purpose=move.purpose.value)
        utterance = self._writer.start(
            move,
            heard=heard,
            # An answer to the candidate must not wait for the check
            checks_repeats=for_text is None and not move.cuts_in,
            for_text=for_text,
        )
        self._prepared = utterance
        return utterance

    def _drop_prepared(self, reason: str) -> None:
        if self._prepared is not None:
            self._timeline.mark("gd_prepared_unused", reason=reason)
            self._prepared.cancel()
            self._prepared = None

    def _get_utterance(self, move: Speak) -> Utterance:
        prepared = self._prepared
        if prepared is not None and prepared.move is move:
            self._prepared = None
            self._timeline.mark("gd_prepared_used", is_ready=prepared.is_ready)
            return prepared
        self._drop_prepared("other move")
        if not move.is_fixed:
            self._timeline.mark("gd_not_prepared", purpose=move.purpose.value)
        return self._writer.start(move)

    async def _speak(self, move: Speak) -> None:
        """Say one turn, and report to the floor what was really heard of it."""
        utterance = self._get_utterance(move)
        name = self.memory.names[move.speaker_id]
        # Before the first word: the page reads the name when the captions start
        showing = asyncio.create_task(
            self._publisher.participant(
                move.speaker_id,
                name,
                is_moderator=move.speaker_id == self.memory.moderator_id,
            )
        )
        try:
            is_free = (
                move.talks_over_candidate
                or self._is_leaving
                or await self._keep_gap(move)
            )
            await showing
            if not is_free:
                # The candidate was faster
                utterance.cancel()
                return
            await self._say(move, utterance)
        finally:
            showing.cancel()
            utterance.cancel()

    async def _keep_gap(self, move: Speak) -> bool:
        """A short silence between two AIs. Returns False when the candidate speaks."""
        if self._ai_ended_at is None or move.cuts_in:
            return not (self._is_saying_words or self._is_interrupted)
        until = self._ai_ended_at + self._rng.uniform(*GAP_S)
        while time.monotonic() < until:
            if self._is_saying_words or self._is_interrupted:
                return False
            await asyncio.sleep(min(POLL_S, max(0.0, until - time.monotonic())))
        return not (self._is_saying_words or self._is_interrupted)

    async def _say(self, move: Speak, utterance: Utterance) -> None:
        texts: list[str] = []
        seconds = 0.0
        is_only_a_sound = False
        while True:
            played = await self._play(move, utterance, is_first=not texts)
            seconds += played.seconds
            if played.text:
                texts.append(played.text)
            if played.stopped_by != CANDIDATE:
                break
            if await self._is_talking_over():
                break
            is_only_a_sound = True
            rest = _rest(utterance.text, played.text)
            if self._is_interrupted or len(rest.split()) < MIN_REST_WORDS:
                break
            # Only a cough or a "hmm", so they finish what they were saying
            utterance.cancel()
            utterance = self._writer.say_again(move, rest)
            is_only_a_sound = False
        utterance.cancel()
        stopped_by = played.stopped_by
        if stopped_by == CANDIDATE and is_only_a_sound:
            stopped_by = None
        text = " ".join(texts)
        if stopped_by is not None:
            self._drop_unless_cut_in()
            if not move.is_fixed:
                self.memory.keep_unfinished(
                    move.speaker_id, utterance.text, played.text
                )
        elif not move.is_fixed:
            self.memory.unfinished.pop(move.speaker_id, None)
        if text:
            spoken = self.memory.add_turn(
                move.speaker_id,
                text,
                started_at=played.started_at,
                seconds=seconds,
                now=self._clock(),
                interrupted_by=None if stopped_by == CONTROL else stopped_by,
                is_housekeeping=move.is_fixed,
                record_id=played.record_id,
            )
            if move.speaker_id != self.memory.moderator_id:
                self._ledger.add(spoken)
        self.floor.on_spoken(move, text, interrupted_by=stopped_by)
        if stopped_by == CANDIDATE and seconds < STARTED_TOGETHER_S:
            self._cut_off_id = move.speaker_id

    def _drop_unless_cut_in(self) -> None:
        if self._cut_in is None:
            self._drop_prepared("interrupted")

    async def _is_talking_over(self) -> bool:
        """Whether the candidate speaks, or only coughed or said "hmm".

        Their turn stays in the queue, so that `_hear_candidate` takes it.
        """
        while not self._is_interrupted:
            if self._heard_text and not is_filler(self._heard_text):
                return True
            if not self._turns.empty():
                turn = self._turns.get_nowait()
                if not is_filler(turn.text):
                    self._heard_text = turn.text
                    self._put_back(turn)
                    return True
                self._take_turn(turn)
            elif not self._is_saying_words:
                return False
            await asyncio.sleep(POLL_S)
        return True

    def _put_back(self, turn: CandidateTurn) -> None:
        later = [turn]
        while not self._turns.empty():
            later.append(self._turns.get_nowait())
        for one in later:
            self._turns.put_nowait(one)

    async def _play(
        self, move: Speak, utterance: Utterance, *, is_first: bool
    ) -> _Played:
        assert self._session is not None
        source = utterance.words if utterance.audio is None else utterance.audio
        await source.wait_for_item()
        if self._is_interrupted:
            return _Played("", 0, time.time(), CONTROL)
        self._is_coming_in = move.talks_over_candidate or self._is_leaving
        self._audible.clear()
        audio = utterance.audio
        handle = self._session.say(
            utterance.words.read(),
            audio=audio.read() if audio is not None else NOT_GIVEN,
            # LiveKit holds other speech back, and stops it, for any sound until the room
            # is quiet. With a fan or other people nearby, that is never. Only words of
            # the candidate stop an AI, see `on_turn_started`
            allow_interruptions=False,
        )
        self._speech = handle
        started = time.time()
        cut_ins: list[CutIn] = []
        following = asyncio.create_task(
            self._look_ahead(move, utterance, handle, cut_ins, is_first=is_first)
        )
        try:
            await handle
        finally:
            following.cancel()
            await asyncio.gather(following, return_exceptions=True)
            self._speech = None
            self._is_coming_in = False
        self._ai_ended_at = time.monotonic()
        if handle.interrupted and self._is_turn_open:
            # Only what they say from now on is a long speech
            self._talking_since = self._last_words_at
        self._check_voice(utterance)
        return self._read_played(move, handle, started, cut_ins)

    def _read_played(
        self,
        move: Speak,
        handle: SpeechHandle,
        started: float,
        cut_ins: list[CutIn],
    ) -> _Played:
        stopped_by: str | None = None
        if handle.interrupted:
            if cut_ins:
                stopped_by = cut_ins[0].by_id
            else:
                stopped_by = CONTROL if self._is_interrupted else CANDIDATE
        texts: list[str] = []
        begin, end = started, time.time()
        for item in handle.chat_items:
            if not isinstance(item, llm.ChatMessage) or item.role != "assistant":
                continue
            text = (item.text_content or "").strip()
            if text:
                texts.append(text)
                begin = item.metrics.get("started_speaking_at", started)
                end = item.metrics.get("stopped_speaking_at", end)
        text = " ".join(texts)
        record_id = None
        if text:
            record_id = self._record_turn(
                Speaker.AGENT,
                move.speaker_id,
                text,
                begin,
                end,
                interrupted_by=None if stopped_by == CONTROL else stopped_by,
                interrupted=handle.interrupted,
                is_fixed_line=move.is_fixed,
            )
        seconds = max(0.0, end - begin) if text else 0.0
        return _Played(text, seconds, begin, stopped_by, record_id)

    def _check_voice(self, utterance: Utterance) -> None:
        if utterance.voice_error is None:
            self._voice_failures = 0
            return
        self._voice_failures += 1
        is_over = self._voice_failures >= MAX_VOICE_FAILURES
        self.on_error(
            utterance.voice_error, "tts", "discussion_turn", is_recovered=not is_over
        )
        if is_over:
            raise _VoiceGoneError

    async def _look_ahead(
        self,
        move: Speak,
        utterance: Utterance,
        handle: SpeechHandle,
        cut_ins: list[CutIn],
        *,
        is_first: bool,
    ) -> None:
        """While one speaks, get the next one ready, or let someone cut in."""
        await self._audible.wait()
        started = self._clock()
        text = await utterance.full_text()
        cut_in = self.floor.plan_cut_in(move, text) if is_first else None
        if cut_in is None:
            ahead = self.floor.look_ahead(move, text)
            if ahead is not None:
                self._prepare(ahead, Heard(move.speaker_id, text))
            return
        heard = Heard(move.speaker_id, _said_after(text, cut_in.after_s), True)
        cutting = self.floor.cut_in_move(cut_in, move.speaker_id)
        prepared = self._prepare(cutting, heard)
        # This clock stands still in a pause, so no single sleep has the right length
        while self._clock() - started < cut_in.after_s:  # noqa: ASYNC110
            await asyncio.sleep(POLL_S)
        if (
            not prepared.is_ready
            or self._is_saying_words
            or self._sound_since is not None
            or self._is_interrupted
        ):
            return
        cut_ins.append(cut_in)
        self._cut_in = cutting
        handle.interrupt(force=True)

    # Around it

    async def _wait_until_running(self) -> None:
        while not self._end_requested.is_set():
            if not self._present.is_set():
                try:
                    await asyncio.wait_for(self._present.wait(), self._rejoin_timeout_s)
                except TimeoutError:
                    raise _CandidateLeftError from None
            if self._running.is_set():
                return
            if self._pause_left_s <= 0:
                raise _PauseLimitError
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._running.wait(), POLL_S)

    async def _keep_voices_open(self) -> None:
        while self._voices is not None:
            self._voices.warm_up()
            await asyncio.sleep(WARM_UP_EVERY_S)

    async def _keep_page_informed(self) -> None:
        while True:
            await self._publisher.send(RoomEventType.TIMER, self._describe_time())
            await asyncio.sleep(TIMER_EVERY_S)

    def _describe_time(self) -> dict[str, Any]:
        left_s = self.floor.time_left_s
        interview = self._plan.interview_part()
        after_s = interview.settings.total_duration_s if interview is not None else 0
        return {
            # Of the whole call, as in the interview
            "time_left_s": round(left_s + after_s),
            "discussion_time_left_s": round(left_s),
            "is_paused": not self._running.is_set(),
            "pause_left_s": round(self._pause_left_s),
        }

    def _tell_what_happened(self) -> None:
        for note in self.floor.take_notes():
            self._record_event(EventType.DISCUSSION, note.category, note.detail)
            match note.category:
                case "phase_change":
                    if note.detail != Phase.ENDED.value:
                        self._run_in_background(
                            self._publisher.stage(
                                "discussion",
                                phase=note.detail,
                                topic=self._round.topic,
                            )
                        )
                    self._send_state()
                case "time_warning":
                    self._send_state()
                case "candidate_invited":
                    self._send(
                        RoomEventType.GD_INVITED,
                        {"speaker_id": note.detail.partition(":")[0]},
                    )
                case "candidate_muted_when_invited":
                    has_device = note.detail != "no_device"
                    self._send(
                        RoomEventType.GD_MUTED,
                        {"reason": "muted" if has_device else "no_microphone"},
                    )

    def _send_state(self) -> None:
        round_, floor = self._round, self.floor
        self._send(
            RoomEventType.GD_STATE,
            {
                "phase": floor.phase.value,
                "topic": round_.topic,
                "brief": round_.brief,
                "format": round_.format.value,
                "candidate_stance": round_.candidate_stance.value,
                "duration_s": round_.duration_s,
                "time_left_s": round(floor.time_left_s),
                "has_interview_next": self._has_interview,
                # Never their stance: it is a surprise for the candidate
                "participants": [
                    {
                        "participant_id": one,
                        "display_name": name,
                        "is_moderator": one == self.memory.moderator_id,
                        "is_ai": True,
                    }
                    for one, name in self.memory.names.items()
                    if one != CANDIDATE
                ],
            },
        )

    def _send(self, type_: RoomEventType, payload: dict[str, Any]) -> None:
        self._run_in_background(self._publisher.send(type_, payload))

    def _run_in_background(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    # Records

    def _checkpoint(self) -> None:
        if self._completed:
            return
        self._checkpoints += 1
        self._recorder.add(
            CheckpointRecord(
                record_id=new_id(),
                at=utc_now(),
                sequence=self._checkpoints,
                state={
                    "discussion": {
                        "seq": self._seq,
                        "checkpoints": self._checkpoints,
                        "pause_used_s": self._pause_used_s,
                        "floor": self.floor.snapshot(),
                        "memory": self.memory.snapshot(),
                    }
                },
            )
        )

    def _record_candidate(self, turn: CandidateTurn) -> str | None:
        if turn.channel is Channel.CHAT:
            # It has its own record
            return turn.record_id
        return self._record_turn(
            Speaker.CANDIDATE,
            None,
            turn.text,
            turn.started_at,
            turn.ended_at,
            pauses=turn.pauses,
        )

    def _record_turn(
        self,
        speaker: Speaker,
        speaker_id: str | None,
        text: str,
        started_at: float,
        ended_at: float,
        *,
        interrupted_by: str | None = None,
        interrupted: bool = False,
        is_fixed_line: bool = False,
        pauses: Pauses | None = None,
    ) -> str | None:
        if self._completed:
            return None
        record_id = new_id()
        self._recorder.add(
            TurnRecord(
                record_id=record_id,
                at=utc_now(),
                seq=self._seq,
                speaker=speaker,
                agent_id=speaker_id,
                text=text,
                interrupted=interrupted,
                interrupted_by=interrupted_by,
                started_at=datetime.fromtimestamp(started_at, UTC),
                ended_at=datetime.fromtimestamp(max(started_at, ended_at), UTC),
                round_id=self._round.round_id,
                phase=_PHASES[self.floor.phase],
                is_fixed_line=is_fixed_line,
                longest_pause_ms=pauses.longest_ms if pauses else None,
                long_pauses=pauses.long if pauses else None,
            )
        )
        self._seq += 1
        return record_id

    def _record_event(self, type_: EventType, category: str, detail: str = "") -> None:
        if self._completed:
            return
        self._recorder.add(
            EventRecord(
                record_id=new_id(),
                at=utc_now(),
                type=type_,
                category=category,
                detail=detail,
            )
        )


def _check(text: str) -> Category | None:
    """An obvious line that needs its own reaction."""
    if len(text.split()) > LOCAL_CHECK_MAX_WORDS:
        return None
    match = pre_check(text, [])
    return match.category if match is not None else None


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[\w']+", text.lower()))


def _rest(planned: str, spoken: str) -> str:
    """What is left of a text after its first words, which may be cut anywhere."""
    words = planned.split()
    return " ".join(words[len(spoken.split()) :])


def _said_after(text: str, seconds: float) -> str:
    words = text.split()
    # Voices speak about this many words in a second
    return " ".join(words[: max(1, round(seconds * 2.6))])
