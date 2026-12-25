import json
from decimal import Decimal as D

import pytest

from src.ai.config import ai_settings
from src.background_jobs.exceptions import JobFailedError
from src.gd_evaluations import tasks, utils
from src.gd_evaluations.constants import (
    HIDDEN_FROM_AI,
    INSTRUCTIONS,
    STANDARD_WEIGHTS,
    Competency,
    Confidence,
)
from src.gd_evaluations.schemas import SuggestedAssessment
from tests.gd_evaluations.helpers import Script

SAID = "Offices cost a lot, but new people learn much faster when others sit near them"
PLAN = {"rounds": [{"type": "group_discussion", "topic": "Office?", "brief": ""}]}


def build():
    script = Script()
    script.say("m", "Welcome everyone.", phase="gd_opening", is_fixed=True)
    script.say("a", "Remote work saves money for everyone.")
    script.say("candidate", SAID, long_pauses=4)
    return script.build()


def answer(scores=None, *, quote="new people learn much faster", turn="t3", **extra):
    scores = scores or dict.fromkeys(Competency, 4)
    return SuggestedAssessment.model_validate(
        {
            "competencies": [
                {
                    "competency": code,
                    "score": score,
                    "anchor": 5,
                    "rationale": "One. Two. Three.",
                    "evidence": [{"turn": turn, "quote": quote, "why": "A reason"}],
                }
                for code, score in scores.items()
            ],
            "strengths": [],
            "improvements": [],
            "notable_moments": [],
        }
        | extra
    )


@pytest.fixture
def ask(monkeypatch):
    """Answers in turn. Remembers what was asked for, and what was saved."""
    calls, saved = [], []

    def use(*answers):
        waiting = list(answers)

        async def generate(_type, *, content, **options):
            calls.append((json.loads(content), options))
            result = waiting.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

        async def save_pass(_session, _id, checked):
            saved.append(checked)

        class Session:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                return None

            async def commit(self):
                return None

        monkeypatch.setattr(tasks, "generate", generate)
        monkeypatch.setattr(tasks.service, "save_pass", save_pass)
        monkeypatch.setattr(tasks, "async_session_factory", Session)
        return calls, saved

    return use


def make_task(rubric):
    discussion = build()
    facts = utils.measure(discussion)
    return tasks.Task(
        content=tasks.describe(discussion, facts, rubric, PLAN),
        lines=tasks.number_lines(discussion),
        organisation_id=None,
        model="some-model",
    )


# What the AI may read


def test_the_ai_gets_a_first_name_and_no_fluency(rubric):
    content = make_task(rubric).content
    assert content["candidate"] == "Rahul"
    told = {fact["fact"] for fact in content["facts"]}
    assert told
    assert not told & HIDDEN_FROM_AI
    assert content["turns"][2]["role"] == "candidate"
    assert [turn["turn"] for turn in content["turns"]] == ["t1", "t2", "t3"]
    # Nothing that could identify them or a row in the database
    assert "l2" not in json.dumps(content["turns"])


def test_the_rubric_is_complete(rubric):
    assert {one["code"] for one in rubric.competencies} == set(Competency)
    assert {
        one["code"]: one["weight"] for one in rubric.competencies
    } == STANDARD_WEIGHTS
    assert sum(STANDARD_WEIGHTS.values()) == 100
    for one in rubric.competencies:
        assert set(one["anchors"]) == {"1", "3", "5"}
    for word in ("accent", "stammering", "gender"):
        assert word in " ".join(rubric.not_scored).lower()
    assert "never_scored" in INSTRUCTIONS


# Evidence


def check(quote, turn="t3"):
    lines = tasks.number_lines(build())
    passed = tasks.check_pass(answer(quote=quote, turn=turn), lines, list(Competency))
    return passed.competencies[Competency.CONTENT].evidence


def test_a_quote_must_be_in_the_turn_of_the_candidate():
    assert check("new people  learn much faster")[0].line_id == "l2"
    assert check('"Offices cost a lot"')[0].quote == "Offices cost a lot"
    assert check("new people learn slower") == []
    # Said by someone else, a turn that does not exist, and nothing at all
    assert check("Remote work saves money", "t2") == []
    assert check("Offices cost a lot", "t9") == []
    assert check("") == []


def test_a_long_quote_is_cut_and_stays_true():
    script = Script()
    script.say("candidate", " ".join(f"word{n}" for n in range(60)))
    lines = tasks.number_lines(script.build())
    long = " ".join(f"word{n}" for n in range(40))
    passed = tasks.check_pass(answer(quote=long, turn="t1"), lines, list(Competency))
    kept = passed.competencies[Competency.CONTENT].evidence[0].quote
    assert len(kept.split()) == 25


def test_nothing_personal_or_about_speech_is_kept():
    lines = tasks.number_lines(build())
    passed = tasks.check_pass(
        answer(
            strengths=["Clear examples", "A neutral accent", "Was honest", " ", "B"],
            improvements=["Fewer filler words", "Invite others"],
            notable_moments=[
                {"turn": "t3", "title": "Good reason", "why": "New idea"},
                {"turn": "t2", "title": "His stammer", "why": "x"},
                {"turn": "t77", "title": "Nowhere", "why": "x"},
            ],
        ),
        lines,
        list(Competency),
    )
    assert "A neutral accent" not in passed.strengths
    assert passed.strengths[0] == "Clear examples"
    assert passed.improvements == ["Invite others"]
    assert [m.line_id for m in passed.notable_moments] == ["l2"]
    # Two sentences at most
    assert passed.competencies[Competency.CONTENT].rationale == "One. Two."


async def test_without_evidence_it_is_asked_once_more(rubric, ask):
    calls, saved = ask(
        answer(quote="never said"), answer(), answer(quote="never said"), answer()
    )
    passes = await tasks.run_passes(make_task(rubric), "id", [])
    assert len(passes) == 2
    assert len(calls) == 4
    assert all(one.competencies[code].evidence for one in passes for code in Competency)
    assert len(saved) == 2


async def test_only_the_unproven_ones_are_asked_again(rubric, ask):
    first = answer()
    first.competencies[0].evidence[0].quote = "never said"
    again = answer({Competency.CONTENT: 2}, quote="still not said")
    # The first pass repeats its question before the second one starts
    calls, _ = ask(first, again, answer())
    passes = await tasks.run_passes(make_task(rubric), "id", [])
    asked = [content.get("assess_only") for content, _ in calls]
    assert asked == [None, ["content"], None]
    unproven = next(
        one for one in passes if not one.competencies[Competency.CONTENT].evidence
    )
    # The first answer stays, and a person has to look at it
    assert unproven.competencies[Competency.CONTENT].score == 4
    row = join(passes[:1] if passes[0] is unproven else passes[1:])
    assert row.confidence is Confidence.LOW
    assert row.needs_review


async def test_a_missing_competency_is_not_made_up(rubric, ask):
    few = {code: 4 for code in list(Competency)[1:]}
    ask(answer(few), answer(few), answer(few), answer(few))
    with pytest.raises(JobFailedError) as failed:
        await tasks.run_passes(make_task(rubric), "id", [])
    assert failed.value.can_retry


# Passes that disagree


def join(passes, metric=None, code=Competency.CONTENT):
    return tasks.join_competency(code, passes, metric, 15, {"5": "Best"})


def scores(**changed):
    return {code: changed.get(code, 4) for code in Competency}


async def test_a_third_pass_decides_only_what_is_disputed(rubric, ask):
    calls, saved = ask(
        answer(scores(content=2)),
        answer(scores(content=5, clarity=3)),
        answer({Competency.CONTENT: 4}),
    )
    passes = await tasks.run_passes(make_task(rubric), "id", [])
    assert calls[-1][0]["assess_only"] == ["content"]
    assert saved[-1].is_third
    disputed = join(passes)
    assert sorted(disputed.ai_scores) == [2, 4, 5]
    assert disputed.ai_score == D(4)
    assert disputed.needs_review
    assert disputed.confidence is Confidence.LOW
    agreed = join(passes, code=Competency.CLARITY)
    assert agreed.ai_score == D("3.5")
    assert not agreed.needs_review


async def test_a_new_try_pays_only_for_what_is_missing(rubric, ask):
    calls, saved = ask(answer(), RuntimeError("lost"))
    with pytest.raises(RuntimeError):
        await tasks.run_passes(make_task(rubric), "id", [])
    assert len(calls) == 2
    assert len(saved) == 1
    again, _ = ask(answer())
    before = len(again)
    assert len(await tasks.run_passes(make_task(rubric), "id", saved)) == 2
    assert len(again) - before == 1


async def test_the_chosen_model_is_used(rubric, ask):
    calls, _ = ask(answer(), answer())
    await tasks.run_passes(make_task(rubric), "id", [])
    assert {options["model"] for _, options in calls} == {"some-model"}
    assert ai_settings.OPEN_AI_MODEL


def test_a_competency_joins_ai_and_facts():
    lines = tasks.number_lines(build())
    wanted = list(Competency)
    first = tasks.check_pass(answer(scores(content=4)), lines, wanted)
    second = tasks.check_pass(
        answer(scores(content=5), quote="Offices cost a lot"), lines, wanted
    )
    row = join([first, second], D(2))
    assert (row.ai_score, row.metric_score, row.score) == (D("4.5"), D(2), D("3.5"))
    assert [item["quote"] for item in row.evidence] == [
        "new people learn much faster",
        "Offices cost a lot",
    ]
    assert row.anchor == "Best"
