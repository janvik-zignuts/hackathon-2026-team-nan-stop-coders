"""From the choices of HR to the round in the plan. No database and no network."""

import itertools
from typing import Any

import pytest
from pydantic import ValidationError

from src.group_discussions import utils
from src.group_discussions.constants import VOICES
from src.group_discussions.schemas import DiscussionSetup
from voice_agent.contract import DiscussionRound, Stance


def make_setup(**changes: Any) -> DiscussionSetup:
    return DiscussionSetup.model_validate(
        {"topic_source": "fixed", "topic": "Is remote work better?"} | changes
    )


def build(setup: DiscussionSetup, **changes: Any) -> DiscussionRound:
    options: dict[str, Any] = {
        "minutes": 10,
        "taken_names": ["Rahul", "Priya"],
        "seed": "one",
        "has_extra_time": False,
    }
    return utils.build_round(setup, **(options | changes))


@pytest.mark.parametrize("count", [2, 3, 4, 5])
def test_standard_people_are_different_and_take_both_sides(count: int) -> None:
    round_ = build(make_setup(participant_count=count))
    assert round_.moderator is not None
    people = [round_.moderator, *round_.participants]
    assert len(round_.participants) == count
    assert len({one.display_name for one in people}) == count + 1
    assert len({one.voice for one in people}) == count + 1
    assert {Stance.FOR, Stance.AGAINST} <= {one.stance for one in round_.participants}


def test_every_voice_can_be_chosen_with_every_other() -> None:
    for first, second in itertools.permutations(VOICES, 2):
        round_ = build(make_setup(participants=[{"voice": first}, {"voice": second}]))
        assert [one.voice for one in round_.participants] == [
            VOICES[first].model,
            VOICES[second].model,
        ]


def test_nobody_is_called_like_the_candidate_or_an_interviewer() -> None:
    taken = ["nandini", "Arjun", "ISHAAN"]
    round_ = build(make_setup(), taken_names=taken)
    assert round_.moderator is not None
    names = {round_.moderator.display_name.casefold()} | {
        one.display_name.casefold() for one in round_.participants
    }
    assert not names & {name.casefold() for name in taken}


def test_own_choices_stay_and_the_missing_side_is_filled() -> None:
    round_ = build(
        make_setup(
            moderator=None,
            participants=[
                {"name": "Zoya", "voice": "saima", "stance": "for"},
                {"personality": "reserved"},
            ],
        )
    )
    assert round_.moderator is None
    first, second = round_.participants
    assert (first.display_name, first.voice) == ("Zoya", "flux-saima-en")
    assert second.stance is Stance.AGAINST
    assert second.personality == "reserved"


def test_the_same_invitation_gives_the_same_people() -> None:
    setup = make_setup()
    assert build(setup) == build(setup)
    shown = utils.describe(setup, minutes=10, taken_names=["Rahul"], seed="one")
    spoken = build(setup, taken_names=["Rahul"])
    assert [one.name for one in shown.people if not one.is_moderator] == [
        one.display_name for one in spoken.participants
    ]


def test_the_candidate_never_sees_who_takes_which_side() -> None:
    shown = utils.describe(make_setup(), minutes=10, taken_names=[], seed="one")
    assert set(shown.people[0].model_dump()) == {"name", "is_moderator", "is_ai"}


def test_nobody_cuts_in_on_a_candidate_with_extra_time() -> None:
    assert build(make_setup()).may_interrupt_candidate
    assert not build(make_setup(), has_extra_time=True).may_interrupt_candidate


@pytest.mark.parametrize(
    ("minutes", "interview", "has_extra_time", "expected"),
    [
        (10, 30, False, 10),
        (20, 60, True, 20),
        (10, 12, False, 7),
        (10, 9, False, 0),
    ],
)
def test_the_interview_keeps_its_time(
    minutes: int, interview: int, has_extra_time: bool, expected: int
) -> None:
    setup = make_setup(minutes=minutes)
    found = utils.find_minutes(setup, interview, has_extra_time=has_extra_time)
    assert found == expected


@pytest.mark.parametrize(
    "changes",
    [
        {"topic": ""},
        {"topic_source": "bank"},
        {"minutes": 4},
        {"minutes": 21},
        {"target_share_min": 40, "target_share_max": 30},
        {"participants": [{}]},
        {"participants": [{}] * 6},
        {"participants": [{"voice": "priya"}, {}]},
        {"participants": [{"name": "Asha"}, {"name": "asha"}]},
        {"participants": [{"voice": "riya"}, {"voice": "riya"}]},
        {"participants": [{"stance": "for"}, {"stance": "for"}]},
    ],
)
def test_wrong_setups_are_refused(changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make_setup(**changes)


def test_one_side_is_possible_when_hr_wants_it() -> None:
    round_ = build(
        make_setup(
            allow_one_sided=True, participants=[{"stance": "for"}, {"stance": "for"}]
        )
    )
    assert round_.allow_one_sided


def test_the_form_starts_with_a_setup_that_can_be_saved() -> None:
    choices = utils.list_choices()
    values = choices.standard.model_dump() | {"topic_source": "fixed", "topic": "A?"}
    assert build(DiscussionSetup.model_validate(values)).participants
    assert len(choices.voices) == len(VOICES)
