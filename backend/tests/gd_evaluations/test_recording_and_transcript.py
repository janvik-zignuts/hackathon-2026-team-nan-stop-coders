import asyncio
import base64
import hashlib
import json
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from livekit import api
from src.livekit import client as livekit_client
from src.livekit.config import livekit_settings
from src.livekit.exceptions import (
    LiveKitLimitError,
    LiveKitUnavailableError,
    LiveKitWebhookNotValidError,
)
from src.recordings.utils import find_moment
from src.voice_interviews.constants import CONSENT_VERSION
from src.voice_interviews.schemas import ExportedEntry, ExportedTranscript
from src.voice_interviews.utils import (
    build_consent_notice,
    describe_event,
    format_clock,
    write_transcript,
)

START = datetime(2026, 12, 26, 10, tzinfo=UTC)


def part(name, after, length, **values):
    fields = {
        "id": name,
        "started_at": START + timedelta(seconds=after),
        "ended_at": None,
        "duration_ms": length * 1000,
    }
    return SimpleNamespace(**fields | values)


def find(parts, after):
    moment = find_moment(parts, START + timedelta(seconds=after))
    return (moment.recording_id, moment.offset_ms) if moment else None


def test_a_moment_is_found_in_the_right_part():
    parts = [part("one", 10, 60), part("two", 100, 60)]
    assert find(parts, 10) == ("one", 0)
    assert find(parts, 42.5) == ("one", 32500)
    assert find(parts, 130) == ("two", 30000)
    # Before, between and after them nothing was recorded
    assert [find(parts, after) for after in (5, 80, 200)] == [None, None, None]


def test_a_part_without_a_length():
    ended = part("one", 0, 1, duration_ms=None, ended_at=START + timedelta(seconds=30))
    assert find([ended], 20) == ("one", 20000)
    assert find([part("one", 0, 1, duration_ms=None)], 20) is None
    assert find([part("one", 0, 1, started_at=None)], 20) is None


@pytest.mark.parametrize(
    ("code", "error"),
    [
        ("resource_exhausted", LiveKitLimitError),
        ("internal", LiveKitUnavailableError),
    ],
)
def test_the_limit_of_the_plan_is_told_apart(code, error):
    async def call():
        async with livekit_client._calling():
            raise api.ServerError(code, "no", status=429)

    with pytest.raises(LiveKitUnavailableError) as caught:
        asyncio.run(call())
    assert type(caught.value) is error


def test_offsets_count_from_the_file():
    second = 1_000_000_000
    info = api.EgressInfo(
        egress_id="E",
        started_at=100 * second,
        file_results=[api.FileInfo(started_at=103 * second, filename="x", size=1)],
    )
    assert livekit_client._read_egress(info).started_at.timestamp() == 103
    without = api.EgressInfo(egress_id="E", started_at=100 * second)
    assert livekit_client._read_egress(without).started_at.timestamp() == 100


def test_candidates_read_that_the_discussion_is_scored():
    text = str(build_consent_notice("audio", has_discussion=True).model_dump())
    assert "AI scores how you take part" in text
    assert "not scored" not in text
    assert "never scored" in text
    # Whoever agreed to the older text has to agree again
    assert CONSENT_VERSION == 2
    assert "scores" not in str(build_consent_notice("audio").model_dump())


NAMES = {"candidate": "Rahul", "a": "Nandini", "b": "Arjun"}


def test_events_are_sentences_with_names():
    assert describe_event("cut_in", "a:b", NAMES) == "Nandini cuts in on Arjun"
    assert describe_event("cut_in", "a:candidate", NAMES) == "Nandini cuts in on Rahul"
    assert (
        describe_event("candidate_invited", "a:low_share", NAMES)
        == "Nandini invites Rahul to speak"
    )
    assert describe_event("something_technical", "", NAMES) is None


def test_the_text_export():
    def entry(type_, clock, text, **values):
        return ExportedEntry(type=type_, at=START, clock=clock, text=text, **values)

    transcript = ExportedTranscript(
        session_id="s",
        started_at=START,
        ended_at=None,
        discussion_topic="Office?",
        entries=[
            entry("line", "00:03", "I  think", name="Nandini", was_interrupted=True),
            entry("event", "00:05", "Rahul cuts in on Nandini"),
            entry("line", "00:05", "No.", name="Rahul"),
            entry("message", "61:00", "A link", name="Rahul"),
        ],
    )
    assert write_transcript(transcript).splitlines() == [
        "Group discussion: Office?",
        "",
        "[00:03] Nandini: I think [cut off]",
        "[00:05] (Rahul cuts in on Nandini)",
        "[00:05] Rahul: No.",
        "[61:00] Rahul (typed): A link",
    ]
    assert format_clock(3725) == "62:05"


# Webhooks


KEY, SECRET = "key", "a-secret-that-is-only-for-tests-0123456789"


def sign(body: str, secret: str = SECRET) -> str:
    digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
    return api.AccessToken(KEY, secret).with_sha256(digest).to_jwt()


def test_only_signed_webhooks_are_read(monkeypatch):
    monkeypatch.setattr(livekit_settings, "LIVEKIT_URL", "wss://none.test")
    monkeypatch.setattr(livekit_settings, "LIVEKIT_API_KEY", KEY)
    monkeypatch.setattr(livekit_settings, "LIVEKIT_API_SECRET", SecretStr(SECRET))

    def event(created_at: float) -> str:
        return json.dumps(
            {
                "event": "egress_ended",
                "createdAt": str(int(created_at)),
                "egressInfo": {"egressId": "E1", "status": "EGRESS_COMPLETE"},
            }
        )

    good = event(time.time())
    read = livekit_client.read_webhook(good.encode(), sign(good))
    assert read.egress is not None
    assert read.egress.provider_id == "E1"
    old = event(time.time() - 3600)
    for body, token in (
        (good, sign(good, "another-secret-0123456789-0123456789")),
        (good + " ", sign(good)),
        (old, sign(old)),
        (good, ""),
    ):
        with pytest.raises(LiveKitWebhookNotValidError):
            livekit_client.read_webhook(body.encode(), token)
