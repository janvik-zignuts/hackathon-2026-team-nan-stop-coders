import json
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai_interviewers.constants import Language
from src.ai_interviewers.models import AiInterviewer
from src.attempts import service as attempt_service
from src.attempts.constants import AttemptMode, AttemptState, SubmittedBy
from src.attempts.exceptions import ModeNotAvailableError
from src.attempts.models import Attempt
from src.audit import service as audit_service
from src.campaigns import service as campaign_service
from src.campaigns.constants import StepKind
from src.campaigns.models import CampaignJob, CampaignStep
from src.campaigns.schemas import SectionLead
from src.candidate_portal.dependencies import CandidateContext
from src.candidates.models import Application
from src.exceptions import NotFoundError
from src.interviews import service as interview_service
from src.interviews.exceptions import InterviewFinishedError, InterviewStoppedError
from src.jobs.models import Job
from src.livekit import client as livekit_client
from src.livekit.config import livekit_settings
from src.messages.utils import first_name
from src.models import generate_id
from src.organisations.models import Organisation
from src.rounds import utils as round_utils
from src.voice_interviews.constants import (
    CANDIDATE_IDENTITY,
    ENDED_STATUSES,
    FIXTURE_INTERVIEW,
    MAX_PLAN_ERRORS,
    MIN_CALL_SECONDS,
    PLAN_INVALID_CATEGORY,
    ROOM_PREFIX,
    AuditAction,
    EndReason,
    EventType,
    InterviewStatus,
)
from src.voice_interviews.exceptions import (
    AllAnsweredError,
    IdInUseError,
    InterviewEndedError,
    InterviewNotFoundError,
    InterviewTimeUpError,
    PlanInvalidError,
    PlanItemNotFoundError,
    QuestionNotFoundError,
    UnknownReferenceError,
)
from src.voice_interviews.models import (
    Interview,
    InterviewEvent,
    InterviewPlanItem,
    TranscriptTurn,
    VoiceQuestion,
)
from src.voice_interviews.schemas import (
    AnswerUpdate,
    EventCreate,
    InterviewComplete,
    LivePlan,
    PlanItemUpdate,
    QuestionCreate,
    TurnCreate,
    VoiceSessionRead,
)
from src.voice_interviews.utils import build_live_plan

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


async def _lock_attempt(
    session: AsyncSession, interview_id: str
) -> tuple[Attempt, CampaignStep] | None:
    """The candidate's try behind a call. Call it first, so the locks keep one order."""
    row = (
        await session.execute(
            select(Attempt, CampaignStep)
            .join(CampaignStep, CampaignStep.id == Attempt.step_id)
            .join(Interview, Interview.attempt_id == Attempt.id)
            .where(Interview.id == interview_id, Attempt.deleted_at.is_(None))
            .with_for_update(of=Attempt)
        )
    ).one_or_none()
    return (row[0], row[1]) if row is not None else None


def _takes_speech(attempt: Attempt) -> bool:
    """Not after it was submitted, or after the candidate went on by typing."""
    return attempt.mode == AttemptMode.VOICE and attempt.state != AttemptState.SUBMITTED


async def _get_application(session: AsyncSession, attempt: Attempt) -> Application:
    application = await session.scalar(
        select(Application).where(
            Application.id == attempt.application_id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
        )
    )
    if application is None:
        raise InterviewNotFoundError
    return application


async def _insert_once(
    session: AsyncSession,
    model: type[VoiceQuestion | TranscriptTurn | InterviewEvent],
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


async def _build_plan(
    session: AsyncSession, interview: Interview, attempt: Attempt
) -> dict[str, Any] | None:
    """The plan for what is left of the round, or None when nothing is left.

    It is built each time an agent starts, so a new agent goes on where a lost one stopped.
    """
    application = await _get_application(session, attempt)
    questions = await interview_service.list_open_questions(
        session, application, attempt.id
    )
    if not questions:
        return None
    company, job_title = (
        await session.execute(
            select(Organisation.name, Job.title)
            .join(CampaignJob, CampaignJob.id == application.campaign_job_id)
            .join(Job, Job.id == CampaignJob.job_id)
            .where(Organisation.id == application.organisation_id)
        )
    ).one()
    skills = await campaign_service.list_job_skills(
        session, application.campaign_job_id
    )
    time_left = attempt.deadline_at - datetime.now(UTC)
    plan = build_live_plan(
        interview_id=interview.id,
        attempt_id=attempt.id,
        first_name=first_name(application.name),
        company_blurb=f"The company is {company}. The role is {job_title}.",
        seconds_left=int(time_left.total_seconds()),
        questions=questions,
        skill_names={skill.id: skill.name for skill in skills},
        leads=await _list_leads(session, attempt),
        interviewers=await _list_interviewers(session),
    )
    return plan.model_dump(mode="json")


async def _list_leads(
    session: AsyncSession, attempt: Attempt
) -> dict[str, SectionLead]:
    """The interviewers that HR chose for this round, by role."""
    step = await session.get_one(CampaignStep, attempt.step_id)
    setup = round_utils.read_interview_setup(step)
    return {lead.role: lead for lead in setup.interviewers}


async def _list_interviewers(session: AsyncSession) -> dict[str, AiInterviewer]:
    """The first published interviewer of each role. The agent speaks only English."""
    rows = await session.scalars(
        select(AiInterviewer)
        .where(AiInterviewer.published.is_not(None), AiInterviewer.deleted_at.is_(None))
        .order_by(AiInterviewer.created_at, AiInterviewer.id)
    )
    found: dict[str, AiInterviewer] = {}
    for row in rows:
        values = row.published or {}
        if values.get("language") == Language.ENGLISH_INDIA:
            found.setdefault(values["role"], row)
    return found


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
    locked = await _lock_attempt(session, interview_id)
    interview = await _get_interview(session, interview_id, lock=True)
    if interview.status in ENDED_STATUSES:
        raise InterviewEndedError
    if locked is not None:
        if not _takes_speech(locked[0]):
            raise InterviewEndedError
        interview.live_plan = await _build_plan(session, interview, locked[0])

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
) -> VoiceQuestion | None:
    query = select(VoiceQuestion).where(
        VoiceQuestion.id == question_id,
        VoiceQuestion.interview_id == interview_id,
        VoiceQuestion.deleted_at.is_(None),
    )
    return await session.scalar(query.with_for_update() if lock else query)


async def save_question(
    session: AsyncSession, interview_id: str, data: QuestionCreate
) -> None:
    locked = await _lock_attempt(session, interview_id)
    interview = await _get_interview(session, interview_id)
    await _check_references(session, interview, data)
    row = data.model_dump(exclude={"question_id"})
    row |= {"id": data.question_id, "interview_id": interview_id}
    await _insert_once(session, VoiceQuestion, interview_id, [row])
    if locked is not None and _takes_speech(locked[0]):
        await _copy_question(session, interview_id, locked[0], data)
    await session.commit()


async def _copy_question(
    session: AsyncSession, interview_id: str, attempt: Attempt, data: QuestionCreate
) -> None:
    """Add the question to the interview round, where answers are marked."""
    question = await _get_question(session, interview_id, data.question_id)
    # A repeated request finds its turn
    if question is None or question.turn_id is not None:
        return
    if data.parent_question_id is not None:
        parent = await _get_question(session, interview_id, data.parent_question_id)
        if parent is not None and parent.turn_id is not None:
            question.turn_id = await interview_service.add_spoken_follow_up(
                session, attempt, parent.turn_id, body=data.text, asked_at=data.asked_at
            )
    elif data.plan_item_id is not None:
        question.turn_id = await interview_service.add_spoken_question(
            session,
            attempt,
            await _get_application(session, attempt),
            key=data.plan_item_id,
            asked_at=data.asked_at,
        )


async def save_answer(
    session: AsyncSession, interview_id: str, question_id: str, data: AnswerUpdate
) -> None:
    """Save the answer. A later part of it arrives as a new, longer text."""
    locked = await _lock_attempt(session, interview_id)
    await _get_interview(session, interview_id)
    question = await _get_question(session, interview_id, question_id, lock=True)
    if question is None:
        raise QuestionNotFoundError
    # A delayed retry of an earlier part must not replace the longer answer
    if question.answered_at is None or question.answered_at <= data.answered_at:
        question.answer_text = data.answer_text
        question.answered_at = data.answered_at
        question.mark_updated(None)
        if locked is not None and _takes_speech(locked[0]):
            attempt_service.note_contact(locked[0], datetime.now(UTC))
            if question.turn_id is not None:
                await interview_service.save_spoken_answer(
                    session, question.turn_id, data.answer_text, data.answered_at
                )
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
    """End the call. The first result stays. The end of the round starts the marking."""
    locked = await _lock_attempt(session, interview_id)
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
    if locked is not None and _takes_speech(locked[0]):
        await _end_round(session, *locked, data.end_reason)
    await session.commit()


async def _end_round(
    session: AsyncSession, attempt: Attempt, step: CampaignStep, reason: EndReason
) -> None:
    """After a lost call or an error the round stays open, so the candidate can return."""
    if reason in (EndReason.CANDIDATE_LEFT, EndReason.ERROR):
        return
    if reason == EndReason.CANDIDATE_PAUSED:
        # Only a person can offer another day
        attempt_service.stop_session(attempt)
        return
    submitted_by = (
        SubmittedBy.TIME if reason == EndReason.TIME_UP else SubmittedBy.CANDIDATE
    )
    await attempt_service.finish_attempt(session, attempt, step, submitted_by)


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
    # A real candidate joins only with their own session
    if interview.attempt_id is not None:
        raise InterviewNotFoundError
    if interview.status in ENDED_STATUSES:
        raise InterviewEndedError
    # Ends the transaction, so the database connection is free while LiveKit answers
    await session.commit()
    return await _open_voice_session(interview_id, f"{ROOM_PREFIX}{interview_id}")


async def start_candidate_session(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> VoiceSessionRead:
    """Let a candidate speak their interview round, or join the call again."""
    attempt, step = await attempt_service.get_own_attempt(
        session, candidate, attempt_id, for_update=True
    )
    if step.kind != StepKind.INTERVIEW:
        raise NotFoundError
    if attempt.state == AttemptState.SUBMITTED:
        raise InterviewFinishedError
    if candidate.application.text_only:
        raise ModeNotAvailableError
    now = datetime.now(UTC)
    attempt_service.note_contact(attempt, now)
    if attempt.state == AttemptState.NEEDS_TEAM:
        # The team must see that it stopped
        await session.commit()
        raise InterviewStoppedError
    if (attempt.deadline_at - now).total_seconds() < MIN_CALL_SECONDS:
        raise InterviewTimeUpError
    if not await interview_service.list_open_questions(
        session, candidate.application, attempt.id
    ):
        raise AllAnsweredError

    attempt.mode = AttemptMode.VOICE
    interview_id = await session.scalar(
        select(Interview.id)
        .where(
            Interview.attempt_id == attempt.id,
            Interview.status.not_in(ENDED_STATUSES),
            Interview.deleted_at.is_(None),
        )
        .limit(1)
    )
    if interview_id is None:
        interview_id = generate_id()
        interview = Interview(
            id=interview_id,
            organisation_id=candidate.application.organisation_id,
            attempt_id=attempt.id,
            status=InterviewStatus.SCHEDULED,
        )
        interview.mark_created(None)
        session.add(interview)
    # Ends the transaction, so the database connection is free while LiveKit answers
    await session.commit()
    return await _open_voice_session(interview_id, f"{ROOM_PREFIX}{interview_id}")


async def start_fixture_session() -> VoiceSessionRead:
    """Run the agent's sample interview in a room of its own. Nothing is read or saved."""
    room = f"{ROOM_PREFIX}{FIXTURE_INTERVIEW}-{generate_id()}"
    return await _open_voice_session(FIXTURE_INTERVIEW, room)
