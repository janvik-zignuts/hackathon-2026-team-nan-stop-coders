"""How a discussion counts in the score of the interview round."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from src.gd_evaluations.constants import STANDARD_WEIGHTS, Competency
from src.group_discussions.schemas import DiscussionSetup
from src.reports import utils
from src.reports.constants import ScoreStatus
from src.reports.utils import (
    ApplicationFacts,
    AttemptFacts,
    DiscussionFact,
    SkillTally,
)


def score(discussion=None, *, interview=60, marked=True, not_asked=0):
    step = SimpleNamespace(
        id="s",
        kind="interview",
        name="Interview",
        weight=100,
        pass_mark=65,
        content={},
        interview_setup=None,
    )
    facts = ApplicationFacts(
        attempts=[AttemptFacts("a", "s", 1, "submitted")],
        tallies={
            "a": [
                SkillTally(
                    "k", 1, int(marked), interview, 1 if marked else 0, interview, ""
                )
            ]
        },
        not_asked={"a": not_asked} if not_asked else {},
    )
    if discussion is not None:
        facts.discussions["a"] = discussion
    return utils.calculate_score(facts, [step], [])


def test_without_a_discussion_nothing_changes():
    result = score()
    assert (result.total, result.steps[0].parts) == (60, None)
    assert result.steps[0].below_pass_mark


def test_the_weight_decides_and_the_pass_mark_uses_the_result():
    result = score(DiscussionFact(weight=20, mark=90))
    assert result.total == 66
    assert not result.steps[0].below_pass_mark
    parts = result.steps[0].parts
    assert (parts.interview, parts.discussion, parts.discussion_weight) == (60, 90, 20)


@pytest.mark.parametrize("has_failed", [False, True])
def test_a_missing_score_is_never_a_part_of_a_total(has_failed):
    result = score(DiscussionFact(weight=20, mark=None, has_failed=has_failed))
    assert result.status == ScoreStatus.INCOMPLETE
    assert (result.total, result.steps[0].score) == (None, None)
    # HR can still see what the interview gave
    assert result.steps[0].parts.interview == 60


def test_a_good_discussion_does_not_replace_unmarked_answers():
    assert score(DiscussionFact(20, 90), marked=False).total is None
    assert score(DiscussionFact(20, 90), not_asked=1).total is None


# The setup of HR


def test_older_setups_still_load():
    setup = DiscussionSetup.model_validate({"topic_source": "choose_at_plan"})
    assert (setup.round_weight, setup.competency_weights) == (20, None)


def test_own_weights_must_be_complete_and_add_up():
    weights = dict(STANDARD_WEIGHTS)
    assert DiscussionSetup(competency_weights=weights).competency_weights == weights
    with pytest.raises(ValidationError, match="add up to 100"):
        DiscussionSetup(competency_weights=weights | {Competency.CONTENT: 20})
    del weights[Competency.CONTENT]
    with pytest.raises(ValidationError, match="every competency"):
        DiscussionSetup(competency_weights=weights)
    with pytest.raises(ValidationError):
        DiscussionSetup(competency_weights={"accent": 100})
    with pytest.raises(ValidationError):
        DiscussionSetup(round_weight=51)
