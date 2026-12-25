"""Runs whole interviews in text mode, on a real LiveKit session with a fake model."""

import asyncio
import json
import time
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest
from livekit.agents import AgentSession

from voice_agent import runner as runner_module
from voice_agent.agents import CandidateTurn, build_agents
from voice_agent.config import AgentSettings
from voice_agent.contract import Decision, EndReason, LivePlan, PlanAgent
from voice_agent.lines import VARIANTS, Line
from voice_agent.recorder import LocalRecorder, Recorder
from voice_agent.runner import InterviewRunner, LatencyMeter, PausableClock, create_flow
from voice_agent.timeline import Timeline
from voice_agent.turn_call import TurnCall, TurnInput

Decide = Callable[..., Decision]


class FakeCaller:
    """Decides with a function. The rest of the call is real."""

    def __init__(self, decide: Callable[[TurnInput], Decision]) -> None:
        self.inputs: list[TurnInput] = []
        self.warm_ups = 0
        # What to say instead of the usual words
        self.say: str | None = None
        self.is_broken = False
        self.is_stuck = False
        self._decide = decide

    def start(self, data: TurnInput) -> TurnCall:
        self.inputs.append(data)
        return TurnCall(data, self._write(self._decide(data)), Timeline())

    async def _write(self, decision: Decision) -> AsyncIterator[str]:
        await asyncio.sleep(60 if self.is_stuck else 0)
        if self.is_broken:
            raise ConnectionError
        say = self.say
        if say is None:
            question = decision.follow_up_text
            say = f"Right. {question}" if question else "Okay, noted."
        text = json.dumps({**decision.model_dump(mode="json"), "say": say})
        for start in range(0, len(text), 20):
            yield text[start : start + 20]

    def warm_up(self, data: TurnInput) -> None:
        self.warm_ups += 1

    def keep_connected(self) -> None: ...

    async def write_probe(self, topic: str) -> str | None:
        return f"Could you tell me about {topic.split()[0]}?"


def is_line(text: str, line: Line) -> bool:
    return any(
        text == variant.format(candidate="Rahul", agent="", label="", others="")
        for variant in VARIANTS[line]
    )


class FakePublisher:
    def __init__(self) -> None:
        self.speakers: list[str] = []
        self.reason: EndReason | None = None

    async def speaker(self, agent: PlanAgent) -> None:
        self.speakers.append(agent.display_name)

    async def ended(self, reason: EndReason) -> None:
        self.reason = reason


class Interview:
    def __init__(
        self,
        plan: LivePlan,
        folder: Path,
        decide: Callable[[TurnInput], Decision],
        rejoin_timeout_s: float = 60,
        recorder: Recorder | None = None,
        turn_timeout_s: float = 5,
    ) -> None:
        self.caller = FakeCaller(decide)
        self.publisher = FakePublisher()
        self.recorder = recorder or LocalRecorder(plan.interview_id, folder)
        clock = PausableClock()
        self.flow = create_flow(plan, clock)
        self.runner = InterviewRunner(
            plan=plan,
            flow=self.flow,
            clock=clock,
            caller=self.caller,  # type: ignore[arg-type]
            turn_timeout_s=turn_timeout_s,
            noise_limit_s=60,
            recorder=self.recorder,
            publisher=self.publisher,
            rejoin_timeout_s=rejoin_timeout_s,
        )
        self.agents = build_agents(
            plan,
            AgentSettings(_env_file=None),  # type: ignore[call-arg]
            on_turn=self.runner.on_candidate_turn,
            with_voice=False,
        )
        self.session: AgentSession[None] = AgentSession(
            vad=None, user_away_timeout=None
        )
        self.task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        original = self.runner._next_event

        async def next_event() -> Any:
            self.waiting = True
            self.waits += 1
            try:
                return await original()
            finally:
                self.waiting = False

        self.runner._next_event = next_event  # type: ignore[method-assign]
        await self.session.start(self.runner.attach(self.session, self.agents))
        self.task = asyncio.create_task(self.runner.run())

    def say(self, text: str) -> None:
        now = time.time()
        self.runner.on_candidate_turn(CandidateTurn(text, now, now))

    async def until(self, check: Callable[[], bool]) -> None:
        async with asyncio.timeout(5):
            while not check():  # noqa: ASYNC110
                await asyncio.sleep(0.005)

    async def until_waiting(self) -> None:
        """Until the agent has finished speaking and waits for the candidate."""
        assert self.task is not None
        task = self.task
        await self.until(lambda: task.done() or self.waiting)

    waiting = False
    waits = 0

    async def close(self) -> None:
        assert self.task is not None
        async with asyncio.timeout(10):
            await self.task
        await self.recorder.aclose()
        await self.session.aclose()

    async def finish(self) -> list[dict[str, Any]]:
        await self.close()
        assert isinstance(self.recorder, LocalRecorder)
        path = self.recorder.path
        return [json.loads(line) for line in path.read_text().splitlines()]


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner_module, "POLL_S", 0.01)


Start = Callable[..., Any]


@pytest.fixture
async def start(tmp_path: Path) -> AsyncIterator[Start]:
    running: list[Interview] = []

    async def build(plan: LivePlan, decide: Any, **options: Any) -> Interview:
        interview = Interview(plan, tmp_path, decide, **options)
        running.append(interview)
        await interview.start()
        await interview.until_waiting()
        return interview

    yield build
    for interview in running:
        if interview.task is not None:
            interview.task.cancel()
        await interview.session.aclose()


async def reply(interview: Interview, text: str) -> None:
    waits = interview.waits
    interview.say(text)
    # The whole reply can be over before the next check
    await interview.until(lambda: interview.waits > waits and interview.waiting)


def bodies(records: list[dict[str, Any]], path: str) -> list[dict[str, Any]]:
    return [record["body"] for record in records if record["path"] == path]


async def test_the_sample_interview_from_greeting_to_goodbye(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    followed_up: set[str] = set()

    def judge(data: TurnInput) -> Decision:
        if "Why did you choose Redux" in (data.question or "") and not followed_up:
            followed_up.add(data.reply)
            return decide(action="follow_up", follow_up="What was hard about it?")
        return decide()

    interview = await start(sample_plan, judge)
    count = 0
    while not interview.flow.is_closing:
        count += 1
        await reply(interview, f"Answer number {count}.")
    interview.say("No, that's all.")
    records = await interview.finish()

    turns = bodies(records, "/turns")
    assert "Rahul" in turns[0]["text"]
    assert interview.caller.warm_ups == 1
    assert [turn["seq"] for turn in turns] == list(range(len(turns)))
    assert "Goodbye" in turns[-1]["text"]

    questions = bodies(records, "/questions")
    assert len(questions) == 13
    assert len({q["question_id"] for q in questions}) == 13
    sources = [q["source"] for q in questions]
    assert sources.count("follow_up") == 1
    assert sources.count("probe") == 2
    follow_up = questions[sources.index("follow_up")]
    assert follow_up["parent_question_id"] == questions[2]["question_id"]

    # Every question has one answer, recorded after the question
    paths = [record["path"] for record in records]
    for number, question in enumerate(questions, 1):
        path = f"/questions/{question['question_id']}/answer"
        assert paths.count(path) == 1
        assert bodies(records, path)[0]["answer_text"] == f"Answer number {number}."

    # Each question was spoken by the agent it was recorded for
    for question in questions:
        said_by = [t["agent_id"] for t in turns if question["text"] in t["text"]]
        assert said_by == [question["agent_id"]]
    # The acknowledgement and the question are one speech
    second = questions[1]["text"]
    assert f"Okay, noted. {second}" in [turn["text"] for turn in turns]
    assert interview.publisher.speakers == [
        "Ananya",
        "Rohan",
        "Meera",
        "Rohan",
        "Meera",
        "Ananya",
    ]
    assert paths[-1] == "/complete"
    assert records[-1]["body"]["end_reason"] == "completed"
    assert interview.publisher.reason == "completed"


async def test_asking_the_manager_to_answer_returns_the_floor(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    manager = sample_plan.agents[2]

    def judge(data: TurnInput) -> Decision:
        if "manager" in data.reply:
            return decide("cross_agent_request", "policy", addressed=manager.agent_id)
        return decide("abusive", "policy")

    interview = await start(sample_plan, judge)
    question = interview.flow.current_question
    await reply(interview, "Hey manager, answer that for me")
    assert interview.publisher.speakers == ["Ananya", "Meera", "Ananya"]
    assert interview.session.current_agent is interview.agents[question.agent_id]
    assert interview.flow.current_question == question

    interview.say("abuse")
    await interview.until(lambda: interview.flow._abusive_turns == 1)
    await interview.until_waiting()
    interview.say("abuse again")
    records = await interview.finish()
    events = bodies(records, "/events")
    assert [event["category"] for event in events] == [
        "cross_agent_request",
        "abusive",
        "abusive",
    ]
    by_manager = [
        turn["text"]
        for turn in bodies(records, "/turns")
        if turn["agent_id"] == manager.agent_id
    ]
    assert len(by_manager) == 1
    assert by_manager[0].endswith(VARIANTS[Line.CROSS_AGENT])
    # An obvious line needs no model
    assert "manager" not in " ".join(data.reply for data in interview.caller.inputs)
    assert records[-1]["body"]["end_reason"] == "abusive"


async def test_the_model_knows_the_moment(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    items = sample_plan.rounds[0].items
    await reply(interview, "I build dashboards.")
    (data,) = interview.caller.inputs
    assert "Your name is Ananya" in data.instructions
    assert (data.reply, data.question) == ("I build dashboards.", items[0].text)
    assert data.next_question == items[1].text
    # The reply itself is not repeated in the history
    assert [turn.speaker for turn in data.recent_turns] == ["agent", "agent"]


async def test_unsafe_words_are_replaced_by_the_question(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    follow_up = decide(action="follow_up", follow_up="What did you build?")
    interview = await start(sample_plan, lambda _: follow_up)
    interview.caller.say = "Your score is nine out of ten."
    await reply(interview, "I build dashboards.")
    assert interview.runner._history[-1].text == "What did you build?"


async def test_a_failing_model_still_asks_the_question(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    interview.caller.is_broken = True
    await reply(interview, "I build dashboards.")
    question = sample_plan.rounds[0].items[1].text
    expected = [f"{text} {question}" for text in VARIANTS[Line.ACKNOWLEDGE]]
    assert interview.runner._history[-1].text in expected


async def test_a_late_model_is_not_waited_for(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide(), turn_timeout_s=0.05)
    interview.caller.is_stuck = True
    await reply(interview, "I build dashboards.")
    assert sample_plan.rounds[0].items[1].text in interview.runner._history[-1].text
    assert interview.runner._latency.decision_timeouts == 1


async def test_a_refused_follow_up_is_never_spoken(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    follow_up = decide(action="follow_up", follow_up="And why was that?")
    interview = await start(sample_plan, lambda _: follow_up)
    limit = sample_plan.rounds[0].max_followups
    for _ in range(limit + 1):
        await reply(interview, "I build dashboards.")
    said = [turn.text for turn in interview.runner._history if turn.speaker == "agent"]
    assert sum("And why was that?" in text for text in said) == limit
    assert sample_plan.rounds[0].items[1].text in said[-1]


# Starting before the end of the turn is certain


async def test_an_early_call_is_used_when_nothing_changed(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    interview.runner.on_early_end("i build dashboards")
    turns = len(interview.runner._history)
    await asyncio.sleep(0.05)
    # Nothing is said before the turn has really ended
    assert len(interview.runner._history) == turns
    await reply(interview, "I build dashboards.")
    assert len(interview.caller.inputs) == 1


async def test_an_early_call_is_dropped_when_the_candidate_goes_on(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    interview.runner.on_early_end("I build")
    interview.runner.on_turn_resumed()
    await reply(interview, "I build dashboards.")
    # This time without the signal that they went on
    interview.runner.on_early_end("I used")
    await reply(interview, "I used Redux.")
    assert [data.reply for data in interview.caller.inputs] == [
        "I build",
        "I build dashboards.",
        "I used",
        "I used Redux.",
    ]


async def test_no_early_call_for_what_needs_no_model(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    for text in ("Hmm", "what's my score", "can you repeat the question"):
        interview.runner.on_early_end(text)
    assert interview.caller.inputs == []


async def test_a_sound_is_not_silence_but_steady_noise_is(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    runner = interview.runner
    assert not runner._is_candidate_talking()
    runner.on_candidate_sound(True)
    assert runner._is_candidate_talking()
    # A sound without words must not delay a reply
    assert not runner._is_saying_words()
    runner._sound_since = time.monotonic() - 61
    runner._last_words_at = 0
    assert not runner._is_candidate_talking()


async def test_two_parts_of_one_answer_are_merged(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    first = interview.flow.current_question
    interview.say("I started with React")
    interview.say("and then moved to TypeScript.")
    await interview.until(lambda: interview.flow.current_question != first)
    assert [data.reply for data in interview.caller.inputs] == [
        "I started with React",
        "I started with React and then moved to TypeScript.",
    ]


async def test_fillers_do_not_count_as_an_answer(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    question = interview.flow.current_question
    await reply(interview, "Hmm, let me think.")
    assert interview.caller.inputs == []
    assert interview.flow.current_question == question


async def test_an_unheard_question_is_asked_again_without_a_new_record(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    first = interview.flow.current_question
    await reply(interview, "I started with React.")
    second = interview.flow.current_question

    # The candidate went on talking, so the second question was never audible
    interview.runner._unheard = second
    await reply(interview, "And I also know Vue.")
    assert interview.flow.current_question == second

    interview.runner.on_candidate_left()
    await interview.runner.stop(EndReason.CANDIDATE_LEFT)
    interview.task.cancel()
    await interview.recorder.aclose()
    records = [
        json.loads(line) for line in interview.recorder.path.read_text().splitlines()
    ]
    assert len(bodies(records, "/questions")) == 2
    answers = bodies(records, f"/questions/{first.question_id}/answer")
    assert answers[-1]["answer_text"] == "I started with React. And I also know Vue."


async def test_silence_offers_to_repeat(
    sample_plan: LivePlan,
    start: Start,
    decide: Decide,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    monkeypatch.setattr(interview.flow, "silence_timeout", lambda: 0.05)
    await interview.until(
        lambda: any(
            is_line(t.text, Line.OFFER_REPEAT) for t in interview.runner._history
        )
    )


async def test_rejoining_repeats_the_question(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    interview.runner.on_candidate_left()
    await asyncio.sleep(0.05)
    interview.runner.on_candidate_joined()
    question = interview.flow.current_question.text
    welcomes = [f"{text} {question}" for text in VARIANTS[Line.WELCOME_BACK]]
    await interview.until(lambda: interview.runner._history[-1].text in welcomes)


async def test_not_rejoining_ends_the_interview(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide(), rejoin_timeout_s=0.05)
    interview.runner.on_candidate_left()
    records = await interview.finish()
    assert records[-1]["path"] == "/complete"
    assert records[-1]["body"]["status"] == "completed"
    assert records[-1]["body"]["end_reason"] == "candidate_left"


async def test_a_crash_completes_the_interview_once(
    sample_plan: LivePlan, start: Start
) -> None:
    def crash(_: TurnInput) -> Decision:
        raise RuntimeError("bug")

    interview = await start(sample_plan, crash)
    interview.say("Hello there")
    await asyncio.wait({interview.task})
    # The shutdown callback stops it again
    await interview.runner.stop(EndReason.ERROR)
    records = await interview.finish()
    assert [r["path"] for r in records].count("/complete") == 1
    assert records[-1]["body"]["end_reason"] == "error"


async def test_latency_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 0.0
    monkeypatch.setattr(runner_module.time, "monotonic", lambda: now)
    meter = LatencyMeter()
    assert meter.summary().model_dump() == {
        "turns": 0,
        "avg_ms": 0,
        "p95_ms": 0,
        "max_ms": 0,
        "decision_timeouts": 0,
    }
    for number in range(1, 21):
        meter.turn_ended()
        now += number / 10
        meter.agent_is_audible()
        # More speech in the same reply is not measured again
        meter.agent_is_audible()
    summary = meter.summary()
    assert (summary.turns, summary.avg_ms) == (20, 1050)
    assert (summary.p95_ms, summary.max_ms) == (1900, 2000)


# The candidate presses End


def answers(records: list[dict[str, Any]]) -> list[str]:
    return [
        record["body"]["answer_text"]
        for record in records
        if record["path"].endswith("/answer")
    ]


async def test_ending_early_says_goodbye_and_completes_at_once(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    await reply(interview, "I started with React.")
    started = time.monotonic()
    interview.runner.on_end_requested()
    interview.runner.on_end_requested()
    records = await interview.finish()
    assert time.monotonic() - started < 2

    turns = bodies(records, "/turns")
    assert is_line(turns[-1]["text"], Line.ENDED_BY_CANDIDATE)
    assert answers(records) == ["I started with React."]
    complete = records[-1]
    assert complete["path"] == "/complete"
    assert complete["body"]["status"] == "completed"
    assert complete["body"]["end_reason"] == "candidate_ended"
    assert interview.publisher.reason == "candidate_ended"
    events = [event["category"] for event in bodies(records, "/events")]
    assert events == ["end_requested"]

    # Two questions were asked, and the other items are skipped
    statuses = [
        record["body"]["status"]
        for record in records
        if record["path"].startswith("/plan-items/")
    ]
    assert sorted(statuses) == ["asked"] * 2 + ["skipped"] * 8


async def test_ending_in_the_closing_round_counts_as_completed(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    while not interview.flow.is_closing:
        await reply(interview, "I built it myself.")
    interview.runner.on_end_requested()
    records = await interview.finish()
    assert records[-1]["body"]["end_reason"] == "completed"
    assert "Goodbye" in bodies(records, "/turns")[-1]["text"]


async def test_ending_during_the_decision_keeps_the_answer(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    interview.caller.is_stuck = True
    interview.say("I started with React.")
    await interview.until(lambda: bool(interview.caller.inputs))
    interview.runner.on_end_requested()
    records = await interview.finish()
    assert answers(records) == ["I started with React."]
    assert records[-1]["body"]["end_reason"] == "candidate_ended"


async def test_ending_during_a_handover_asks_nothing_more(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    """End is pressed while the agent speaks, so its question was never asked."""
    interview = await start(sample_plan, lambda _: decide())
    original = interview.runner._say
    pressed = False

    async def say(text: Any) -> Any:
        nonlocal pressed
        if "our technical interviewer" in str(text) and not pressed:
            pressed = True
            interview.runner.on_end_requested()
        return await original(text)

    interview.runner._say = say
    while not pressed:
        await reply_or_end(interview, "I built it myself.")
    records = await interview.finish()
    asked = {question["plan_item_id"] for question in bodies(records, "/questions")}
    marked = {
        record["path"].removeprefix("/plan-items/")
        for record in records
        if record["path"].startswith("/plan-items/")
        and record["body"]["status"] == "asked"
    }
    assert marked == asked
    assert answers(records) == ["I built it myself."] * len(asked)
    assert is_line(bodies(records, "/turns")[-1]["text"], Line.ENDED_BY_CANDIDATE)


async def reply_or_end(interview: Interview, text: str) -> None:
    waits = interview.waits
    interview.say(text)
    task = interview.task
    assert task is not None
    await interview.until(
        lambda: task.done() or (interview.waits > waits and interview.waiting)
    )


async def test_closing_the_page_after_end_does_not_wait_for_a_rejoin(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())
    interview.runner.on_end_requested()
    interview.runner.on_candidate_left()
    records = await interview.finish()
    assert records[-1]["body"]["end_reason"] == "candidate_ended"
    events = [event["category"] for event in bodies(records, "/events")]
    assert "candidate_disconnected" not in events


async def test_end_stops_the_current_speech(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = await start(sample_plan, lambda _: decide())

    class Speech:
        interrupted = False

        def interrupt(self) -> None:
            self.interrupted = True

    speech = Speech()
    interview.runner._speech = speech
    interview.runner.on_end_requested()
    assert speech.interrupted
    await interview.finish()
