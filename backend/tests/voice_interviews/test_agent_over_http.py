"""The voice agent and the internal API together, with a real database and a fake voice."""

from pathlib import Path

from sqlalchemy import select

from src.voice_interviews.models import Interview as InterviewRow
from src.voice_interviews.models import (
    InterviewEvent,
    InterviewPlanItem,
    TranscriptTurn,
    VoiceQuestion,
)
from tests.voice_agent.test_runner import Interview, reply
from tests.voice_interviews.conftest import Env
from voice_agent.contract import Action, Category, Decision, Verdict
from voice_agent.main import refuse_to_start
from voice_agent.plan_source import HttpPlanSource, PlanError
from voice_agent.recorder import HttpRecorder
from voice_agent.turn_call import TurnInput


def accept(_: TurnInput) -> Decision:
    return Decision(
        category=Category.ANSWER,
        action=Action.NEXT,
        addressed_agent_id=None,
        verdict=Verdict.COMPLETE,
        follow_up_text=None,
        skill=None,
    )


async def test_a_whole_interview_is_saved(env: Env, tmp_path: Path) -> None:
    interview_id = await env.add_interview()
    plan = await HttpPlanSource(env.client).load(interview_id)
    recorder = HttpRecorder(interview_id, tmp_path, env.client)
    interview = Interview(plan, tmp_path, accept, recorder=recorder)
    await interview.start()
    await interview.until_waiting()
    count = 0
    while not interview.flow.is_closing:
        count += 1
        await reply(interview, f"Answer number {count}.")
    interview.say("No, that's all.")
    await interview.close()

    # Nothing was refused
    assert not (tmp_path / f"{interview_id}.unsent.jsonl").exists()
    async with env.factory() as session:
        row = await session.get(InterviewRow, interview_id)
        assert row is not None
        assert (row.status, row.end_reason) == ("completed", "completed")
        assert row.started_at is not None
        assert row.ended_at is not None
        assert row.latency_summary is not None

        questions = (
            await session.scalars(
                select(VoiceQuestion)
                .where(VoiceQuestion.interview_id == interview_id)
                .order_by(VoiceQuestion.asked_at)
            )
        ).all()
        assert [q.answer_text for q in questions] == [
            f"Answer number {number}." for number in range(1, count + 1)
        ]
        turns = (
            await session.scalars(
                select(TranscriptTurn)
                .where(TranscriptTurn.interview_id == interview_id)
                .order_by(TranscriptTurn.seq)
            )
        ).all()
        assert [turn.seq for turn in turns] == list(range(len(turns)))
        assert turns[-1].speaker == "agent"
        statuses = await session.scalars(
            select(InterviewPlanItem.status).where(
                InterviewPlanItem.interview_id == interview_id
            )
        )
        assert set(statuses) == {"asked"}


async def test_an_invalid_plan_ends_as_failed(env: Env, tmp_path: Path) -> None:
    interview_id = await env.add_interview(lambda plan: plan.update(agents=[]))
    try:
        await HttpPlanSource(env.client).load(interview_id)
        raise AssertionError("The plan was accepted")
    except PlanError as exc:
        recorder = HttpRecorder(interview_id, tmp_path, env.client)
        await refuse_to_start(recorder, str(exc))
    async with env.factory() as session:
        row = await session.get(InterviewRow, interview_id)
        assert row is not None
        assert (row.status, row.end_reason) == ("failed", "error")
        categories = await session.scalars(
            select(InterviewEvent.category).where(
                InterviewEvent.interview_id == interview_id
            )
        )
        assert set(categories) == {"plan_invalid", "interview_not_started"}
