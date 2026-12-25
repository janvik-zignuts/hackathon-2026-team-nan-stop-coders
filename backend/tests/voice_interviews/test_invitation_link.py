"""Reading the link and the code of an invitation again."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from src.attempts.models import Attempt
from src.audit.models import AuditEvent
from src.auth.utils import create_link_token, hash_token
from src.models import generate_id
from src.organisations.models import Organisation
from src.voice_interviews import service
from src.voice_interviews.constants import CODE_ALPHABET, CODE_LENGTH, CODE_TRIES
from src.voice_interviews.models import InterviewInvitation, VoiceSession
from src.voice_interviews.utils import derive_code, derive_link_token, hash_code
from tests.voice_interviews.conftest import Env, add_application, check


def unavailable(reason: str) -> dict[str, str | None]:
    return {"link": None, "unavailable_reason": reason}


def token_of(url: str) -> str:
    return url.rsplit("/", 1)[1]


async def change(env: Env, invitation_id: str, **values: object) -> None:
    await env.session.execute(
        update(InterviewInvitation)
        .where(InterviewInvitation.id == invitation_id)
        .values(**values)
    )
    await env.session.commit()


async def add_session(env: Env, invitation_id: str, *, state: str, status: str) -> None:
    now = datetime.now(UTC)
    attempt = Attempt(
        id=generate_id(),
        application_id=env.application_id,
        state=state,
        mode="voice",
        deadline_at=now + timedelta(minutes=30),
    )
    env.session.add(attempt)
    await env.session.flush()
    env.session.add(
        VoiceSession(
            organisation_id=env.context.organisation_id,
            application_id=env.application_id,
            attempt_id=attempt.id,
            invitation_id=invitation_id,
            room=generate_id(),
            status=status,
            plan={},
            plan_hash="",
            contract_version=1,
        )
    )
    await env.session.commit()


# Without a database


def test_tokens_differ_and_are_stable():
    ids = [generate_id() for _ in range(200)]
    tokens = {derive_link_token(i) for i in ids}
    assert len(tokens) == len(ids)
    assert derive_link_token(ids[0]) == derive_link_token(ids[0])
    assert all(len(token) == 43 and "=" not in token for token in tokens)


def test_codes_have_the_right_form():
    for _ in range(200):
        invitation_id = generate_id()
        codes = [derive_code(invitation_id, n) for n in range(1, CODE_TRIES + 1)]
        assert len(set(codes)) == CODE_TRIES
        for code in codes:
            assert len(code) == CODE_LENGTH
            assert set(code) <= set(CODE_ALPHABET)


# With a database


async def test_returns_what_creating_returned(env: Env):
    created = await env.invite()
    expected = {
        "link": {"url": created["url"], "code": created["code"]},
        "unavailable_reason": None,
    }
    for _ in range(3):
        assert await env.read_link() == expected


async def test_the_link_and_the_code_open_it(env: Env):
    await env.invite()
    link = (await env.read_link())["link"]
    check(await env.open(token=token_of(link["url"])), 200)
    check(await env.open(code=link["code"]), 200)


async def test_after_a_collision_the_later_code_is_returned(
    env: Env, monkeypatch: pytest.MonkeyPatch
):
    # Another active invitation already has the first two codes of the next one
    next_id = generate_id()
    organisation = env.context.organisation
    assert organisation is not None
    now = datetime.now(UTC)
    for attempt in (1, 2):
        env.session.add(
            InterviewInvitation(
                application_id=await add_application(env.session, organisation),
                token_hash=hash_token(create_link_token()),
                code_hash=hash_code(derive_code(next_id, attempt)),
                starts_at=now,
                ends_at=now + timedelta(hours=1),
                minutes=30,
            )
        )
    await env.session.commit()
    monkeypatch.setattr(service, "generate_id", lambda: next_id)

    created = await env.invite()

    assert created["code"] == derive_code(next_id, 3)
    assert (await env.read_link())["link"]["code"] == created["code"]


async def test_a_new_invitation_replaces_the_old_one(env: Env):
    old, new = await env.invite(), await env.invite()
    assert old["url"] != new["url"]
    assert old["code"] != new["code"]
    link = (await env.read_link())["link"]
    assert link == {"url": new["url"], "code": new["code"]}
    check(await env.open(token=token_of(old["url"])), 404)
    check(await env.open(code=old["code"]), 404)


async def test_none_before_inviting_and_after_withdrawing(env: Env):
    assert await env.read_link() == unavailable("none")
    await env.invite()
    check(await env.client.post(f"{env.path}/revoke"), 200)
    assert await env.read_link() == unavailable("none")


async def test_closed_after_the_time_has_passed(env: Env):
    created = await env.invite()
    now = datetime.now(UTC)
    # Also when it could not be recovered, because closed is checked first
    await change(
        env,
        created["invitation"]["id"],
        starts_at=now - timedelta(hours=2),
        ends_at=now - timedelta(hours=1),
        token_hash=hash_token(create_link_token()),
    )
    assert await env.read_link() == unavailable("closed")


@pytest.mark.parametrize(
    ("state", "status"), [("submitted", "finished"), ("needs_team", "failed")]
)
async def test_closed_after_the_interview(env: Env, state: str, status: str):
    created = await env.invite()
    await add_session(env, created["invitation"]["id"], state=state, status=status)
    assert await env.read_link() == unavailable("closed")


async def test_available_while_upcoming_and_running(env: Env):
    created = await env.invite()
    invitation_id = created["invitation"]["id"]
    await change(
        env, invitation_id, starts_at=datetime.now(UTC) + timedelta(minutes=30)
    )
    assert (await env.read_link())["link"]["url"] == created["url"]
    await add_session(env, invitation_id, state="open", status="live")
    assert (await env.read_link())["link"]["url"] == created["url"]


async def test_an_older_invitation_is_not_recoverable_but_still_opens(env: Env):
    created = await env.invite()
    token, code = create_link_token(), derive_code(generate_id(), 1)
    await change(
        env,
        created["invitation"]["id"],
        token_hash=hash_token(token),
        code_hash=hash_code(code),
    )
    assert await env.read_link() == unavailable("not_recoverable")
    check(await env.open(token=token), 200)
    check(await env.open(code=code), 200)


async def test_not_recoverable_when_only_the_code_differs(env: Env):
    created = await env.invite()
    other_code = derive_code(generate_id(), 1)
    await change(env, created["invitation"]["id"], code_hash=hash_code(other_code))
    assert await env.read_link() == unavailable("not_recoverable")


@pytest.mark.parametrize(
    "permissions", [[], ["candidates.read"], ["candidates.read", "candidates.review"]]
)
async def test_needs_the_update_permission(env: Env, permissions: list[str]):
    await env.invite()
    env.change_access(permissions=permissions)
    check(await env.client.get(f"{env.path}/link"), 403)


async def test_another_organisation_gets_404(env: Env):
    await env.invite()
    other = Organisation(
        id=generate_id(), name="Other", slug=generate_id(), industry="Software"
    )
    env.session.add(other)
    await env.session.commit()
    env.change_access(organisation=other)
    check(await env.client.get(f"{env.path}/link"), 404)


async def test_the_existing_answer_does_not_get_the_link(env: Env):
    created = await env.invite()
    data = check(await env.client.get(env.path), 200)
    assert data == {"invitation": created["invitation"]}


async def test_nothing_plain_is_saved(env: Env):
    created = await env.invite()
    row = (
        await env.session.execute(
            select(InterviewInvitation.__table__).where(
                InterviewInvitation.id == created["invitation"]["id"]
            )
        )
    ).one()
    events = (
        await env.session.execute(
            select(AuditEvent.__table__).where(
                AuditEvent.entity_id == env.application_id
            )
        )
    ).all()
    assert events
    saved = json.dumps([list(row), *(list(event) for event in events)], default=str)
    assert token_of(created["url"]) not in saved
    assert created["code"] not in saved
