import copy
import json

import httpx
import pytest
from pydantic import ValidationError

from tests.voice_agent.gd_helpers import FIXTURES, gd_data, interview_with_gd
from voice_agent.config import AgentSettings
from voice_agent.contract import LivePlan, RoundType
from voice_agent.plan_source import GD_FIXTURE_ID, create_plan_source


def _interview() -> dict:
    return json.loads((FIXTURES / "sample_live_plan.json").read_text())


def test_version_3_plans_still_load():
    plan = LivePlan.model_validate(_interview())
    assert plan.contract_version == 3
    assert plan.discussion is None
    assert plan.interview_part() is plan


def test_version_2_is_refused():
    with pytest.raises(ValidationError):
        LivePlan.model_validate(_interview() | {"contract_version": 2})


def test_a_plan_can_be_only_a_discussion():
    plan = LivePlan.model_validate(gd_data())
    assert plan.discussion is not None
    assert plan.interview_part() is None


def test_the_interview_part_has_neither_the_discussion_nor_its_time():
    data = interview_with_gd()
    part = LivePlan.model_validate(data).interview_part()
    assert part is not None
    assert {round_.type for round_ in part.rounds} <= {
        RoundType.CONVERSATION,
        RoundType.CODING,
    }
    assert part.settings.total_duration_s == data["settings"]["total_duration_s"] - 300


def test_a_discussion_needs_version_4_and_the_first_place():
    with pytest.raises(ValidationError, match="version 4"):
        LivePlan.model_validate(interview_with_gd() | {"contract_version": 3})

    data = interview_with_gd()
    data["rounds"] = [*data["rounds"][1:], data["rounds"][0]]
    for number, round_ in enumerate(data["rounds"]):
        round_["ord"] = number
    with pytest.raises(ValidationError, match="first round"):
        LivePlan.model_validate(data)


def test_a_discussion_must_leave_time_for_the_interview():
    data = interview_with_gd()
    data["settings"]["total_duration_s"] = 300
    with pytest.raises(ValidationError, match="no time"):
        LivePlan.model_validate(data)


def _change(round_: dict, case: str) -> None:
    people = round_["participants"]
    match case:
        case "one participant":
            del people[1:]
        case "six participants":
            for number in range(3):
                extra = copy.deepcopy(people[0])
                extra |= {
                    "participant_id": f"x{number}",
                    "display_name": f"Name {number}",
                    "voice": f"voice-{number}",
                }
                people.append(extra)
        case "same name":
            people[1]["display_name"] = people[0]["display_name"].upper()
        case "voice of the moderator":
            people[0]["voice"] = round_["moderator"]["voice"]
        case "nobody against":
            people[1]["stance"] = "neutral"
        case "too long":
            round_["duration_s"] = 1201
        case "too short":
            round_["duration_s"] = 299
        case "share":
            round_["target_share_min"] = 60


@pytest.mark.parametrize(
    "case",
    [
        "one participant",
        "six participants",
        "same name",
        "voice of the moderator",
        "nobody against",
        "too long",
        "too short",
        "share",
    ],
)
def test_unusable_discussions_are_refused(case):
    data = gd_data()
    _change(data["rounds"][0], case)
    with pytest.raises(ValidationError):
        LivePlan.model_validate(data)


def test_hr_can_choose_one_side():
    data = gd_data()
    _change(data["rounds"][0], "nobody against")
    data["rounds"][0]["allow_one_sided"] = True
    assert LivePlan.model_validate(data).discussion is not None


async def test_the_sample_discussion_needs_no_backend():
    async with httpx.AsyncClient() as client:
        source = create_plan_source(
            AgentSettings(_env_file=None), GD_FIXTURE_ID, client
        )
        claim = await source.claim(GD_FIXTURE_ID, "worker")
    assert claim.plan.interview_id == GD_FIXTURE_ID
    assert claim.plan.discussion is not None
