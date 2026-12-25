"""The discussion runner with a pretend voice session, in fast time."""

import asyncio
import inspect
import random
import time
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest
from livekit.agents import AgentSession, llm
from livekit.agents.voice import agent_activity, io

from livekit import rtc
from tests.voice_agent.gd_helpers import (
    ARJUN,
    MODERATOR,
    NANDINI,
    gd_data,
    interview_with_gd,
)
from voice_agent import main, prompts
from voice_agent.agents import CandidateTurn
from voice_agent.call import CallRouter
from voice_agent.contract import (
    ChatPayload,
    EndReason,
    Knowledge,
    LivePlan,
    ParticipantTone,
    Personality,
    RoomEventType,
)
from voice_agent.discussion import runner as runner_module
from voice_agent.discussion.floor import Phase, Purpose, Speak
from voice_agent.discussion.ledger import TurnNotes
from voice_agent.discussion.lines import VARIANTS, GdLine
from voice_agent.discussion.memory import CANDIDATE
from voice_agent.discussion.runner import DiscussionAgent, DiscussionRunner
from voice_agent.guardrails import find_blocked
from voice_agent.runner import PausableClock

SPEED = 60
OPINION = "I think remote work helps people who live far away from the big cities."


class FastClock(PausableClock):
    def __call__(self) -> float:
        return super().__call__() * SPEED


class Handle:
    def __init__(self, text: AsyncIterator[str], allow: bool, on_start: Any) -> None:
        self.allow_interruptions = allow
        self.interrupted = False
        self.chat_items: list[Any] = []
        self._stop = asyncio.Event()
        self._task = asyncio.create_task(self._speak(text, on_start))

    async def _speak(self, text: AsyncIterator[str], on_start: Any) -> None:
        started, words = time.time(), []
        source = [part async for part in text]
        on_start()
        for word in "".join(source).split():
            if self._stop.is_set():
                break
            words.append(word)
            await asyncio.sleep(1 / 2.6 / SPEED)
        if words:
            message = llm.ChatMessage(
                role="assistant",
                content=[" ".join(words)],
                interrupted=self.interrupted,
                metrics={
                    "started_speaking_at": started,
                    "stopped_speaking_at": started + (time.time() - started) * SPEED,
                },
            )
            self.chat_items.append(message)

    def __await__(self):
        return self._task.__await__()

    def done(self) -> bool:
        return self._task.done()

    def interrupt(self, *, force: bool = False) -> None:
        assert force or self.allow_interruptions
        self.interrupted = True
        self._stop.set()


class Session:
    def __init__(self) -> None:
        self.runner: DiscussionRunner | None = None
        self.handles: list[Handle] = []

    def say(self, text: Any, *, audio: Any, allow_interruptions: Any) -> Handle:
        handle = Handle(
            text, allow_interruptions is not False, self.runner.on_agent_speaking
        )
        self.handles.append(handle)
        return handle

    def clear_user_turn(self) -> None: ...


class Words:
    """A model that says something new each time."""

    def __init__(self, count: int = 25) -> None:
        self.count = count
        self.calls: list[Any] = []

    async def stream(self, messages: Any, cache_key: str) -> AsyncIterator[str]:
        self.calls.append(messages)
        n = len(self.calls)
        yield " ".join(f"w{n}x{i}" for i in range(self.count - 1)) + " end."


class Notes:
    def __init__(self, **values: Any) -> None:
        self.values = values

    async def fill(self, form: Any, instructions: str, data: Any) -> Any:
        if form is not TurnNotes:
            raise RuntimeError("not needed")
        empty = {
            "points": [],
            "rebuts": [],
            "asks": None,
            "question": "",
            "is_off_topic": False,
            "concern": "none",
        }
        is_candidate = data["speaker"] == "Rahul"
        return TurnNotes(**(empty | (self.values if is_candidate else {})))


class Page:
    def __init__(self) -> None:
        self.events: list[tuple[RoomEventType, dict]] = []
        self.speakers: list[str] = []
        self.reason: EndReason | None = None

    async def participant(self, one: str, name: str, *, is_moderator: bool) -> None:
        self.speakers.append(one)

    async def stage(self, stage: str, *, phase: str = "", topic: str = "") -> None: ...

    async def ended(self, reason: EndReason) -> None:
        self.reason = reason

    async def send(self, type_: RoomEventType, payload: dict) -> None:
        self.events.append((type_, payload))

    def types(self) -> list[RoomEventType]:
        return [type_ for type_, _ in self.events]


class Call:
    def __init__(self, plan: dict | None = None, **options: Any) -> None:
        self.records: list[Any] = []
        self.page = Page()
        self.session = Session()
        self.words = options.pop("words", None) or Words()
        self.runner = DiscussionRunner(
            plan=LivePlan.model_validate(plan or gd_data()),
            clock=FastClock(),
            text_model=self.words,
            notes_model=options.pop("notes", None) or Notes(),
            voices=None,
            recorder=SimpleNamespace(add=self.records.append),
            publisher=self.page,
            utterance_timeout_s=1,
            rejoin_timeout_s=options.pop("rejoin_timeout_s", 0.3),
            rng=random.Random(options.pop("seed", 1)),
            **options,
        )
        self.session.runner = self.runner
        self.runner.attach(self.session)
        self.task: asyncio.Task[bool] | None = None

    def start(self) -> None:
        self.task = asyncio.create_task(self.runner.run())

    async def until(self, check: Any, limit_s: float = 25) -> None:
        async with asyncio.timeout(limit_s):
            while not check():
                assert self.task is None or not self.task.done(), "It ended."
                await asyncio.sleep(0.003)

    async def in_discussion(self) -> None:
        self.start()
        await self.until(
            lambda: self.runner.floor.phase is Phase.DISCUSSION and self.is_speaking
        )

    @property
    def is_speaking(self) -> bool:
        speech = self.runner._speech
        return speech is not None and not speech.done()

    async def candidate(self, text: str, seconds: float = 5) -> None:
        """Flux reports the words, and then LiveKit delivers the turn."""
        self.runner.on_turn_started()
        self.runner.on_words(text)
        await asyncio.sleep(0.05)
        self.runner.on_turn_ended()
        now = time.time()
        self.runner.on_candidate_turn(CandidateTurn(text, now - seconds, now))

    async def end(self) -> bool:
        assert self.task is not None
        async with asyncio.timeout(40):
            return await self.task

    def of(self, kind: str) -> list[Any]:
        return [record for record in self.records if record.kind == kind]

    def events(self) -> list[str]:
        return [record.category for record in self.of("event")]


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    monkeypatch.setattr(runner_module, "GAP_S", (0.0, 0.004))
    monkeypatch.setattr(runner_module, "POLL_S", 0.004)
    monkeypatch.setattr(runner_module, "SAME_SPEECH_S", 0.2)


async def test_a_whole_discussion_without_the_candidate():
    call = Call()
    call.start()
    assert await call.end() is False
    turns = call.of("turn")
    assert [turn.seq for turn in turns] == list(range(len(turns)))
    assert {turn.speaker.value for turn in turns} == {"agent"}
    assert {"candidate_invited", "candidate_unresponsive"} <= set(call.events())
    [summary] = call.of("discussion_summary")
    assert summary.has_finished
    assert summary.candidate_summarised is False
    [complete] = call.of("complete")
    assert complete.end_reason is EndReason.COMPLETED
    assert call.page.reason is EndReason.COMPLETED
    # Most turns are ready before they are needed
    assert call.runner._prepared is None


async def test_with_an_interview_the_call_goes_on():
    call = Call(interview_with_gd())
    call.start()
    assert await call.end() is True
    assert call.of("complete") == []
    assert call.page.reason is None
    completed = [p for t, p in call.page.events if t is RoomEventType.GD_COMPLETED]
    assert completed == [{"has_finished": True, "next": "interview"}]
    carried = call.runner.carry_over()
    assert carried["seq"] == len(call.of("turn"))
    assert carried["checkpoints"] == len(call.of("checkpoint"))
    # A crash between the parts must not hold the discussion again
    last = call.of("checkpoint")[-1].state["discussion"]
    assert last["floor"]["phase"] == "ended"


async def test_every_line_knows_its_round_and_phase():
    call = Call()
    call.start()
    assert await call.end() is False
    turns = call.of("turn")
    assert {turn.round_id for turn in turns} == {gd_data()["rounds"][0]["round_id"]}
    phases = [turn.phase.value for turn in turns]
    assert phases == sorted(
        phases, key=["gd_opening", "gd_discussion", "gd_conclusion"].index
    )
    assert set(phases) == {"gd_opening", "gd_discussion", "gd_conclusion"}
    assert any(turn.is_fixed_line for turn in turns)
    assert not all(turn.is_fixed_line for turn in turns)
    [ledger] = call.of("discussion_ledger")
    known = {turn.record_id for turn in turns}
    assert {point.line_id for point in ledger.points} <= known


async def test_the_candidate_stops_an_ai_and_gets_an_answer():
    call = Call(words=Words(60))
    await call.in_discussion()
    speaker_id = call.page.speakers[-1]
    await asyncio.sleep(0.08)
    await call.candidate(OPINION)
    await call.until(lambda: len(call.words.calls) and call.of("turn")[-1].text != "")
    await call.until(
        lambda: any(t.speaker.value == "candidate" for t in call.of("turn"))
    )
    turns = call.of("turn")
    at = next(i for i, t in enumerate(turns) if t.speaker.value == "candidate")
    cut = turns[at - 1]
    assert (cut.agent_id, cut.interrupted_by) == (speaker_id, CANDIDATE)
    assert len(cut.text.split()) < 60
    await call.until(lambda: len(call.of("turn")) > at + 1)
    assert "just spoke" in str(call.words.calls)
    assert call.runner.memory.unfinished or call.of("turn")[at + 1]
    call.task.cancel()


async def test_a_hmm_does_not_end_the_turn():
    call = Call(words=Words(60))
    await call.in_discussion()
    speaker_id = call.page.speakers[-1]
    before = len(call.of("turn"))
    await asyncio.sleep(0.08)
    await call.candidate("Hmm.")
    await call.until(lambda: len(call.of("turn")) >= before + 3)
    first, sound, rest = call.of("turn")[before : before + 3]
    assert (first.agent_id, rest.agent_id) == (speaker_id, speaker_id)
    assert sound.text == "Hmm."
    assert rest.text.endswith("end.")
    # Nothing is lost, and nothing is said twice
    assert len(first.text.split()) + len(rest.text.split()) == 60
    call.task.cancel()


async def test_an_ai_cuts_in_and_the_turn_holds_only_what_was_heard():
    call = Call(words=Words(65), seed=3)
    call.start()
    await call.until(
        lambda: any(t.interrupted_by for t in call.of("turn")),
    )
    cut = next(t for t in call.of("turn") if t.interrupted_by)
    names = {NANDINI, ARJUN} | set(call.runner.memory.names)
    assert cut.interrupted_by in names
    assert cut.agent_id != MODERATOR
    assert 15 <= len(cut.text.split()) < 65
    await call.until(lambda: "cut_in" in call.events())
    following = call.of("turn")[call.of("turn").index(cut) + 1]
    assert following.agent_id == cut.interrupted_by
    call.task.cancel()


async def test_muted_unmuted_and_heard_again():
    call = Call()
    await call.in_discussion()
    call.runner.on_microphone(False)
    await call.until(lambda: RoomEventType.GD_MUTED in call.page.types())
    call.runner.on_microphone(True)
    await call.until(
        lambda: any(
            "hear you now" in t.text or "Got you" in t.text for t in call.of("turn")
        )
    )
    assert {"muted", "candidate_muted_when_invited", "unmuted"} <= set(call.events())
    assert "candidate_unresponsive" not in call.events()
    call.task.cancel()


async def test_talking_while_muted():
    call = Call()
    await call.in_discussion()
    call.runner.on_speaking_while_muted()
    call.runner.on_microphone(False)
    call.runner.on_speaking_while_muted()
    lines = VARIANTS[GdLine.MUTED_TALKING]
    texts = [line.format(candidate="Rahul") for line in lines]
    await call.until(lambda: any(t.text in texts for t in call.of("turn")))
    call.task.cancel()


async def test_end_says_goodbye_and_ends_the_whole_call():
    call = Call(interview_with_gd())
    await call.in_discussion()
    call.runner.on_end_requested()
    assert await call.end() is False
    assert "Goodbye" in call.of("turn")[-1].text
    assert call.page.reason is EndReason.CANDIDATE_ENDED
    assert not call.of("discussion_summary")[0].has_finished


async def test_end_after_the_page_was_closed():
    call = Call()
    await call.in_discussion()
    call.runner.on_end_requested()
    call.runner.on_candidate_left()
    await call.end()
    assert call.page.reason is EndReason.CANDIDATE_ENDED


async def test_a_pause_stops_the_time_and_the_voices():
    call = Call()
    await call.in_discussion()
    call.runner.on_pause("asked")
    await call.until(lambda: not call.is_speaking)
    left_s, turns = call.runner.floor.time_left_s, len(call.session.handles)
    await call.candidate("This is private and nobody may keep it.")
    await asyncio.sleep(0.1)
    assert call.runner.floor.time_left_s == pytest.approx(left_s, abs=1)
    assert len(call.session.handles) == turns
    call.runner.on_resume()
    await call.until(lambda: any("Welcome back" in t.text for t in call.of("turn")))
    assert not any("private" in t.text for t in call.of("turn"))
    call.task.cancel()


async def test_someone_who_does_not_come_back():
    call = Call()
    await call.in_discussion()
    call.runner.on_candidate_left()
    assert await call.end() is False
    assert call.page.reason is EndReason.CANDIDATE_LEFT


async def test_abuse_ends_the_call_after_one_warning():
    call = Call(interview_with_gd())
    await call.in_discussion()
    await call.candidate("You are an idiot.")
    await call.until(lambda: any("respectful" in t.text for t in call.of("turn")))
    await call.until(lambda: not call.is_speaking)
    await call.candidate("Shut up, all of you.")
    assert await call.end() is False
    assert call.page.reason is EndReason.ABUSIVE


async def test_what_the_local_check_misses_is_found_later():
    call = Call(notes=Notes(concern="distress"))
    await call.in_discussion()
    await call.candidate("Everything goes black in front of my eyes right now.")
    await call.until(lambda: any("Take a breath" in t.text for t in call.of("turn")))
    assert "distress" in call.events()
    call.task.cancel()


async def test_a_typed_message_is_a_contribution():
    call = Call()
    await call.in_discussion()
    message_id = "3f1c2b1a-0000-4000-8000-000000000001"
    payload = ChatPayload(text=OPINION, question_id=None)
    call.runner.on_chat(message_id, payload)
    call.runner.on_chat(message_id, payload)
    await call.until(lambda: "just spoke" in str(call.words.calls))
    assert len(call.of("chat")) == 1
    assert call.page.types().count(RoomEventType.CHAT_SAVED) == 2
    call.task.cancel()


async def test_a_silent_model_does_not_stop_the_discussion():
    class Broken(Words):
        async def stream(self, messages: Any, cache_key: str) -> AsyncIterator[str]:
            raise RuntimeError("no answer")
            yield ""

    call = Call(words=Broken())
    call.start()
    await call.end()
    assert call.of("discussion_summary")[0].has_finished
    assert call.of("error")


async def test_a_crash_goes_on_with_the_same_discussion():
    call = Call()
    await call.in_discussion()
    await call.until(lambda: len(call.of("turn")) > 7)
    call.task.cancel()
    state = call.of("checkpoint")[-1].state["discussion"]
    after = Call(saved=state)
    after.start()
    await after.until(lambda: len(after.of("turn")) > 1)
    assert after.of("turn")[0].seq == state["seq"]
    assert "technical problem" in after.of("turn")[0].text
    assert "Welcome" not in after.of("turn")[1].text
    after.task.cancel()


async def test_the_page_never_learns_the_stances():
    call = Call()
    await call.in_discussion()
    call.runner.on_ready()
    await call.until(lambda: RoomEventType.STATE in call.page.types())
    text = str(call.page.events)
    assert "stance" not in text.replace("candidate_stance", "")
    assert "devils" not in text
    state = [p for t, p in call.page.events if t is RoomEventType.GD_STATE][-1]
    assert all(one["is_ai"] for one in state["participants"])
    call.task.cancel()


async def test_the_interview_learns_what_it_missed():
    call = Call()
    router = CallRouter(call.runner)
    call.task = asyncio.create_task(asyncio.sleep(60))
    router.on_microphone(False)
    router.on_candidate_left()
    router.on_recording("active")
    told: list[Any] = []
    interview = SimpleNamespace(
        on_microphone=lambda on: told.append(("microphone", on)),
        on_candidate_left=lambda: told.append("left"),
        on_recording=lambda state: told.append(state),
        on_words=lambda text: told.append(text),
        is_completed=False,
    )
    router.go_to_interview(interview)
    router.on_words("hello")
    assert told == ["active", "left", ("microphone", False), "hello"]
    call.task.cancel()


# Prompts and lines


def test_every_choice_of_hr_has_words():
    assert set(prompts.GD_TONES) == set(ParticipantTone)
    assert set(prompts.GD_PERSONALITIES) == set(Personality)
    assert set(prompts.GD_KNOWLEDGE) == set(Knowledge)
    assert set(prompts.GD_TASKS) == {p.value for p in Purpose} - {"fixed"}
    assert set(VARIANTS) == set(GdLine)


def test_no_fixed_line_is_blocked():
    for variants in VARIANTS.values():
        assert all(find_blocked(text) is None for text in variants)


async def test_a_repeated_point_is_written_once_more():
    class Parrot(Words):
        async def stream(self, messages: Any, cache_key: str) -> AsyncIterator[str]:
            self.calls.append(messages)
            if len(self.calls) == 1:
                yield "Companies save money without large city offices today."
            else:
                yield "New people learn slower when nobody sits next to them."

    call = Call(words=Parrot())
    call.runner.memory.add_turn(
        NANDINI,
        "Companies save money without large city offices.",
        started_at=0,
        seconds=5,
        now=0,
    )
    move = Speak(ARJUN, Purpose.ARGUE)
    utterance = call.runner._writer.start(move, checks_repeats=True)
    assert (await utterance.full_text()).startswith("New people")
    assert "do_not_say_again" in str(call.words.calls[1])


async def test_a_script_name_is_not_spoken():
    class Script(Words):
        async def stream(self, messages: Any, cache_key: str) -> AsyncIterator[str]:
            yield "Arjun: Well, offices help new people to learn."

    call = Call(words=Script())
    utterance = call.runner._writer.start(Speak(ARJUN, Purpose.ARGUE))
    assert (await utterance.full_text()).startswith("Well,")


# LiveKit


class Speakers(io.AudioOutput):
    """Plays at once, and counts the frames."""

    def __init__(self) -> None:
        super().__init__(
            label="test", capabilities=io.AudioOutputCapabilities(pause=False)
        )
        self.frames = 0
        self._seconds = 0.0

    async def capture_frame(self, frame: rtc.AudioFrame) -> None:
        await super().capture_frame(frame)
        if not self._seconds:
            self.on_playback_started(created_at=time.time())
        self.frames += 1
        self._seconds += frame.duration

    def flush(self) -> None:
        super().flush()
        if self._seconds:
            self.on_playback_finished(
                playback_position=self._seconds, interrupted=False
            )
            self._seconds = 0.0

    def clear_buffer(self) -> None: ...


async def test_livekit_plays_supplied_audio_without_a_voice_of_its_own():
    async def text() -> AsyncIterator[str]:
        yield "Hello there."

    async def audio() -> AsyncIterator[rtc.AudioFrame]:
        for _ in range(5):
            yield rtc.AudioFrame.create(24000, 1, 480)

    session = AgentSession()
    session.output.audio = speakers = Speakers()
    await session.start(DiscussionAgent(lambda _turn: None))
    try:
        handle = session.say(text(), audio=audio())
        async with asyncio.timeout(5):
            await handle
        assert speakers.frames == 5
        assert [item.text_content for item in handle.chat_items] == ["Hello there."]
    finally:
        await session.aclose()


async def test_both_parts_use_their_own_timing():
    session = AgentSession()
    before = dict(session.options.interruption)
    main.use_discussion_timing(session)
    options = session.options.interruption
    assert options["min_words"] == 0
    assert options["min_duration"] <= 0.3
    main.use_interview_timing(session)
    assert options["min_duration"] == main.settings.INTERRUPTION_MIN_DURATION_S
    assert options["min_words"] == main.settings.INTERRUPTION_MIN_WORDS
    for name in ("false_interruption_timeout", "discard_audio_if_uninterruptible"):
        assert options[name] == before[name]
    # The values are read from the session each time, so a change counts at once
    source = inspect.getsource(
        agent_activity.AgentActivity._interrupt_by_audio_activity
    )
    assert "self._session.options.interruption" in source
