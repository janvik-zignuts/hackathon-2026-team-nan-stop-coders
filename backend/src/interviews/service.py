import json
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.interviews.constants import (
    CANDIDATE_IDENTITY,
    ENDED_STATUSES,
    FIXTURE_INTERVIEW,
    MAX_PLAN_ERRORS,
    PLAN_INVALID_CATEGORY,
    ROOM_PREFIX,
    AuditAction,
    EventType,
    InterviewStatus,
)
from src.interviews.exceptions import (
    IdInUseError,
    InterviewEndedError,
    InterviewNotFoundError,
    PlanInvalidError,
    PlanItemNotFoundError,
    QuestionNotFoundError,
    UnknownReferenceError,
)
from src.interviews.models import (
    Interview,
    InterviewEvent,
    InterviewPlanItem,
    InterviewQuestion,
    TranscriptTurn,
)
from src.interviews.schemas import (
    AnswerUpdate,
    EventCreate,
    InterviewComplete,
    LivePlan,
    PlanItemUpdate,
    QuestionCreate,
    TurnCreate,
    VoiceSessionRead,
)
from src.livekit import client as livekit_client
from src.livekit.config import livekit_settings
from src.models import generate_id

logger = logging.getLogger(__name__)

# The agent retries its writes, so each one gives the same result when it is repeated.
# Writes are also accepted after the interview has ended, because a retry can be late


async def _get_interview(
    session: AsyncSession, interview_id: str, *, lock: bool = False
) -> Interview:
    query = select(Interview).where(
        Interview.id == interview_id, Interview.deleted_at.is_(None)
    )
    if lock:
        query = query.with_for_update()
    interview = await session.scalar(query)
    if interview is None:
        raise InterviewNotFoundError
    return interview


async def _insert_once(
    session: AsyncSession,
    model: type[InterviewQuestion | TranscriptTurn | InterviewEvent],
    interview_id: str,
    rows: Sequence[dict[str, Any]],
) -> None:
    """Insert rows whose IDs the agent created, and skip the ones that are already saved."""
    if not rows:
        return
    await session.execute(
        insert(model).on_conflict_do_nothing(index_elements=["id"]), rows
    )
    other = await session.scalar(
        select(model.id)
        .where(
            model.id.in_([row["id"] for row in rows]),
            model.interview_id != interview_id,
        )
        .limit(1)
    )
    if other is not None:
        raise IdInUseError


# The live plan


def _read_plan(interview: Interview) -> tuple[LivePlan | None, str]:
    """Return the plan, or None and the problems. They never include values from the plan."""
    if interview.live_plan is None:
        return None, "The plan is missing."
    try:
        plan = LivePlan.model_validate(interview.live_plan)
    except ValidationError as exc:
        errors = exc.errors(
            include_url=False, include_context=False, include_input=False
        )
        problems = [
            f"{'.'.join(str(part) for part in error['loc']) or 'plan'}: {error['msg']}"
            for error in errors[:MAX_PLAN_ERRORS]
        ]
        return None, "; ".join(problems)
    if plan.interview_id != interview.id:
        return None, "interview_id: Does not match the interview."
    return plan, ""


async def _record_invalid_plan(
    session: AsyncSession, interview: Interview, detail: str
) -> None:
    # The interview is locked, so a repeated request cannot add the same event twice
    known = await session.scalar(
        select(InterviewEvent.id)
        .where(
            InterviewEvent.interview_id == interview.id,
            InterviewEvent.category == PLAN_INVALID_CATEGORY,
            InterviewEvent.detail == detail,
            InterviewEvent.deleted_at.is_(None),
        )
        .limit(1)
    )
    if known is None:
        event = InterviewEvent(
            interview_id=interview.id,
            type=EventType.SYSTEM,
            category=PLAN_INVALID_CATEGORY,
            detail=detail,
            at=datetime.now(UTC),
        )
        event.mark_created(None)
        session.add(event)


async def _create_plan_items(session: AsyncSession, plan: LivePlan) -> None:
    rows = [
        {
            "id": generate_id(),
            "interview_id": plan.interview_id,
            "plan_item_id": item.plan_item_id,
            "round_id": round_.round_id,
            "ord": item.ord,
        }
        for round_ in plan.rounds
        for item in round_.items
    ]
    if rows:
        await session.execute(
            insert(InterviewPlanItem).on_conflict_do_nothing(
                index_elements=["interview_id", "plan_item_id"]
            ),
            rows,
        )


async def start_interview(session: AsyncSession, interview_id: str) -> LivePlan:
    """Check the plan, mark the interview live and return the plan to the agent."""
    interview = await _get_interview(session, interview_id, lock=True)
    if interview.status in ENDED_STATUSES:
        raise InterviewEndedError

    plan, problems = _read_plan(interview)
    if plan is None:
        await _record_invalid_plan(session, interview, problems)
        await session.commit()
        logger.warning("Interview %s has no valid plan", interview_id)
        raise PlanInvalidError

    if interview.status == InterviewStatus.SCHEDULED:
        interview.status = InterviewStatus.LIVE
        interview.started_at = datetime.now(UTC)
        interview.mark_updated(None)
        audit_service.record_event(
            session,
            action=AuditAction.STARTED,
            entity_type=Interview.__tablename__,
            entity_id=interview.id,
            organisation_id=interview.organisation_id,
        )
    await _create_plan_items(session, plan)
    await session.commit()
    return plan


# Writes during the call


async def _check_references(
    session: AsyncSession, interview: Interview, data: QuestionCreate
) -> None:
    plan, _ = _read_plan(interview)
    if plan is None or data.round_id not in {round_.round_id for round_ in plan.rounds}:
        raise UnknownReferenceError("round")
    if data.agent_id not in {agent.agent_id for agent in plan.agents}:
        raise UnknownReferenceError("agent")
    if data.plan_item_id is not None:
        item = await _get_plan_item(session, interview.id, data.plan_item_id)
        if item is None:
            raise UnknownReferenceError("plan item")
    if data.parent_question_id is not None:
        parent = await _get_question(session, interview.id, data.parent_question_id)
        if parent is None:
            raise UnknownReferenceError("parent question")


async def _get_plan_item(
    session: AsyncSession, interview_id: str, plan_item_id: str, *, lock: bool = False
) -> InterviewPlanItem | None:
    query = select(InterviewPlanItem).where(
        InterviewPlanItem.interview_id == interview_id,
        InterviewPlanItem.plan_item_id == plan_item_id,
        InterviewPlanItem.deleted_at.is_(None),
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def _get_question(
    session: AsyncSession, interview_id: str, question_id: str, *, lock: bool = False
) -> InterviewQuestion | None:
    query = select(InterviewQuestion).where(
        InterviewQuestion.id == question_id,
        InterviewQuestion.interview_id == interview_id,
        InterviewQuestion.deleted_at.is_(None),
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def save_question(
    session: AsyncSession, interview_id: str, data: QuestionCreate
) -> None:
    interview = await _get_interview(session, interview_id)
    await _check_references(session, interview, data)
    row = data.model_dump(exclude={"question_id"})
    row |= {"id": data.question_id, "interview_id": interview_id}
    await _insert_once(session, InterviewQuestion, interview_id, [row])
    await session.commit()


async def save_answer(
    session: AsyncSession, interview_id: str, question_id: str, data: AnswerUpdate
) -> None:
    """Save the answer. A later part of it arrives as a new, longer text."""
    await _get_interview(session, interview_id)
    question = await _get_question(session, interview_id, question_id, lock=True)
    if question is None:
        raise QuestionNotFoundError
    # A delayed retry of an earlier part must not replace the longer answer
    if question.answered_at is None or question.answered_at <= data.answered_at:
        question.answer_text = data.answer_text
        question.answered_at = data.answered_at
        question.mark_updated(None)
        await session.commit()


async def save_plan_item(
    session: AsyncSession, interview_id: str, plan_item_id: str, data: PlanItemUpdate
) -> None:
    await _get_interview(session, interview_id)
    item = await _get_plan_item(session, interview_id, plan_item_id, lock=True)
    if item is None:
        raise PlanItemNotFoundError
    item.status = data.status
    item.mark_updated(None)
    await session.commit()


async def save_turns(
    session: AsyncSession, interview_id: str, turns: list[TurnCreate]
) -> None:
    await _get_interview(session, interview_id)
    rows = [
        turn.model_dump(exclude={"turn_id"})
        | {"id": turn.turn_id, "interview_id": interview_id}
        for turn in turns
    ]
    await _insert_once(session, TranscriptTurn, interview_id, rows)
    await session.commit()


async def save_event(
    session: AsyncSession, interview_id: str, data: EventCreate
) -> None:
    await _get_interview(session, interview_id)
    row = data.model_dump(exclude={"event_id"})
    row |= {"id": data.event_id, "interview_id": interview_id}
    await _insert_once(session, InterviewEvent, interview_id, [row])
    await session.commit()


async def complete_interview(
    session: AsyncSession, interview_id: str, data: InterviewComplete
) -> None:
    """End the interview. The first result stays; scoring looks for ended interviews."""
    interview = await _get_interview(session, interview_id, lock=True)
    if interview.status in ENDED_STATUSES:
        return
    interview.status = InterviewStatus(data.status)
    interview.end_reason = data.end_reason
    interview.ended_at = data.ended_at
    interview.latency_summary = data.latency_summary.model_dump()
    interview.mark_updated(None)
    audit_service.record_event(
        session,
        action=AuditAction.ENDED,
        entity_type=Interview.__tablename__,
        entity_id=interview.id,
        organisation_id=interview.organisation_id,
        after={"status": data.status, "end_reason": data.end_reason},
    )
    await session.commit()


# Voice session


async def _open_voice_session(interview_id: str, room: str) -> VoiceSessionRead:
    await livekit_client.open_room_with_agent(
        room, json.dumps({"interview_id": interview_id})
    )
    return VoiceSessionRead(
        url=livekit_settings.LIVEKIT_URL,
        token=livekit_client.create_join_token(room, CANDIDATE_IDENTITY),
        room=room,
    )


async def start_voice_session(
    session: AsyncSession, interview_id: str
) -> VoiceSessionRead:
    """Let the candidate join the call. The caller checks who may join this interview.

    Calling it again returns a new token for the same room, and never a second agent.
    """
    interview = await _get_interview(session, interview_id)
    if interview.status in ENDED_STATUSES:
        raise InterviewEndedError
    # Ends the transaction, so the database connection is free while LiveKit answers
    await session.commit()
    return await _open_voice_session(interview_id, f"{ROOM_PREFIX}{interview_id}")


async def start_fixture_session() -> VoiceSessionRead:
    """Run the agent's sample interview in a room of its own. Nothing is read or saved."""
    room = f"{ROOM_PREFIX}{FIXTURE_INTERVIEW}-{generate_id()}"
    return await _open_voice_session(FIXTURE_INTERVIEW, room)
