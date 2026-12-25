from decimal import Decimal as D

import pytest

from src.gd_evaluations import utils
from src.gd_evaluations.constants import Band, Confidence, Coverage


@pytest.mark.parametrize(
    ("scores", "joined"), [([4, 4], "4"), ([3, 4], "3.5"), ([1, 4, 3], "3")]
)
def test_passes_become_one_score(scores, joined):
    assert utils.join_passes(scores) == D(joined)


def test_only_more_than_one_point_is_a_disagreement():
    assert not utils.is_far_apart([3, 4])
    assert utils.is_far_apart([2, 4])


def test_ai_and_metrics_are_combined():
    assert utils.combine(D(4), D(2)) == D("3.2")
    assert utils.combine(D(4), None) == D(4)
    # Half up: 0.6 x 3.5 + 0.4 x 3 = 3.3, and 0.6 x 3.5 + 0.4 x 2.9 = 3.26
    assert utils.combine(D("3.5"), D("2.9")) == D("3.3")
    assert utils.combine(D(5), D(5)) == D(5)


def test_the_weights_decide():
    assert utils.average([(D(5), 75), (D(1), 25)]) == D(4)
    assert utils.average([(D(5), 0), (D(2), 100)]) == D(2)
    with pytest.raises(ValueError, match="weights"):
        utils.average([(D(5), 0)])


@pytest.mark.parametrize(
    ("overall", "band"),
    [
        ("5", Band.STRONG),
        ("4.0", Band.STRONG),
        ("3.9", Band.GOOD),
        ("3.0", Band.GOOD),
        ("2.9", Band.DEVELOPING),
        ("2.0", Band.DEVELOPING),
        ("1.9", Band.NEEDS_IMPROVEMENT),
        ("1", Band.NEEDS_IMPROVEMENT),
    ],
)
def test_bands(overall, band):
    assert utils.find_band(D(overall)) is band


def test_the_mark_uses_the_scale_of_the_other_marks():
    assert [utils.to_mark(D(x)) for x in ("1", "3.7", "5")] == [20, 74, 100]


def test_confidence_of_a_competency():
    assert utils.rate_confidence([4, 4], 2) is Confidence.HIGH
    assert utils.rate_confidence([4, 3], 2) is Confidence.MEDIUM
    assert utils.rate_confidence([4, 4], 1) is Confidence.MEDIUM
    assert utils.rate_confidence([4, 4], 0) is Confidence.LOW
    assert utils.rate_confidence([2, 5, 4], 3) is Confidence.LOW


def test_overall_confidence():
    high, low = Confidence.HIGH, Confidence.LOW
    assert utils.rate_overall_confidence([high] * 8, []) is high
    assert (
        utils.rate_overall_confidence([high] * 8, [Coverage.ENDED_EARLY])
        is Confidence.MEDIUM
    )
    assert utils.rate_overall_confidence([high] * 7 + [low], []) is Confidence.MEDIUM
    assert utils.rate_overall_confidence([high] * 5 + [low] * 3, []) is low
