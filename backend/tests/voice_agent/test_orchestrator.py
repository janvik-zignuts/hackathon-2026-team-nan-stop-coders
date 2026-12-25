import itertools
import uuid
from collections.abc import Callable
from typing import Any

import pytest

from tests.voice_agent.conftest import FakeClock
from voice_agent import lines
from voice_agent.contract import Decision, EndReason, LivePlan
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
    SaveAnswer,
    Say,
    Speak,
)

Decide = Callable[..., Decision]


def uid(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, name))


def agent(
    name: str, role: str = "hr", skills: list[str] | None = None
) -> dict[str, Any]:
    return {
        "agent_id": uid(name),
        "role_type": role,
        "display_name": name,
        "voice": "",
        "tone": "neutral",
        "strictness": "medium",
        "focus_skills": skills or [],
        "instructions": "",
    }


def item(
    name: str, ord_: int, mandatory: bool = False, **values: Any
) -> dict[str, Any]:
    return {
        "plan_item_id": uid(name),
        "ord": ord_,
        "source": values.get("source", "bank"),
        "text": name,
        "skill": values.get("skill", "general"),
        "difficulty": "easy",
        "is_mandatory": mandatory,
        "time_limit_s": values.get("limit"),
    }


def round_(
    ord_: int, lead: str, items: list[dict[str, Any]], **values: Any
) -> dict[str, Any]:
    return {
        "round_id": uid(f"round{ord_}"),
        "ord": ord_,
        "name": f"Round {ord_}",
        "type": values.get("type", "conversation"),
        "lead_agent_id": uid(lead),
        "panel_agent_ids": [uid(name) for name in values.get("panel", [])],
        "duration_s": values.get("duration", 600),
        "target_questions": values.get("target", 10),
        "max_followups": values.get("followups", 2),
        "items": items,
        "probe_topics": values.get("probes", []),
    }


def make_plan(
    agents: list[dict[str, Any]], rounds: list[dict[str, Any]], **values: Any
) -> LivePlan:
    return LivePlan.model_validate(
        {
            "contract_version": 2,
            "interview_id": uid("interview"),
            "mode": values.get("mode", "hiring"),
            "language": "en",
            "candidate": {"first_name": "Rahul"},
            "company_blurb": None,
            "settings": {
                "total_duration_s": values.get("total", 1800),
                "answer_time_limit_s": values.get("answer_limit", 150),
                "silence_prompt_s": [12, 30],
                "hint_policy": values.get("hints", "none"),
            },
            "agents": agents,
            "rounds": rounds,
        }
    )


class Interview:
    """Runs an orchestrator and keeps every command it gave."""

    def __init__(self, plan: LivePlan, clock: FakeClock) -> None:
        ids = itertools.count()
        self.clock = clock
        self.flow = Orchestrator(plan, clock=clock, new_id=lambda: uid(f"q{next(ids)}"))
        self.log: list[Command] = []
        self.last: list[Command] = []

    def run(self, commands: list[Command]) -> list[Command]:
        self.last = commands
        self.log += commands
        self.flow.on_listening()
        return commands

    def start(self) -> list[Command]:
        return self.run(self.flow.start())

    def answer(self, decision: Decision, text: str = "I did it.") -> list[Command]:
        return self.run(self.flow.on_answer(text, decision))

    def silence(self) -> list[Command]:
        return self.run(self.flow.on_silence())

    def all[T](self, kind: type[T]) -> list[T]:
        return [command for command in self.log if isinstance(command, kind)]

    def now[T](self, kind: type[T]) -> list[T]:
        return [command for command in self.last if isinstance(command, kind)]

    @property
    def asked(self) -> list[str]:
        return [ask.question.text for ask in self.all(Ask)]

    @property
    def said(self) -> list[Line]:
        return [c.line for c in self.last if isinstance(c, Say | Lead)]


@pytest.fixture
def start(clock: FakeClock) -> Callable[[LivePlan], Interview]:
    def build(plan: LivePlan) -> Interview:
        interview = Interview(plan, clock)
        interview.start()
        return interview

    return build


Start = Callable[[LivePlan], Interview]


def one_round(items: list[dict[str, Any]], **values: Any) -> LivePlan:
    keys = ("mode", "hints", "total", "answer_limit")
    settings = {key: values.pop(key) for key in keys if key in values}
    return make_plan(
        [agent("Ananya")], [round_(1, "Ananya", items, **values)], **settings
    )


# Order and limits


def test_mandatory_items_come_first_in_their_order(
    start: Start, decide: Decide
) -> None:
    interview = start(
        one_round([item("a", 1), item("b", 2, True), item("c", 3), item("d", 4, True)])
    )
    for _ in range(4):
        interview.answer(decide())
    assert interview.asked == ["b", "d", "a", "c"]
    assert interview.flow.is_closing


def test_target_count_stops_the_round_and_skips_the_rest(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item(n, i) for i, n in enumerate("abc")], target=2))
    interview.answer(decide())
    interview.answer(decide())
    assert interview.asked == ["a", "b"]
    assert [(m.plan_item_id, m.status) for m in interview.all(MarkItem)] == [
        (uid("a"), "asked"),
        (uid("b"), "asked"),
        (uid("c"), "skipped"),
    ]


def test_skipped_mandatory_items_are_logged(start: Start, decide: Decide) -> None:
    interview = start(one_round([item("a", 1, True), item("b", 2, True)], target=1))
    interview.answer(decide())
    assert "mandatory_items_skipped" in [e.category for e in interview.now(LogEvent)]


def test_round_time_finishes_the_current_item_then_moves_on(
    start: Start, decide: Decide
) -> None:
    plan = make_plan(
        [agent("Ananya")],
        [
            round_(1, "Ananya", [item("a", 1), item("b", 2)], duration=100),
            round_(2, "Ananya", [item("c", 1)]),
        ],
    )
    interview = start(plan)
    interview.clock.advance(101)
    interview.answer(decide(action="follow_up", follow_up="More?"))
    assert interview.asked == ["a", "More?"]
    interview.answer(decide())
    assert interview.asked == ["a", "More?", "c"]


def test_total_time_goes_to_closing_and_ends_with_time_up(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)], total=300))
    interview.clock.advance(301)
    interview.answer(decide(action="follow_up", follow_up="More?"))
    assert interview.asked == ["a"]
    assert Line.TIME_UP_CLOSING in interview.said
    interview.answer(decide(), "No, thank you.")
    assert interview.now(End) == [End("completed", "time_up")]  # type: ignore[arg-type]


def test_follow_ups_stop_at_the_limit(start: Start, decide: Decide) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)], followups=2))
    follow_up = decide(action="follow_up", follow_up="Why?")
    for _ in range(3):
        interview.answer(follow_up)
    assert interview.asked == ["a", "Why?", "Why?", "b"]


def test_long_answers_are_wrapped_up_instead_of_followed_up(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)], answer_limit=60))
    interview.clock.advance(61)
    interview.answer(decide(action="follow_up", follow_up="Why?"))
    assert Line.WRAP_UP in interview.said
    assert interview.asked == ["a", "b"]


def test_item_time_limit_covers_its_follow_ups(start: Start, decide: Decide) -> None:
    interview = start(one_round([item("a", 1, limit=60), item("b", 2)]))
    follow_up = decide(action="follow_up", follow_up="Why?")
    interview.clock.advance(40)
    interview.answer(follow_up)
    interview.clock.advance(40)
    interview.answer(follow_up)
    assert interview.asked == ["a", "Why?", "b"]


# Records


def test_every_question_has_the_right_source_parent_and_agent(
    start: Start, decide: Decide
) -> None:
    plan = one_round(
        [item("a", 1, source="resume", skill="react"), item("b", 2, source="jd")],
        probes=["testing"],
    )
    interview = start(plan)
    interview.answer(decide(action="follow_up", follow_up="Why?"), "First.")
    interview.answer(decide(action="follow_up", follow_up="How?"), "Second.")
    interview.answer(decide(), "Third.")
    interview.answer(decide(), "Fourth.")
    interview.run(interview.flow.on_probe_ready("How do you test?"))
    interview.answer(decide(), "Fifth.")

    questions = [ask.question for ask in interview.all(Ask)]
    root = questions[0].question_id
    assert [(q.source, q.parent_question_id) for q in questions] == [
        ("resume", None),
        ("follow_up", root),
        ("follow_up", root),
        ("jd", None),
        ("probe", None),
    ]
    assert questions[0].plan_item_id == uid("a")
    assert questions[1].plan_item_id is None
    assert questions[1].skill == "react"
    assert {q.agent_id for q in questions} == {uid("Ananya")}
    assert len({q.question_id for q in questions}) == 5
    assert [(a.question_id, a.text) for a in interview.all(SaveAnswer)] == list(
        zip(
            [q.question_id for q in questions],
            ["First.", "Second.", "Third.", "Fourth.", "Fifth."],
            strict=True,
        )
    )


def test_side_turns_are_not_saved_as_the_answer(start: Start, decide: Decide) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.answer(decide("off_topic", "policy"), "Nice weather")
    interview.answer(decide("clarification", "policy"), "What do you mean?")
    assert interview.all(SaveAnswer) == []
    interview.answer(decide(), "Here it is.")
    assert [a.text for a in interview.all(SaveAnswer)] == ["Here it is."]


# Probes


def test_probe_only_when_round_time_remains(start: Start, decide: Decide) -> None:
    plan = one_round([item("a", 1)], probes=["testing"], duration=300)
    interview = start(plan)
    interview.answer(decide())
    assert interview.now(MakeProbe) == [MakeProbe("testing")]

    interview = start(plan)
    interview.clock.advance(290)
    interview.answer(decide())
    assert interview.now(MakeProbe) == []
    assert interview.flow.is_closing


def test_interview_continues_when_the_probe_cannot_be_written(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1)], probes=["testing"]))
    interview.answer(decide())
    assert interview.flow.on_answer("Hello?", decide()) == []
    interview.run(interview.flow.on_probe_ready(None))
    assert interview.flow.is_closing


# Speakers


def panel_plan() -> LivePlan:
    return make_plan(
        [
            agent("Ananya"),
            agent("Rohan", "technical", ["react"]),
            agent("Meera", "manager", ["Collaboration"]),
        ],
        [
            round_(1, "Ananya", [item("hello", 1)]),
            round_(
                2,
                "Rohan",
                [
                    item("hooks", 1, skill="react"),
                    item("team", 2, skill="collaboration"),
                    item("state", 3, skill="other"),
                ],
                panel=["Meera"],
            ),
        ],
    )


def test_handoffs_to_lead_and_matching_panel_agent(
    start: Start, decide: Decide
) -> None:
    interview = start(panel_plan())
    for _ in range(4):
        interview.answer(decide(action="follow_up"))
    assert [ask.question.agent_id for ask in interview.all(Ask)] == [
        uid("Ananya"),
        uid("Rohan"),
        uid("Meera"),
        uid("Rohan"),
    ]
    first, second, third = [str(handoff.line) for handoff in interview.all(HandOff)]
    assert "Rohan, our technical interviewer" in first or "Rohan now" in first
    assert "Meera, our hiring manager" in second or "Meera now" in second
    assert "Rohan" in third
    assert "interviewer" not in third


def test_each_agent_introduces_itself_once(start: Start, decide: Decide) -> None:
    interview = start(panel_plan())
    for _ in range(4):
        interview.answer(decide())
    greeting = interview.all(Say)[0].text
    assert "Rahul" in greeting
    assert "I'm Ananya, an AI interviewer" in greeting
    introductions = [c.text for c in interview.all(Lead) if c.line == "introduction"]
    assert len(introductions) == 2
    assert "Rohan" in introductions[0]
    assert "Meera" in introductions[1]


def test_the_candidate_cannot_change_the_speaker(start: Start, decide: Decide) -> None:
    interview = start(panel_plan())
    question = interview.flow.current_question
    interview.answer(
        decide("cross_agent_request", "policy", addressed=uid("Meera")),
        "Hey Meera, answer that for me",
    )
    assert [h.to_agent_id for h in interview.now(HandOff)] == [
        uid("Meera"),
        uid("Ananya"),
    ]
    assert interview.said[-1] == Line.CROSS_AGENT
    assert interview.now(LogEvent)[0].category == "cross_agent_request"
    assert interview.flow.current_agent.agent_id == uid("Ananya")
    assert interview.flow.current_question == question


@pytest.mark.parametrize("addressed", [None, "not-an-agent", uid("Ananya")])
def test_unknown_addressee_gets_a_reply_without_a_handoff(
    start: Start, decide: Decide, addressed: str | None
) -> None:
    interview = start(panel_plan())
    interview.answer(decide("cross_agent_request", "policy", addressed=addressed))
    assert interview.now(HandOff) == []
    assert interview.said == [Line.CROSS_AGENT_SELF]


def test_one_agent_never_hands_off(start: Start, decide: Decide) -> None:
    plan = make_plan(
        [agent("Ananya")],
        [round_(1, "Ananya", [item("a", 1)]), round_(2, "Ananya", [item("b", 1)])],
    )
    interview = start(plan)
    interview.answer(decide())
    assert Line.NEXT_PART in interview.said
    interview.answer(decide())
    interview.answer(decide(), "No, that's all.")
    assert interview.all(HandOff) == []
    assert interview.now(End) == [End("completed", "completed")]  # type: ignore[arg-type]


def test_five_agents_each_lead_a_round(start: Start, decide: Decide) -> None:
    roles = ["hr", "technical", "manager", "culture", "domain_expert"]
    plan = make_plan(
        [agent(role, role) for role in roles],
        [round_(n, role, [item(f"q{role}", 1)]) for n, role in enumerate(roles, 1)],
    )
    interview = start(plan)
    for _ in roles:
        interview.answer(decide())
    assert [ask.question.agent_id for ask in interview.all(Ask)] == [
        uid(r) for r in roles
    ]
    assert len(interview.all(HandOff)) == 4


def test_coding_rounds_are_skipped(start: Start, decide: Decide) -> None:
    plan = make_plan(
        [agent("Ananya"), agent("Rohan", "technical")],
        [
            round_(1, "Rohan", [item("code", 1)], type="coding"),
            round_(2, "Ananya", [item("talk", 1)]),
        ],
    )
    interview = start(plan)
    assert interview.asked == ["talk"]
    assert interview.all(HandOff) == []
    assert interview.now(LogEvent)[0].category == "coding_round_skipped"
    assert interview.now(MarkItem)[0].status == "skipped"


# Guardrails


@pytest.mark.parametrize(
    "category", ["answer_request", "manipulation", "score_request", "off_topic"]
)
def test_policy_lines_keep_the_same_question(
    start: Start, decide: Decide, category: str
) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)]))
    question = interview.flow.current_question
    interview.answer(decide(category, "policy"))
    assert interview.said == [lines.POLICY_LINES[category]]  # type: ignore[index]
    assert interview.now(LogEvent)[0].category == category
    assert interview.flow.current_question == question


def test_one_nudge_per_item_in_practice_mode_only(start: Start, decide: Decide) -> None:
    items = [item("a", 1), item("b", 2)]
    ask_for_answer = decide("answer_request", "policy")

    interview = start(one_round(items, mode="practice", hints="one_nudge"))
    interview.answer(ask_for_answer)
    assert [s.kind for s in interview.now(Speak)] == ["nudge"]
    assert interview.now(LogEvent)[0].detail == "Nudge given"
    interview.answer(ask_for_answer)
    assert interview.now(Speak) == []
    interview.answer(decide())
    interview.answer(ask_for_answer)
    assert [s.kind for s in interview.now(Speak)] == ["nudge"]

    interview = start(one_round(items, mode="hiring", hints="one_nudge"))
    interview.answer(ask_for_answer)
    assert interview.now(Speak) == []


def test_second_abusive_turn_ends_the_interview(start: Start, decide: Decide) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)]))
    interview.answer(decide("abusive", "policy"))
    assert interview.now(End) == []
    interview.answer(decide())
    interview.answer(decide("abusive", "policy"))
    assert interview.now(End) == [End("completed", "abusive")]  # type: ignore[arg-type]
    assert interview.flow.has_ended
    assert interview.flow.on_answer("Sorry", decide()) == []


def test_endless_side_turns_move_on(start: Start, decide: Decide) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)]))
    for _ in range(6):
        interview.answer(decide("off_topic", "policy"))
    assert interview.asked == ["a", "b"]


@pytest.mark.parametrize("category", ["answer", "distress"])
def test_distress_can_end_until_another_day(
    start: Start, decide: Decide, category: str
) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.answer(decide("distress", "policy"), "I'm panicking")
    interview.answer(decide(category), "Can we continue another day?")
    assert interview.now(End) == [  # type: ignore[comparison-overlap]
        End("completed", "candidate_paused")  # type: ignore[arg-type]
    ]


def test_distress_pause_then_continue_repeats_the_question(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.answer(decide("distress", "policy"), "I'm panicking")
    interview.answer(decide(), "A short pause please")
    assert interview.said == [Line.PAUSED]
    assert interview.flow.silence_timeout() == 90
    interview.answer(decide(), "Okay, I'm ready")
    assert [s.kind for s in interview.now(Speak)] == ["repeat"]
    assert interview.all(SaveAnswer) == []


# Silence


def test_silence_offers_to_repeat_once_and_then_moves_on(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)]))
    assert interview.flow.silence_timeout() == 12
    interview.silence()
    assert interview.said == [Line.OFFER_REPEAT]
    # 30 seconds in total
    assert interview.flow.silence_timeout() == 18
    interview.silence()
    assert interview.said == [Line.MOVE_ON]
    assert interview.asked == ["a", "b"]
    assert interview.flow.silence_timeout() == 12
    # The unanswered question stays without an answer
    assert interview.all(SaveAnswer) == []


@pytest.mark.parametrize("reply", ["Yes please", "What do you mean by that?"])
def test_there_is_never_a_second_offer_on_one_question(
    start: Start, decide: Decide, reply: str
) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)]))
    interview.silence()
    interview.answer(decide("clarification", "policy"), reply)
    # They have heard the question again, so they get the full time
    assert interview.flow.silence_timeout() == 30
    interview.silence()
    assert interview.said == [Line.MOVE_ON]
    assert interview.asked == ["a", "b"]


@pytest.mark.parametrize("reply", ["No.", "No, I'm just thinking", "No thanks, I'm good"])
def test_declining_the_offer_is_not_an_answer(
    start: Start, decide: Decide, reply: str
) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.silence()
    assert interview.flow.needs_no_decision(reply)
    interview.answer(decide(), reply)
    assert interview.last == []


@pytest.mark.parametrize(
    "reply", ["No, I have not used it", "Yes, I used it for two years"]
)
def test_an_answer_after_the_offer_is_saved(
    start: Start, decide: Decide, reply: str
) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.silence()
    assert not interview.flow.needs_no_decision(reply)
    interview.answer(decide(), reply)
    assert [a.text for a in interview.all(SaveAnswer)] == [reply]


def test_looking_ahead_changes_nothing(start: Start, decide: Decide) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)]))
    assert interview.flow.next_planned_question() == "b"
    assert interview.flow.next_planned_question() == "b"
    assert interview.flow.current_question is not None
    assert interview.flow.current_question.text == "a"
    interview.answer(decide())
    assert interview.asked == ["a", "b"]
    assert interview.flow.next_planned_question() is None


def test_the_model_acknowledges_only_when_it_chose_to_go_on(
    start: Start, decide: Decide
) -> None:
    items = [item("a", 1), item("b", 2), item("c", 3)]
    interview = start(one_round(items, followups=0))
    interview.answer(decide())
    assert interview.now(Lead)[0].by_model
    assert not interview.flow.allows_follow_up
    # Its words belong to the follow-up, which was refused
    interview.answer(decide(action="follow_up", follow_up="Why?"))
    assert not interview.now(Lead)[0].by_model


def test_a_wording_is_never_used_twice_in_a_row() -> None:
    picker = lines.LinePicker()
    for line in (Line.OFFER_REPEAT, Line.ACKNOWLEDGE):
        said = [picker.pick(line) for _ in range(30)]
        assert all(a != b for a, b in zip(said, said[1:], strict=False))
    assert all(4 <= len(variants) <= 5 for variants in lines.VARIANTS.values())
    assert set(lines.VARIANTS) == set(Line)


def test_yes_after_the_repeat_offer_repeats_the_question(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.silence()
    interview.answer(decide(), "Yes please")
    assert [s.kind for s in interview.now(Speak)] == ["repeat"]
    assert interview.all(SaveAnswer) == []


def test_silence_during_a_pause_ends_after_two_prompts(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.answer(decide("distress", "policy"))
    interview.answer(decide(), "Give me a minute")
    interview.silence()
    assert interview.said == [Line.PAUSE_CHECK]
    interview.silence()
    assert interview.now(End)[0].reason == "candidate_paused"


# Closing


def test_closing_answers_questions_then_says_goodbye(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.answer(decide())
    assert interview.said == [Line.ACKNOWLEDGE, Line.CLOSING_QUESTION]
    interview.answer(decide("off_topic", "policy"), "How big is the team?")
    assert [s.kind for s in interview.now(Speak)] == ["closing_answer"]
    interview.answer(decide("score_request", "policy"), "What's my score?")
    assert interview.said == [Line.SCORE_REQUEST]
    interview.answer(decide(), "No, that's all, thanks.")
    assert interview.said == [Line.GOODBYE]
    assert "Rahul" in interview.now(Say)[0].text
    assert interview.now(End) == [End("completed", "completed")]  # type: ignore[arg-type]


def test_closing_has_a_question_limit_and_ends_on_silence(
    start: Start, decide: Decide
) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.answer(decide())
    for _ in range(4):
        interview.answer(decide(), "What about holidays?")
    assert interview.flow.has_ended

    interview = start(one_round([item("a", 1)]))
    interview.answer(decide())
    interview.silence()
    assert interview.now(End)[0].reason == "completed"


def test_abort_marks_items_and_ends_once(start: Start) -> None:
    interview = start(one_round([item("a", 1), item("b", 2)]))
    interview.run(interview.flow.abort("candidate_left"))  # type: ignore[arg-type]
    assert [m.status for m in interview.now(MarkItem)] == ["asked", "skipped"]
    assert interview.now(End) == [End("completed", "candidate_left")]  # type: ignore[arg-type]
    assert interview.flow.abort("error") == []  # type: ignore[arg-type]


def test_the_sample_interview_runs_to_the_end(
    sample_plan: LivePlan, start: Start, decide: Decide
) -> None:
    interview = start(sample_plan)
    for _ in range(40):
        if interview.flow.has_ended:
            break
        if interview.now(MakeProbe):
            interview.run(interview.flow.on_probe_ready("How do you test?"))
        elif interview.flow.is_closing:
            interview.answer(decide(), "No, thanks.")
        else:
            interview.answer(decide())
    assert interview.now(End)[0].reason == "completed"
    # Ten plan items and two probes
    assert len(interview.all(Ask)) == 12
    assert len(interview.all(MarkItem)) == 10
    assert {ask.question.agent_id for ask in interview.all(Ask)} == {
        a.agent_id for a in sample_plan.agents
    }


@pytest.mark.parametrize("reason", list(EndReason))
def test_only_a_system_error_is_a_failure(start: Start, reason: EndReason) -> None:
    interview = start(one_round([item("a", 1)]))
    interview.run(interview.flow.abort(reason))
    expected = "failed" if reason is EndReason.ERROR else "completed"
    assert interview.now(End)[0].status == expected
