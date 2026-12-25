from decimal import Decimal

import pytest

from src.gd_evaluations import utils
from src.gd_evaluations.constants import (
    SCALES,
    Competency,
    Coverage,
    Metric,
    Unit,
)
from tests.gd_evaluations.helpers import Script

SPEECH = "I think offices still matter because new people learn a lot faster there"


def facts(discussion):
    return {fact.name: fact for fact in utils.measure(discussion)}


def talk(script, own=3, others=2, own_seconds=20, other_seconds=20):
    """The others speak in turn, and then the candidate."""
    for _ in range(own):
        for who in ("a", "b", "c")[:others]:
            script.say(who, "Travel takes time and money.", other_seconds)
        script.say("candidate", SPEECH, own_seconds)


def share_score(own_seconds, other_seconds=20):
    script = Script()
    talk(script, own_seconds=own_seconds, other_seconds=other_seconds)
    return facts(script.build())[Metric.SPEAKING_SHARE]


@pytest.mark.parametrize(
    ("own", "score"),
    # 2 x 20 seconds of others, and a target of 25 to 35 percent
    [(18, 5), (12, 4), (8, 3), (5, 2), (2, 1), (30, 4), (45, 3), (80, 2), (200, 1)],
)
def test_the_share_is_compared_with_the_target(own, score):
    assert share_score(own).score == score


def test_every_limit_of_every_scale():
    for name, scale in SCALES.items():
        step = 0.01 if scale.higher_is_better else -0.01
        for points, limit in zip((5, 4, 3, 2), scale.limits, strict=True):
            at = utils._scored(name, limit, Unit.COUNT, 99)
            assert at.score == points, name
            worse = utils._scored(name, limit - step, Unit.COUNT, 99)
            assert worse.score == points - 1, name


def test_without_enough_chances_there_is_no_score():
    for name, scale in SCALES.items():
        few = utils._scored(name, 1, Unit.COUNT, scale.min_opportunities - 1)
        assert few.score is None
        assert few.value == 1


def test_how_someone_speaks_is_never_scored():
    script = Script()
    talk(script)
    script.say(
        "candidate",
        "Um, uh, you know, I mean, basically yes it is so",
        60,
        long_pauses=9,
    )
    found = facts(script.build())
    for name in (Metric.WORDS_PER_MINUTE, Metric.FILLERS, Metric.LONG_PAUSES):
        assert found[name].value is not None
        assert found[name].score is None
        assert found[name].competency is None
        assert name not in SCALES
    assert found[Metric.LONG_PAUSES].value == 9


def test_pauses_that_were_not_measured_are_empty():
    script = Script()
    talk(script)
    assert facts(script.build())[Metric.LONG_PAUSES].value is None


def test_time_on_mute_lowers_the_target():
    def share(is_muted):
        script = Script()
        if is_muted:
            script.note("muted")
        script.say("a", SPEECH, 100)
        script.say("b", SPEECH, 100)
        if is_muted:
            script.note("unmuted")
        for _ in range(3):
            script.say("a", SPEECH, 20)
            script.say("candidate", SPEECH, 20)
        return facts(script.build())[Metric.SPEAKING_SHARE]

    muted, heard = share(True), share(False)
    assert muted.value == heard.value
    assert muted.score == 5
    assert heard.score < 5


def test_muted_from_the_start_and_until_the_end():
    script = Script()
    script.say("a", SPEECH, 30)
    script.note("unmuted")
    script.say("candidate", SPEECH, 30)
    script.note("muted")
    script.say("b", SPEECH, 40)
    muted = facts(script.build())[Metric.MUTED_TIME].value
    assert muted == pytest.approx(Decimal(70), abs=1)


def test_absences_that_overlap_count_once():
    script = Script()
    script.say("a", SPEECH, 10)
    start = script.now
    script.note("muted")
    script.note("paused")
    script.wait(20)
    script.note("resumed")
    script.note("unmuted")
    end = script.now
    absence = utils.find_absence(script.events, start, ["muted", "paused"])
    assert absence.seconds(start, end) == 20


def test_an_invitation_on_mute_is_not_counted():
    script = Script()
    talk(script)
    for _ in range(2):
        script.note("candidate_invited", "a:silence")
        script.say("candidate", SPEECH)
    script.note("muted")
    script.note("candidate_invited", "a:silence")
    script.wait(30)
    found = facts(script.build())
    assert found[Metric.INVITES].value == 2
    assert found[Metric.INVITE_RESPONSE].score == 5


def test_who_waits_to_be_asked():
    script = Script()
    for _ in range(4):
        script.say("a", SPEECH)
        script.note("candidate_invited", "a:silence")
        script.say("candidate", SPEECH)
    asked = facts(script.build())
    assert asked[Metric.SELF_STARTED].value == 0
    assert asked[Metric.SELF_STARTED].score == 1
    script = Script()
    talk(script, own=4)
    assert facts(script.build())[Metric.SELF_STARTED].score == 5


def test_the_opening_is_not_a_late_start():
    script = Script()
    script.say("m", "Welcome to this discussion.", 60, phase="gd_opening")
    script.say("a", SPEECH, 10)
    script.say("candidate", SPEECH, 10)
    script.say("b", SPEECH, 10)
    first = facts(script.build())[Metric.FIRST_CONTRIBUTION]
    assert first.value == pytest.approx(Decimal("10.4"))
    assert first.score == 5


def test_going_on_after_an_interruption():
    script = Script()
    for _ in range(2):
        script.say("candidate", SPEECH)
        script.note("cut_in", "a:candidate")
        script.say("a", SPEECH)
        script.say("candidate", SPEECH)
    # Among the others, which is not about the candidate
    script.note("cut_in", "a:b")
    found = facts(script.build())
    assert found[Metric.INTERRUPTED].value == 2
    assert found[Metric.POINT_CONTINUED].score == 5


def test_giving_up_after_an_interruption():
    script = Script()
    for _ in range(2):
        script.say("candidate", SPEECH)
        script.note("cut_in", "a:candidate")
        script.say("a", SPEECH, 70)
    assert facts(script.build())[Metric.POINT_CONTINUED].score == 1


def test_interruptions_made_are_a_share_of_what_was_heard():
    script = Script()
    for number in range(10):
        by = "candidate" if number < 8 else None
        script.say("a", SPEECH, interrupted_by=by)
        script.say("candidate", SPEECH)
    made = facts(script.build())[Metric.INTERRUPTIONS_MADE]
    assert (made.value, made.score) == (80, 1)


def test_building_on_others():
    script = Script()
    script.say("a", SPEECH)
    script.say("candidate", f"{SPEECH}, as Nandini said", id="x")
    script.say("candidate", SPEECH, id="y")
    script.say("candidate", SPEECH, id="z")
    found = facts(script.build(answered_in=["y", "y"]))
    assert found[Metric.BUILDS_ON_OTHERS].value == Decimal("66.67")
    assert found[Metric.ANSWERS].value == 2
    # Without the list of points it would look worse than it was
    lost = facts(script.build(has_ledger=False))
    assert lost[Metric.BUILDS_ON_OTHERS].score is None
    assert lost[Metric.POINTS].value is None


def test_typing_counts_like_speaking():
    script = Script()
    talk(script, own=1)
    script.say("candidate", SPEECH * 10, 0, is_typed=True)
    discussion = script.build()
    assert discussion.speech_seconds > 60
    assert facts(discussion)[Metric.TYPED].value == 1


def test_nothing_to_measure():
    assert utils.measure(Script().build()) == []


def test_each_competency_gets_the_average_of_its_facts():
    script = Script()
    talk(script, own=5)
    scores = utils.score_metrics(utils.measure(script.build(points=3)))
    # The AI alone judges these
    assert not {
        Competency.CONTENT,
        Competency.REASONING,
        Competency.CLARITY,
    } & set(scores)
    assert all(1 <= score <= 5 for score in scores.values())


# Enough to score


def limits(script, *, has_finished=True, is_abusive=False, **options):
    return utils.find_limits(
        script.build(**options), has_finished=has_finished, is_abusive=is_abusive
    )


def test_a_full_discussion_has_no_limits():
    script = Script()
    talk(script)
    assert limits(script) == ([], True)


def test_less_than_a_minute_is_not_enough():
    script = Script()
    talk(script, own_seconds=19)
    assert limits(script) == ([Coverage.LITTLE_SPEECH], False)


def test_two_turns_are_not_enough():
    script = Script()
    talk(script, own=2, own_seconds=40)
    script.say("candidate", "Yes, I agree.", 5)
    assert limits(script) == ([Coverage.FEW_TURNS], False)


def test_an_early_end_is_named():
    script = Script()
    talk(script)
    assert limits(script, has_finished=False) == ([Coverage.ENDED_EARLY], True)
    found, _ = limits(script, has_finished=False, is_abusive=True)
    assert found == [Coverage.ABUSIVE_END]


def test_long_on_mute_is_named():
    script = Script()
    talk(script)
    script.note("muted")
    script.say("a", SPEECH, 100)
    assert limits(script)[0] == [Coverage.MUTED_LONG]
