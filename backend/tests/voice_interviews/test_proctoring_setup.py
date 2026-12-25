"""The box "Enable proctoring", the question to the candidate, and what a join keeps."""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select, update

from proctor_worker.contract import ProctoringSettings
from src.billing import service as billing_service
from src.campaigns.constants import Monitoring, StepKind
from src.campaigns.schemas import NEW_INTERVIEW_SETUP, InterviewSetup
from src.campaigns.utils import build_monitoring_notice
from src.candidates.models import Application
from src.config import settings
from src.live_view.config import live_view_settings
from src.livekit import client as livekit_client
from src.organisations.models import OrganisationSettings
from src.proctoring import utils as proctoring_utils
from src.proctoring.config import proctoring_settings
from src.proctoring.models import ProctoringSession
from src.proctoring.schemas import ProctoringSetup
from src.redis.config import redis_settings
from src.voice_interviews import service
from src.voice_interviews.constants import CONSENT_VERSION
from src.voice_interviews.exceptions import VoiceConflictError
from src.voice_interviews.models import InterviewInvitation
from tests.voice_interviews.conftest import Env, check

PAGE = "/api/v1/candidate/voice-interview"
WATCHED = "Members of the hiring team may observe your interview live."
TICKED = {"is_enabled": True}


@pytest.fixture(autouse=True)
async def outside(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[list[str]]:
    """Redis is set up but never reached, and LiveKit only notes who was sent."""
    sent: list[str] = []

    async def open_room(room: str, metadata: str) -> None:
        sent.append(room)

    async def allow(*_: object) -> bool:
        return True

    # Credits have their own rules, which are not the subject here
    monkeypatch.setattr(billing_service, "can_start_interview", allow)
    monkeypatch.setattr(billing_service, "use_credit", allow)
    # The test client talks http, and a secure cookie would not come back
    monkeypatch.setattr(settings, "COOKIE_SECURE", False)
    monkeypatch.setattr(redis_settings, "REDIS_URL", SecretStr("redis://127.0.0.1:1"))
    monkeypatch.setattr(proctoring_settings, "PROCTORING_HIRING_ONLY", True)
    monkeypatch.setattr(live_view_settings, "LIVE_VIEW_MAX_VIEWERS", 1)
    monkeypatch.setattr(livekit_client, "check_configured", lambda: None)
    monkeypatch.setattr(livekit_client, "open_room_with_agent", open_room)
    monkeypatch.setattr(livekit_client, "create_join_token", lambda *_: "token")
    yield sent


async def invite(env: Env, proctoring: dict[str, Any] | None) -> dict[str, Any]:
    now = datetime.now(UTC)
    body: dict[str, Any] = {
        "starts_at": (now - timedelta(minutes=5)).isoformat(),
        "ends_at": (now + timedelta(hours=1)).isoformat(),
        "recording_mode": "off",
    }
    if proctoring is not None:
        body["proctoring"] = proctoring
    created = check(await env.client.post(env.path, json=body), 200)
    check(await env.open(code=created["code"]), 200)
    return created["invitation"]


async def read_info(env: Env) -> dict[str, Any]:
    return check(await env.client.get(PAGE), 200)


async def agree(env: Env, **answer: bool) -> None:
    body = {"version": CONSENT_VERSION, "accepted": True, **answer}
    check(await env.client.post(f"{PAGE}/consent", json=body), 200)


async def join(env: Env) -> ProctoringSession | None:
    joined = check(await env.client.post(f"{PAGE}/session"), 200)
    return await env.session.scalar(
        select(ProctoringSession).where(
            ProctoringSession.session_id == joined["session_id"]
        )
    )


@pytest.mark.parametrize("box", [None, {"is_enabled": False}])
async def test_without_the_tick_nothing_changes(
    env: Env, outside: list[str], box: dict[str, Any] | None
):
    invitation = await invite(env, box)
    assert invitation["proctoring"]["is_enabled"] is False
    info = await read_info(env)
    assert info["consent"]["proctoring_notice"] is None
    assert info["needs_camera"] is False
    # An answer nobody asked for is not kept
    await agree(env, accept_proctoring=True)
    saved = await env.session.get(InterviewInvitation, invitation["id"])
    assert saved is not None and saved.consent_proctoring is None
    assert await join(env) is None
    assert len(outside) == 1


async def test_agreeing_lets_a_proctor_in(env: Env):
    details = ProctoringSettings(snapshot_seconds=30, sensitivity="high")
    invitation = await invite(
        env, {"is_enabled": True, "settings": details.model_dump(mode="json")}
    )
    assert invitation["proctoring"]["settings"]["sensitivity"] == "high"
    info = await read_info(env)
    assert info["needs_camera"] is False
    assert "every 30 seconds" in str(info["consent"]["proctoring_notice"])
    await agree(env, accept_proctoring=True)
    info = await read_info(env)
    assert info["needs_camera"] is True
    assert info["consent"]["is_needed"] is False
    assert info["consent"]["proctoring_notice"] is None
    row = await join(env)
    assert row is not None and row.status == "waiting"
    assert row.settings["snapshot_seconds"] == 30
    # Joining again keeps the one row
    again = await join(env)
    assert again is not None and again.id == row.id


@pytest.mark.parametrize("answer", [{}, {"accept_proctoring": False}])
async def test_a_no_never_stops_the_interview(
    env: Env, outside: list[str], answer: dict[str, bool]
):
    await invite(env, TICKED)
    await agree(env, **answer)
    assert (await read_info(env))["needs_camera"] is False
    row = await join(env)
    assert row is not None and row.status == "not_agreed"
    assert len(outside) == 1


async def test_approved_camera_help_always_wins(env: Env):
    await invite(env, TICKED)
    await agree(env, accept_proctoring=True)
    await env.session.execute(
        update(Application)
        .where(Application.id == env.application_id)
        .values(camera_off=True)
    )
    await env.session.commit()
    assert (await read_info(env))["needs_camera"] is False
    row = await join(env)
    assert row is not None and row.status == "excused"


async def test_without_redis_the_interview_runs_and_says_why(
    env: Env, monkeypatch: pytest.MonkeyPatch, outside: list[str]
):
    monkeypatch.setattr(redis_settings, "REDIS_URL", SecretStr(""))
    await invite(env, TICKED)
    assert (await read_info(env))["consent"]["proctoring_notice"] is None
    await agree(env)
    # Set up later: they were never asked, so nobody may watch
    monkeypatch.setattr(redis_settings, "REDIS_URL", SecretStr("redis://127.0.0.1:1"))
    row = await join(env)
    assert row is not None and row.status == "unavailable"
    assert len(outside) == 1


async def test_an_older_invitation_is_off(env: Env):
    invitation = await invite(env, TICKED)
    await env.session.execute(
        update(InterviewInvitation)
        .where(InterviewInvitation.id == invitation["id"])
        .values(proctoring=None)
    )
    await env.session.commit()
    read = check(await env.client.get(env.path), 200)["invitation"]
    assert read["proctoring"] is None
    await agree(env, accept_proctoring=True)
    assert await join(env) is None


async def test_an_older_agreement_is_asked_again(env: Env):
    invitation = await invite(env, None)
    await env.session.execute(
        update(InterviewInvitation)
        .where(InterviewInvitation.id == invitation["id"])
        .values(consent_version=CONSENT_VERSION - 1)
    )
    await env.session.commit()
    assert (await read_info(env))["consent"]["is_needed"] is True
    check(await env.client.post(f"{PAGE}/session"), 409)


async def test_pictures_are_not_kept_longer_than_other_data(env: Env):
    env.session.add(
        OrganisationSettings(
            organisation_id=env.context.organisation_id, retention_days=30
        )
    )
    await env.session.commit()
    await invite(env, TICKED)
    notice = str((await read_info(env))["consent"]["proctoring_notice"])
    assert "deleted after 30 days" in notice
    await agree(env, accept_proctoring=True)
    row = await join(env)
    assert row is not None and row.settings["retention_days"] == 30


async def test_everyone_is_told_about_live_viewing(
    env: Env, monkeypatch: pytest.MonkeyPatch
):
    await invite(env, None)
    assert WATCHED in str((await read_info(env))["consent"]["notice"])
    monkeypatch.setattr(live_view_settings, "LIVE_VIEW_MAX_VIEWERS", 0)
    assert WATCHED not in str((await read_info(env))["consent"]["notice"])


async def test_deleting_the_data_clears_the_row(env: Env):
    from src.candidate_portal.service import _remove_voice_interviews

    await invite(env, TICKED)
    await agree(env, accept_proctoring=True)
    assert await join(env) is not None
    await _remove_voice_interviews(
        env.session,
        env.application_id,
        now=datetime.now(UTC),
        actor_id=env.context.user.id,
    )
    await env.session.commit()
    left = await env.session.scalar(
        select(func.count())
        .select_from(ProctoringSession)
        .where(
            ProctoringSession.organisation_id == env.context.organisation_id,
            ProctoringSession.deleted_at.is_(None),
        )
    )
    assert left == 0


async def test_the_options_need_a_permission(env: Env, monkeypatch: pytest.MonkeyPatch):
    path = "/api/v1/proctoring/options"
    assert check(await env.client.get(path), 200)["can_proctor"] is True
    monkeypatch.setattr(redis_settings, "REDIS_URL", SecretStr(""))
    assert check(await env.client.get(path), 200)["can_proctor"] is False
    env.change_access(permissions=["candidates.read"])
    check(await env.client.get(path), 403)


# Without a database


def round_with(proctoring: ProctoringSetup | None) -> Any:
    setup = NEW_INTERVIEW_SETUP.model_copy(update={"proctoring": proctoring})
    return SimpleNamespace(interview_setup=setup.model_dump(mode="json"))


DETAILS = ProctoringSettings(is_scan_required=True)


@pytest.mark.parametrize(
    ("of_round", "box", "expected"),
    [
        (None, None, False),
        (None, True, True),
        (True, None, True),
        (True, False, False),
        (False, None, False),
        (False, True, True),
    ],
)
def test_the_box_decides_and_the_round_has_the_details(
    of_round: bool | None, box: bool | None, expected: bool
):
    step = round_with(
        None
        if of_round is None
        else ProctoringSetup(is_enabled=of_round, settings=DETAILS)
    )
    choice = None if box is None else ProctoringSetup(is_enabled=box)
    chosen = service._choose_proctoring(step, choice)
    assert chosen.is_enabled is expected
    assert chosen.settings == (ProctoringSettings() if of_round is None else DETAILS)


def test_one_candidate_of_a_round_cannot_get_other_details():
    choice = ProctoringSetup(is_enabled=True, settings=DETAILS)
    with pytest.raises(VoiceConflictError):
        service._choose_proctoring(round_with(None), choice)


@pytest.mark.parametrize(
    ("hiring_only", "mode", "state"),
    [
        (True, "hiring", "waiting"),
        (True, "practice", "unavailable"),
        (False, "practice", "waiting"),
    ],
)
def test_practice_interviews_can_be_left_out(
    monkeypatch: pytest.MonkeyPatch, hiring_only: bool, mode: str, state: str
):
    monkeypatch.setattr(proctoring_settings, "PROCTORING_HIRING_ONLY", hiring_only)
    invitation: Any = SimpleNamespace(proctoring=TICKED, consent_proctoring=True)
    application: Any = SimpleNamespace(camera_off=False)
    checks = proctoring_utils.find_setup(invitation, application, mode)
    assert checks is not None and checks.state == state


def test_older_rounds_still_load():
    saved = NEW_INTERVIEW_SETUP.model_dump(mode="json", exclude={"proctoring"})
    assert InterviewSetup.model_validate(saved).proctoring is None


@pytest.mark.parametrize("has_checks", [True, False])
def test_the_step_notice_promises_nothing_wrong(has_checks: bool):
    text = str(
        build_monitoring_notice(
            kind=StepKind.INTERVIEW,
            monitoring=Monitoring.SCREEN_CAMERA,
            version=1,
            has_camera_checks=has_checks,
        )
    )
    assert ("never leaves your computer" in text) is not has_checks
    assert ("camera checks" in text) is has_checks
