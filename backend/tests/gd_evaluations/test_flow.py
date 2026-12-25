"""From the end of a call to the report, on a real database. The AI is a fake."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from src.ai.config import ai_settings
from src.attempts import tasks as attempt_tasks
from src.attempts.constants import MARK_ATTEMPT_JOB
from src.attempts.models import Attempt, Mark
from src.audit.models import AuditEvent
from src.auth.dependencies import get_context, verify_origin
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns.models import (
    Campaign,
    CampaignJob,
    CampaignReviewer,
    CampaignSkill,
    CampaignStep,
)
from src.candidate_portal import service as portal_service
from src.candidates.models import Application, Candidate
from src.database import async_session_factory, engine
from src.gd_evaluations import service, tasks
from src.gd_evaluations.constants import EVALUATE_JOB, Competency
from src.gd_evaluations.models import (
    CompetencyScore,
    DiscussionEvaluation,
    DiscussionMetric,
)
from src.gd_evaluations.schemas import SuggestedAssessment
from src.interviews.models import InterviewTurn
from src.jobs.models import Job
from src.livekit.exceptions import LiveKitLimitError
from src.livekit.schemas import EgressReport
from src.main import app
from src.models import generate_id
from src.organisations.models import (
    Membership,
    Organisation,
    OrganisationSettings,
)
from src.recordings import service as recording_service
from src.recordings import tasks as recording_tasks
from src.recordings.models import InterviewRecording
from src.reports import service as report_service
from src.reviews.models import Rating
from src.voice_interviews import service as voice_service
from src.voice_interviews.models import (
    InterviewInvitation,
    TranscriptLine,
    VoiceSession,
)
from tests.gd_evaluations.conftest import TEST_DATABASE_URL
from tests.voice_agent.gd_helpers import MODERATOR, NANDINI, interview_with_gd

pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="needs a test database")

START = datetime(2026, 12, 26, 10, tzinfo=UTC)
SPOKEN = "Offices cost a lot, but new people learn much faster near others"
HR = ["candidates.read", "candidates.update", "campaigns.read"]


@pytest.fixture(autouse=True)
async def _fresh_connections():
    """Every test has its own event loop, and connections belong to one."""
    yield
    app.dependency_overrides.clear()
    await engine.dispose()


async def save(*rows):
    async with async_session_factory() as session:
        for row in rows:
            session.add(row)
            await session.flush()
        await session.commit()


async def add_organisation():
    organisation = Organisation(
        id=generate_id(),
        name="Org",
        slug=generate_id(),
        industry="IT",
        status="active",
    )
    user = AppUser(
        id=generate_id(),
        name="Asha HR",
        email=f"{generate_id()}@example.test",
        password_hash="x",
    )
    member = Membership(
        id=generate_id(),
        organisation_id=organisation.id,
        user_id=user.id,
        is_owner=True,
        status="active",
    )
    await save(organisation, user, member)
    return AuthContext(
        user=user, organisation=organisation, membership=member, permissions=HR
    )


def line(session_id, number, speaker_id, text, *, phase="gd_discussion", seconds=8):
    begin = START + timedelta(seconds=number * 10)
    return TranscriptLine(
        id=generate_id(),
        session_id=session_id,
        seq=number,
        speaker="agent" if speaker_id else "candidate",
        speaker_id=speaker_id,
        agent_name="Nandini" if speaker_id else "",
        body=text,
        phase=phase,
        started_at=begin,
        ended_at=begin + timedelta(seconds=seconds),
    )


async def build(
    *, consent=2, turns=8, weight=20, in_campaign=True, recording="audio", agreed="off"
):
    """A live call whose discussion is over. It has one answered question too."""
    context = await add_organisation()
    organisation_id = context.organisation.id
    ids = SimpleNamespace(
        **{
            name: generate_id()
            for name in (
                "job", "candidate", "campaign", "link", "skill", "step",
                "application", "invitation", "attempt", "session", "turn",
            )
        }
    )  # fmt: skip
    plan = interview_with_gd()
    await save(
        Job(
            id=ids.job,
            organisation_id=organisation_id,
            title="Dev",
            description="d",
            status="active",
        ),
        Candidate(
            id=ids.candidate,
            organisation_id=organisation_id,
            email=f"{generate_id()}@example.test",
            name="Rahul Shah",
            type="NORMAL",
            source="HR_MANUAL",
        ),
        Campaign(
            id=ids.campaign,
            organisation_id=organisation_id,
            template="blank",
            name="C",
            status="published",
            opens_on=START.date(),
            closes_on=START.date() + timedelta(days=30),
        ),
        CampaignJob(
            id=ids.link,
            organisation_id=organisation_id,
            campaign_id=ids.campaign,
            job_id=ids.job,
            position=0,
            status="active",
        ),
        CampaignSkill(
            id=ids.skill,
            campaign_id=ids.campaign,
            campaign_job_id=ids.link,
            name="Python",
            need="required",
            weight=100,
            position=0,
        ),
        CampaignStep(
            id=ids.step,
            campaign_id=ids.campaign,
            campaign_job_id=ids.link,
            kind="interview",
            name="Interview",
            position=0,
            minutes=30,
            weight=100,
            pass_mark=50,
            content={},
        ),
        Application(
            id=ids.application,
            organisation_id=organisation_id,
            candidate_id=ids.candidate,
            job_id=ids.job,
            campaign_id=ids.campaign if in_campaign else None,
            campaign_job_id=ids.link if in_campaign else None,
            name="Rahul Shah",
            type="NORMAL",
            source="HR_MANUAL",
            stage="interview",
        ),
        InterviewInvitation(
            id=ids.invitation,
            application_id=ids.application,
            step_id=ids.step if in_campaign else None,
            token_hash=generate_id(),
            code_hash=generate_id(),
            starts_at=START,
            ends_at=START + timedelta(days=1),
            minutes=30,
            recording_mode=recording,
            consent_version=consent,
            consent_at=START,
            group_discussion={"round_weight": weight, "topic": "Office?"},
        ),
        Attempt(
            id=ids.attempt,
            application_id=ids.application,
            step_id=ids.step if in_campaign else None,
            number=1,
            state="open",
            mode="voice",
            started_at=START,
            deadline_at=START + timedelta(hours=1),
            last_seen_at=START,
            warnings_explained=False,
        ),
        VoiceSession(
            id=ids.session,
            organisation_id=organisation_id,
            application_id=ids.application,
            attempt_id=ids.attempt,
            invitation_id=ids.invitation,
            room=generate_id(),
            status="live",
            plan=plan,
            plan_hash="x",
            contract_version=4,
            recording_mode=agreed,
            started_at=START,
            discussion_summary={
                "topic": "Office?",
                "duration_s": 300,
                "has_finished": True,
                "speakers": [],
                "invites": 0,
                "unanswered_invites": 0,
                "muted_reminders": 0,
                "candidate_points": [],
                "responded_to": [],
                "candidate_summarised": None,
            },
        ),
        InterviewTurn(
            id=ids.turn,
            attempt_id=ids.attempt,
            position=0,
            asked_by="technical",
            kind="question",
            skill_id=ids.skill,
            skill_name="Python",
            body="What is a list?",
            answer="A list keeps values in order",
            answered_at=START,
            status="answered",
            asked_at=START,
        ),
    )
    lines = [line(ids.session, 0, MODERATOR, "Welcome.", phase="gd_opening")]
    for number in range(turns):
        lines.append(line(ids.session, 2 * number + 1, NANDINI, "Remote saves money."))
        lines.append(line(ids.session, 2 * number + 2, None, SPOKEN))
    await save(*lines)
    ids.context, ids.plan = context, plan
    return ids


async def end(ids, status="finished", reason="completed"):
    async with async_session_factory() as session:
        voice = await voice_service.lock_session(session, ids.session)
        assert voice is not None
        await voice_service.end_session(
            session, voice, status=status, end_reason=reason
        )
        await session.commit()


async def fetch(model, *where):
    async with async_session_factory() as session:
        return list(await session.scalars(select(model).where(*where)))


async def versions(ids):
    rows = await fetch(
        DiscussionEvaluation, DiscussionEvaluation.session_id == ids.session
    )
    return sorted(rows, key=lambda row: row.version)


async def score_jobs(ids):
    subjects = [row.id for row in await versions(ids)]
    return await fetch(
        BackgroundJob,
        BackgroundJob.kind == EVALUATE_JOB,
        BackgroundJob.subject_id.in_(subjects),
    )


async def run_job(evaluation, ids, *, attempts=1):
    await tasks.evaluate_discussion(
        SimpleNamespace(
            subject_id=evaluation.id,
            organisation_id=ids.context.organisation_id,
            attempts=attempts,
            max_attempts=3,
        )
    )
    await finish_jobs(evaluation.id)


async def finish_jobs(subject_id):
    """What the worker does after a job."""
    async with async_session_factory() as session:
        for job in await session.scalars(
            select(BackgroundJob).where(BackgroundJob.subject_id == subject_id)
        ):
            job.status = "done"
        await session.commit()


async def set_mark(ids, score):
    async with async_session_factory() as session:
        mark = await session.scalar(select(Mark).where(Mark.turn_id == ids.turn))
        mark.score = score
        await session.commit()


async def read(ids, context=None):
    async with async_session_factory() as session:
        return await service.read_score(session, context or ids.context, ids.session)


async def round_score(ids):
    """The score of the interview round as HR sees it, with its parts."""
    async with async_session_factory() as session:
        detail = await report_service.get_application_detail(
            session, ids.context, ids.application
        )
    step = next(one for one in detail.steps if one.step_id == ids.step)
    return step.score, step.parts


@pytest.fixture
def ai(monkeypatch):
    """Gives everything 4, with a real quote. `asked` counts what would be paid."""
    state = SimpleNamespace(asked=[], error=None, score=4)

    async def generate(_type, *, content, **_):
        state.asked.append(json.loads(content))
        if state.error:
            raise state.error
        turns = state.asked[-1]["turns"]
        said = next(turn for turn in turns if turn["role"] == "candidate")
        return SuggestedAssessment.model_validate(
            {
                "competencies": [
                    {
                        "competency": code,
                        "score": state.score,
                        "anchor": 5,
                        "rationale": "Gives a reason.",
                        "evidence": [
                            {
                                "turn": said["turn"],
                                "quote": "Offices cost a lot",
                                "why": "A reason",
                            }
                        ],
                    }
                    for code in state.asked[-1].get("assess_only", list(Competency))
                ],
                "strengths": ["Gives reasons"],
                "improvements": ["Invite others"],
                "notable_moments": [
                    {"turn": said["turn"], "title": "First point", "why": "Clear"}
                ],
            }
        )

    monkeypatch.setattr(tasks, "generate", generate)
    monkeypatch.setattr(ai_settings, "AI_PROVIDER", "openai")
    return state


async def scored(**options):
    ids = await build(**options)
    await end(ids)
    await run_job((await versions(ids))[0], ids)
    return ids


# Scoring


async def test_a_call_that_ends_is_scored(ai):
    ids = await build()
    assert (await read(ids)).state == "waiting"
    await end(ids)
    assert len(await score_jobs(ids)) == 1
    assert (await read(ids)).state == "processing"
    await run_job((await versions(ids))[0], ids)
    assert len(ai.asked) == 2

    report = await read(ids)
    assert report.state == "ready"
    assert report.score is not None
    assert len(report.score.competencies) == 8
    assert report.score.round.weight == 20
    assert report.score.round.is_counted
    for one in report.score.competencies:
        assert one.ai_scores == [4, 4]
        assert one.evidence[0].quote == "Offices cost a lot"
        assert one.evidence[0].at == "00:20"
    assert report.score.strengths == ["Gives reasons"]
    assert report.score.notable_moments[0].name
    assert len({signal.code for signal in report.score.signals}) > 15
    for code in ("words_per_minute", "fillers", "long_pauses"):
        signal = next(one for one in report.score.signals if one.code == code)
        assert not signal.is_scored


async def test_ending_twice_scores_once(ai):
    ids = await build()
    await end(ids)
    await end(ids)
    assert len(await versions(ids)) == 1


async def test_a_call_that_goes_on_is_scored_again_only_with_more_discussion(ai):
    ids = await build(turns=4)
    await end(ids, status="failed", reason="technical_failure")
    assert len(await versions(ids)) == 1

    async def go_on():
        async with async_session_factory() as session:
            await voice_service._revive(session, ids.session)
            await session.commit()

    await go_on()
    await end(ids, status="failed", reason="technical_failure")
    assert len(await versions(ids)) == 1
    await go_on()
    await save(line(ids.session, 40, None, SPOKEN))
    await end(ids)
    rows = await versions(ids)
    assert [(row.version, row.is_current) for row in rows] == [(1, False), (2, True)]


async def test_too_little_speech_is_not_a_low_score(ai):
    ids = await scored(turns=1)
    report = await read(ids)
    assert report.state == "insufficient_evidence"
    assert report.score is not None
    assert report.score.overall is None
    assert "too_little_speech" in report.score.coverage
    assert not ai.asked
    await set_mark(ids, 60)
    # The interview counts alone
    assert await round_score(ids) == (60, None)


async def test_who_was_promised_no_score_gets_none(ai):
    ids = await build(consent=1)
    await end(ids)
    assert await versions(ids) == []
    assert (await read(ids)).state == "no_consent"
    async with async_session_factory() as session:
        with pytest.raises(Exception) as refused:
            await service.score_again(session, ids.context, ids.session)
    assert refused.value.data["reason"] == "no_consent"


async def test_the_demo_provider_makes_no_scores_up(ai, monkeypatch):
    monkeypatch.setattr(ai_settings, "AI_PROVIDER", "demo")
    ids = await build()
    await end(ids)
    with pytest.raises(JobFailedError):
        await run_job((await versions(ids))[0], ids)
    assert not ai.asked
    assert (await read(ids)).state == "failed"


# The score of the round


async def test_the_round_counts_both_parts(ai):
    ids = await build()
    await end(ids)
    await set_mark(ids, 50)
    score, parts = await round_score(ids)
    assert score is None
    assert (parts.interview, parts.discussion) == (50, None)

    evaluation = (await versions(ids))[0]
    await run_job(evaluation, ids)
    mark = int((await versions(ids))[0].overall * 20)
    score, parts = await round_score(ids)
    assert parts.discussion == mark
    assert score == int((50 * 80 + mark * 20) / 100 + 0.5)


async def test_without_a_weight_it_is_only_shown(ai):
    ids = await scored(weight=0)
    await set_mark(ids, 50)
    assert await round_score(ids) == (50, None)
    assert not (await read(ids)).score.round.is_counted


async def test_without_a_campaign_it_is_only_shown(ai):
    ids = await scored(in_campaign=False)
    report = await read(ids)
    assert report.state == "ready"
    assert not report.score.round.is_counted


async def test_a_failed_score_has_two_ways_out(ai):
    ids = await build()
    await end(ids)
    await set_mark(ids, 50)
    ai.error = RuntimeError("down")
    evaluation = (await versions(ids))[0]
    with pytest.raises(RuntimeError):
        await run_job(evaluation, ids)
    # It is tried again, so nothing has failed yet
    assert (await read(ids)).state == "processing"
    with pytest.raises(RuntimeError):
        await run_job(evaluation, ids, attempts=3)
    await finish_jobs(evaluation.id)
    assert (await read(ids)).state == "failed"
    assert (await round_score(ids))[0] is None

    async with async_session_factory() as session:
        await service.change_counting(
            session,
            ids.context,
            ids.session,
            service.CountingUpdate(is_counted=False, reason="Could not be scored"),
        )
    assert await round_score(ids) == (50, None)


# Changes of people


async def test_a_person_changes_a_score_and_takes_it_back(ai):
    ids = await scored()
    await set_mark(ids, 50)
    before = await read(ids)
    score_before, _ = await round_score(ids)

    async def change(value):
        async with async_session_factory() as session:
            return await service.override_competency(
                session,
                ids.context,
                ids.session,
                Competency.CONTENT,
                service.OverrideUpdate(score=value, reason="I heard it otherwise"),
            )

    after = await change("1.0")
    content = after.score.competencies[0]
    assert (content.code, content.score) == ("content", 1)
    assert content.original_score == before.score.competencies[0].score
    assert content.override.by == "Asha HR"
    assert after.score.overall < before.score.overall
    assert after.score.original_overall == before.score.overall
    assert (await round_score(ids))[0] < score_before
    assert (await change(None)).score.overall == before.score.overall
    with pytest.raises(Exception) as refused:
        await change(None)
    assert refused.value.data["reason"] == "nothing_changed"

    log = await fetch(
        AuditEvent,
        AuditEvent.entity_id == ids.application,
        AuditEvent.action == "application.discussion_score_changed",
    )
    assert len(log) == 2
    assert all(one.actor_id == ids.context.user.id for one in log)


async def test_scoring_again_keeps_the_old_version(ai):
    ids = await scored()

    async def again():
        async with async_session_factory() as session:
            return await service.score_again(session, ids.context, ids.session)

    assert (await again()).version == 2
    with pytest.raises(Exception) as refused:
        await again()
    assert refused.value.data["reason"] == "running"

    # It fails, so the score before counts again
    ai.error = RuntimeError("down")
    with pytest.raises(RuntimeError):
        await run_job((await versions(ids))[1], ids, attempts=3)
    await finish_jobs((await versions(ids))[1].id)
    report = await read(ids)
    assert (report.state, report.score.version) == ("ready", 1)

    ai.error, ai.score = None, 2
    assert (await again()).version == 3
    await run_job((await versions(ids))[2], ids)
    report = await read(ids)
    assert report.score.version == 3
    assert [one.version for one in report.versions] == [3, 2, 1]
    assert report.versions[2].overall > report.versions[0].overall


# Who may see it


async def test_another_organisation_finds_nothing(ai):
    ids = await scored()
    stranger = await add_organisation()
    app.dependency_overrides[get_context] = lambda: stranger
    app.dependency_overrides[verify_origin] = lambda: None
    base = f"/voice-interviews/{ids.session}"
    paths = [
        route.path for route in app.routes if "discussion-evaluation" in route.path
    ]
    prefix = paths[0].split("/voice-interviews")[0]
    override = {"score": 3, "reason": "Because"}
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http:

        async def statuses():
            url = f"{prefix}{base}"
            return [
                (await http.get(f"{url}/discussion-evaluation")).status_code,
                (await http.get(f"{url}/transcript/export")).status_code,
                (await http.post(f"{url}/discussion-evaluation")).status_code,
                (
                    await http.patch(
                        f"{url}/discussion-evaluation/competencies/content",
                        json=override,
                    )
                ).status_code,
                (
                    await http.patch(
                        f"{url}/discussion-evaluation/counting",
                        json={"is_counted": False, "reason": "Because"},
                    )
                ).status_code,
            ]

        assert await statuses() == [404] * 5
        # A person who may only read
        reader = replace(ids.context, permissions=["candidates.read"])
        app.dependency_overrides[get_context] = lambda: reader
        assert await statuses() == [200, 200, 403, 403, 403]
        nobody = replace(ids.context, permissions=[])
        app.dependency_overrides[get_context] = lambda: nobody
        assert await statuses() == [403] * 5
        del app.dependency_overrides[get_context]
        assert await statuses() == [401] * 5
    assert len(await versions(ids)) == 1


async def test_an_interviewer_rates_before_seeing_the_score(ai):
    ids = await scored()
    other = await add_organisation()
    interviewer = AuthContext(
        user=other.user,
        organisation=ids.context.organisation,
        membership=other.membership,
        permissions=["candidates.review"],
    )
    with pytest.raises(Exception) as unknown:
        await read(ids, interviewer)
    assert type(unknown.value).__name__ == "NotFoundError"

    await save(
        CampaignReviewer(
            id=generate_id(), campaign_id=ids.campaign, user_id=other.user.id
        )
    )
    hidden = await read(ids, interviewer)
    assert hidden.marks_hidden
    assert hidden.score is None
    assert hidden.versions == []
    await save(
        Rating(
            id=generate_id(),
            application_id=ids.application,
            user_id=other.user.id,
            skill_id=ids.skill,
            value=3,
            note="",
        )
    )
    assert (await read(ids, interviewer)).score is not None


# Recordings and the transcript


async def start_recording(ids):
    async with async_session_factory() as session:
        voice = await session.get(VoiceSession, ids.session)
        return await recording_service.start(session, voice)


@pytest.mark.parametrize(
    ("asked", "is_available", "reason"),
    [
        ("off", True, "turned_off"),
        ("audio", False, "disabled"),
        ("audio", True, "no_consent"),
    ],
)
async def test_no_recording_has_a_reason(ai, monkeypatch, asked, is_available, reason):
    monkeypatch.setattr(recording_service, "is_available", lambda: is_available)
    ids = await build(recording=asked)
    assert await start_recording(ids) == "off"
    assert await start_recording(ids) == "off"
    report = await read(ids)
    assert [one.reason for one in report.skipped_recordings] == [reason]
    assert report.recordings == []


async def test_a_full_plan_never_stops_the_call(ai, monkeypatch):
    async def refuse(*_, **__):
        raise LiveKitLimitError

    monkeypatch.setattr(recording_service, "is_available", lambda: True)
    monkeypatch.setattr(recording_service.livekit_client, "start_recording", refuse)
    ids = await build(agreed="audio")
    assert await start_recording(ids) == "off"
    skipped = (await read(ids)).skipped_recordings
    assert [one.reason for one in skipped] == ["too_many_recordings"]
    voice = (await fetch(VoiceSession, VoiceSession.id == ids.session))[0]
    assert voice.status == "live"


def part_of(ids, **values):
    fields = {
        "id": generate_id(),
        "session_id": ids.session,
        "part": 1,
        "mode": "audio",
        "status": "starting",
        "processing_status": "waiting",
        "original_key": f"{generate_id()}.original.ogg",
        "file_format": "ogg",
    }
    return InterviewRecording(**(fields | values))


async def test_reports_of_livekit_move_a_recording_forward_only(ai):
    ids = await build(agreed="audio")
    part = part_of(ids, provider_id=generate_id())
    await save(part)

    async def report(state, **values):
        async with async_session_factory() as session:
            await recording_service.apply_report(
                session,
                EgressReport(
                    provider_id=part.provider_id, room="", state=state, **values
                ),
            )
        row = await fetch(InterviewRecording, InterviewRecording.id == part.id)
        return row[0]

    assert (await report("active", started_at=START)).status == "active"
    # A late report changes nothing
    assert (await report("starting")).status == "active"
    done = {"key": part.original_key, "size": 10, "duration_ms": 1000}
    row = await report("complete", **done)
    assert (row.status, row.duration_ms, row.original_size) == ("complete", 1000, 10)
    assert row.expires_at is not None
    await report("complete", **done)
    assert (await report("failed")).status == "complete"
    jobs = await fetch(BackgroundJob, BackgroundJob.subject_id == part.id)
    assert len(jobs) == 1


async def test_a_failed_recording_does_not_end_the_call(ai):
    ids = await build(agreed="audio")
    part = part_of(ids, provider_id=generate_id())
    await save(part)
    async with async_session_factory() as session:
        await recording_service.apply_report(
            session,
            EgressReport(provider_id=part.provider_id, room="", state="failed"),
        )
    assert (await read(ids)).recordings[0].status == "failed"
    voice = (await fetch(VoiceSession, VoiceSession.id == ids.session))[0]
    assert voice.status == "live"


async def test_expired_files_are_deleted_and_scores_stay(ai, monkeypatch):
    deleted = []

    async def delete(key):
        deleted.append(key)

    monkeypatch.setattr(recording_tasks.storage_client, "delete", delete)
    ids = await scored()
    now = datetime.now(UTC)
    ready = {"status": "complete", "processing_status": "ready"}
    old = part_of(
        ids, **ready, storage_key=generate_id(), expires_at=now - timedelta(days=1)
    )
    new = part_of(
        ids,
        **ready,
        part=2,
        storage_key=generate_id(),
        expires_at=now + timedelta(days=1),
    )
    await save(old, new)
    old_key, new_key = old.storage_key, new.storage_key
    await recording_tasks.delete_expired_recordings()
    assert old_key in deleted
    assert new_key not in deleted
    row = (await fetch(InterviewRecording, InterviewRecording.id == old.id))[0]
    assert (row.processing_status, row.storage_key) == ("deleted", None)
    assert (await read(ids)).state == "ready"
    assert await fetch(TranscriptLine, TranscriptLine.session_id == ids.session)


async def test_each_organisation_chooses_how_long_recordings_stay():
    ids = await build()

    async def days():
        async with async_session_factory() as session:
            return await recording_service.find_retention_days(session, ids.session)

    standard = recording_service.recording_settings.RECORDING_RETENTION_DAYS
    assert await days() == standard
    await save(
        OrganisationSettings(
            id=generate_id(),
            organisation_id=ids.context.organisation_id,
            recording_retention_days=7,
        )
    )
    assert await days() == 7


async def test_evidence_and_lines_point_into_the_recording(ai):
    ids = await scored()
    part = InterviewRecording(
        id=generate_id(),
        session_id=ids.session,
        part=1,
        mode="audio",
        status="complete",
        processing_status="ready",
        original_key=generate_id(),
        storage_key=generate_id(),
        file_format="ogg",
        started_at=START + timedelta(seconds=5),
        ended_at=START + timedelta(seconds=65),
        duration_ms=60_000,
    )
    await save(part)
    evidence = (await read(ids)).score.competencies[0].evidence[0]
    assert evidence.moment.recording_id == part.id
    assert evidence.moment.offset_ms == 15_000

    async with async_session_factory() as session:
        transcript = await voice_service.read_transcript(
            session, ids.context, ids.session
        )
        text = await voice_service.export_transcript(
            session, ids.context, ids.session, voice_service.ExportFormat.TEXT
        )
        full = await voice_service.export_transcript(
            session, ids.context, ids.session, voice_service.ExportFormat.JSON
        )
    # Before the recording began, inside it, and after it
    assert transcript.lines[0].moment is None
    assert transcript.lines[1].moment.offset_ms == 5_000
    assert transcript.lines[-1].moment is None
    assert transcript.discussion.is_scored
    assert SPOKEN in text.content
    assert "Shah" not in text.filename + text.content
    entries = json.loads(full.content)["entries"]
    assert [one["role"] for one in entries[:3]] == [
        "moderator",
        "participant",
        "candidate",
    ]
    log = await fetch(
        AuditEvent,
        AuditEvent.entity_id == ids.application,
        AuditEvent.action == "application.voice_transcript_exported",
    )
    assert len(log) == 2


# What follows from a score


async def recommendations(ids):
    return await fetch(
        BackgroundJob,
        BackgroundJob.kind == attempt_tasks.RECOMMEND_JOB,
        BackgroundJob.subject_id == ids.application,
    )


async def test_the_recommendation_waits_for_the_whole_score(ai):
    ids = await build()
    await end(ids)
    marking = await fetch(
        BackgroundJob,
        BackgroundJob.kind == MARK_ATTEMPT_JOB,
        BackgroundJob.subject_id == ids.attempt,
    )
    assert len(marking) == 1
    await finish_jobs(ids.attempt)
    await attempt_tasks.queue_recommendation(ids.attempt, ids.context.organisation_id)
    assert await recommendations(ids) == []
    await run_job((await versions(ids))[0], ids)
    assert len(await recommendations(ids)) == 1


async def test_deleting_a_person_deletes_every_word(ai):
    ids = await scored()
    evaluation = (await versions(ids))[0]
    async with async_session_factory() as session:
        await portal_service._remove_voice_interviews(
            session, ids.application, now=datetime.now(UTC), actor_id=None
        )
        await session.commit()
    evaluation = (await versions(ids))[0]
    assert evaluation.deleted_at is not None
    assert evaluation.passes == evaluation.strengths == evaluation.improvements == []
    assert evaluation.notable_moments == []
    for row in await fetch(
        CompetencyScore, CompetencyScore.evaluation_id == evaluation.id
    ):
        assert (row.evidence, row.rationale) == ([], "")
        assert row.deleted_at is not None
    metrics = await fetch(
        DiscussionMetric, DiscussionMetric.evaluation_id == evaluation.id
    )
    assert metrics
    assert all(row.value is None for row in metrics)
    voice = (await fetch(VoiceSession, VoiceSession.id == ids.session))[0]
    assert voice.discussion_ledger is None
    assert voice.discussion_summary is None
