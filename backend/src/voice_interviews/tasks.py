"""Work of the background worker for voice interviews."""

import json
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, case, exists, func, or_, select

from src.ai.config import ai_settings
from src.ai.constants import AIErrorCode
from src.ai.service import generate
from src.attempts.models import Attempt
from src.attempts.utils import is_quote_in, mentions_honesty
from src.audit.service import record_event
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.candidates.constants import FINAL_STAGES
from src.candidates.models import Application, Resume
from src.database import async_session_factory
from src.exceptions import AppError, ExternalServiceError
from src.interviews.models import (
    CandidateQuestion,
    InterviewTurn,
    InterviewWindow,
)
from src.messages import service as message_service
from src.messages.constants import MessageTemplate
from src.models import generate_id
from src.questions.models import InterviewQuestion, TestQuestion
from src.reviews.models import StepLeftOut
from src.voice_interviews import service
from src.voice_interviews.constants import (
    EVALUATION_FEATURE,
    EVALUATION_INSTRUCTIONS,
    EVALUATION_PROMPT_VERSION,
    MAX_CLAIMS,
    RECOVERY_WINDOW,
    START_LIMIT,
    SWEEP_BATCH,
    AuditAction,
    EvaluationStatus,
    SessionStatus,
)
from src.voice_interviews.models import (
    ChatMessage,
    InterviewEvaluation,
    InterviewEvent,
    InterviewInvitation,
    VoiceSession,
)
from src.voice_interviews.schemas import SuggestedEvaluation
from voice_agent import contract as live_contract

logger = logging.getLogger(__name__)

# The email after the candidate ended the interview early


async def email_interview_ended(job: BackgroundJob) -> None:
    async with async_session_factory() as session:
        application = await session.scalar(
            select(Application)
            .join(VoiceSession, VoiceSession.application_id == Application.id)
            .where(
                VoiceSession.id == job.subject_id,
                VoiceSession.organisation_id == job.organisation_id,
                VoiceSession.deleted_at.is_(None),
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
        )
        if application is None:
            return
        await message_service.queue_message(
            session,
            application=application,
            template=MessageTemplate.INTERVIEW_ENDED,
            # A job can run twice, but the email goes out once
            dedupe_key=f"{MessageTemplate.INTERVIEW_ENDED}:{job.subject_id}",
            actor_id=None,
        )
        await session.commit()


# Assessment


@dataclass
class _Material:
    content: dict[str, Any]
    # Everything the candidate said or wrote for each question
    answers: dict[str, list[str]]
    skills: set[str]
    limitations: list[str]
    hints: int
    unanswered: int


async def evaluate_interview(job: BackgroundJob) -> None:
    """Assess a finished interview. It runs apart from the call and from the marks."""
    try:
        await _evaluate(job)
    except (ExternalServiceError, JobFailedError) as exc:
        if not exc.can_retry or job.attempts >= job.max_attempts:
            await _set_failed(job.subject_id)
        raise
    except Exception:
        if job.attempts >= job.max_attempts:
            await _set_failed(job.subject_id)
        raise


async def _set_failed(session_id: str) -> None:
    async with async_session_factory() as session:
        await service.set_evaluation_failed(session, session_id)


async def _evaluate(job: BackgroundJob) -> None:
    material = await _load_material(job.subject_id)
    if material is None:
        return
    has_answers = any(
        text.strip() for texts in material.answers.values() for text in texts
    )
    if has_answers:
        if ai_settings.AI_PROVIDER == "demo":
            # An assessment is never made up
            raise JobFailedError(AIErrorCode.NOT_CONFIGURED)
        suggestion = await generate(
            SuggestedEvaluation,
            instructions=EVALUATION_INSTRUCTIONS,
            content=json.dumps(material.content, ensure_ascii=False),
            feature=EVALUATION_FEATURE,
            prompt_version=EVALUATION_PROMPT_VERSION,
            organisation_id=job.organisation_id,
        )
    else:
        suggestion = SuggestedEvaluation(
            questions=[],
            skills=[],
            limitations=[],
            summary="The interview has no answers, so nothing could be assessed.",
        )
    await _save_evaluation(job.subject_id, material, suggestion)


async def _load_material(session_id: str) -> _Material | None:
    async with async_session_factory() as session:
        voice = await session.scalar(
            select(VoiceSession)
            .join(Application, Application.id == VoiceSession.application_id)
            .where(
                VoiceSession.id == session_id,
                VoiceSession.deleted_at.is_(None),
                VoiceSession.evaluation_status == EvaluationStatus.PROCESSING,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
        )
        if voice is None:
            return None
        turns = (
            await session.execute(
                select(
                    InterviewTurn,
                    InterviewQuestion.expected_points,
                    TestQuestion.expected_points,
                    CandidateQuestion.expected_points,
                )
                .outerjoin(
                    InterviewQuestion,
                    and_(
                        InterviewQuestion.id == InterviewTurn.question_id,
                        InterviewQuestion.deleted_at.is_(None),
                    ),
                )
                .outerjoin(
                    TestQuestion,
                    and_(
                        TestQuestion.id == InterviewTurn.test_question_id,
                        TestQuestion.deleted_at.is_(None),
                    ),
                )
                .outerjoin(
                    CandidateQuestion,
                    and_(
                        CandidateQuestion.id == InterviewTurn.candidate_question_id,
                        CandidateQuestion.deleted_at.is_(None),
                    ),
                )
                .where(
                    InterviewTurn.attempt_id == voice.attempt_id,
                    InterviewTurn.deleted_at.is_(None),
                )
                .order_by(InterviewTurn.position)
            )
        ).all()
        chat = await session.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.session_id == voice.id,
                ChatMessage.sender == "candidate",
                ChatMessage.turn_id.is_not(None),
                ChatMessage.deleted_at.is_(None),
            )
            .order_by(ChatMessage.sent_at)
        )
        written: dict[str, list[str]] = defaultdict(list)
        for message in chat:
            written[message.turn_id or ""].append(message.body)
        events = (
            await session.scalars(
                select(InterviewEvent).where(
                    InterviewEvent.session_id == voice.id,
                    InterviewEvent.type.in_(["hint", "language", "evidence"]),
                    InterviewEvent.deleted_at.is_(None),
                )
            )
        ).all()
        resume_items = await session.scalar(
            select(Resume.match_items).where(
                Resume.application_id == voice.application_id,
                Resume.deleted_at.is_(None),
            )
        )

    hinted = {event.turn_id for event in events if event.type == "hint"}
    screens: dict[str, list[str]] = defaultdict(list)
    for event in events:
        if event.type == "evidence" and event.turn_id:
            screens[event.turn_id].append(event.detail)
    limitations = []
    if voice.status != SessionStatus.FINISHED:
        limitations.append("The interview broke off, so some questions were not asked.")
    if voice.end_reason == live_contract.EndReason.TIME_UP:
        limitations.append("The time ended before every question was asked.")
    if any(event.type == "language" for event in events):
        limitations.append("Some words were not in English and could not be assessed.")

    answers: dict[str, list[str]] = {}
    questions = []
    for turn, points, test_points, resume_points in turns:
        # What was said can already hold the chat message
        extra = [text for text in written[turn.id] if text not in turn.answer]
        answers[turn.id] = [turn.answer, *extra]
        questions.append(
            {
                "turn_id": turn.id,
                "follow_up_to": turn.parent_id,
                "question": turn.body,
                "skill": turn.skill_name,
                "expected_points": points or test_points or resume_points or [],
                "answer": turn.answer,
                "written_answer": "\n\n".join(extra),
                # What the interviewers read on the shared screen, not the candidate
                "shared_screen": screens[turn.id],
                "used_hint": turn.id in hinted,
            }
        )
    job_context = voice.plan["job"]
    return _Material(
        content={
            "job": job_context,
            "resume_matches": [
                {"result": item.get("result"), "quote": item.get("quote")}
                for item in resume_items or []
            ],
            "questions": questions,
            "known_limitations": limitations,
        },
        answers=answers,
        skills={question["skill"] for question in questions if question["skill"]},
        limitations=limitations,
        hints=sum(event.type == "hint" for event in events),
        unanswered=sum(turn.status == "unanswered" for turn, *_ in turns),
    )


async def _save_evaluation(
    session_id: str, material: _Material, suggestion: SuggestedEvaluation
) -> None:
    """Keep only what the answers prove. A quote nobody said removes the level."""
    every_answer = [text for texts in material.answers.values() for text in texts]
    questions = []
    for item in suggestion.questions:
        if item.turn_id not in material.answers:
            continue
        values = item.model_dump()
        _check(values, material.answers[item.turn_id])
        questions.append(values)
    skills = []
    for skill in suggestion.skills:
        if skill.skill in material.skills:
            values = skill.model_dump()
            _check(values, every_answer)
            skills.append(values)
    summary = suggestion.summary.strip()
    values = {
        "summary": "" if mentions_honesty(summary) else summary,
        "questions": questions,
        "skills": skills,
        "limitations": list(
            dict.fromkeys([*material.limitations, *suggestion.limitations])
        ),
        "hints_used": material.hints,
        "unanswered": material.unanswered,
        "prompt_version": EVALUATION_PROMPT_VERSION,
    }
    async with async_session_factory() as session:
        voice = await service.lock_session(session, session_id)
        if voice is None or voice.evaluation_status != EvaluationStatus.PROCESSING:
            # The person's data was deleted in the meantime
            return
        row = await session.scalar(
            select(InterviewEvaluation).where(
                InterviewEvaluation.session_id == session_id
            )
        )
        if row is None:
            row = InterviewEvaluation(id=generate_id(), session_id=session_id)
            row.mark_created(None)
            session.add(row)
        for name, value in values.items():
            setattr(row, name, value)
        row.mark_updated(None)
        voice.evaluation_status = EvaluationStatus.READY
        voice.mark_updated(None)
        await session.commit()


def _check(values: dict[str, Any], answers: list[str]) -> None:
    if values["level"] != "not_shown" and not is_quote_in(values["evidence"], answers):
        values["level"] = "not_shown"
        values["reason"] = "No exact words of an answer support a level."
    if values["level"] == "not_shown":
        values["evidence"] = ""
    if mentions_honesty(values["reason"]):
        values["reason"] = ""


# Regular work


async def recover_stale_sessions() -> None:
    """Send a new agent after a crash, and give up when none could take over."""
    now = datetime.now(UTC)
    async with async_session_factory() as session:
        rows = await session.execute(
            select(VoiceSession.id, VoiceSession.room, VoiceSession.status)
            .where(
                VoiceSession.deleted_at.is_(None),
                or_(
                    and_(
                        VoiceSession.status == SessionStatus.LIVE,
                        VoiceSession.lease_expires_at < now,
                    ),
                    and_(
                        VoiceSession.status == SessionStatus.READY,
                        VoiceSession.updated_at < now - START_LIMIT,
                    ),
                ),
            )
            .order_by(VoiceSession.updated_at)
            .limit(SWEEP_BATCH)
        )
        stale = [(row[0], row[1], row[2]) for row in rows]
    await _for_each(stale, _recover_one)


async def _for_each(items: list[Any], run: Callable[..., Awaitable[None]]) -> None:
    for item in items:
        try:
            await run(*item)
        except Exception as exc:
            # One broken row must not stop the others. Tried again in a minute
            logger.error("%s %s: %s", run.__name__, item[0], type(exc).__name__)


async def _recover_one(session_id: str, room: str, status: str) -> None:
    now = datetime.now(UTC)
    async with async_session_factory() as session:
        voice = await service.lock_session(session, session_id)
        if voice is None or voice.status != status:
            return
        lease_end = voice.lease_expires_at
        if status == SessionStatus.LIVE and (lease_end is None or lease_end >= now):
            return
        is_over = (
            lease_end is None
            or lease_end < now - RECOVERY_WINDOW
            or voice.lease_epoch >= MAX_CLAIMS
        )
        if is_over:
            await service.end_session(
                session,
                voice,
                status=SessionStatus.FAILED,
                end_reason=live_contract.EndReason.ERROR,
            )
        plan = voice.plan
        await session.commit()
    if is_over:
        await service.close_room(room)
        return
    try:
        await service.send_agent(session_id, room, plan)
    except AppError as exc:
        logger.warning("Agent not sent again: %s", type(exc).__name__)


async def mark_no_shows() -> None:
    """Note invitations whose time passed and that nobody used."""
    ends_at = case(
        (
            InterviewInvitation.step_id.is_not(None),
            # A later interview has its own time
            func.coalesce(InterviewWindow.ends_at, InterviewInvitation.ends_at),
        ),
        else_=InterviewInvitation.ends_at,
    )
    async with async_session_factory() as session:
        rows = await session.execute(
            select(InterviewInvitation, Application.organisation_id)
            .join(Application, Application.id == InterviewInvitation.application_id)
            .outerjoin(
                InterviewWindow,
                and_(
                    InterviewWindow.application_id == Application.id,
                    or_(
                        InterviewWindow.step_id == InterviewInvitation.step_id,
                        InterviewWindow.step_id.is_(None),
                    ),
                    InterviewWindow.deleted_at.is_(None),
                ),
            )
            .where(
                InterviewInvitation.revoked_at.is_(None),
                InterviewInvitation.no_show_at.is_(None),
                InterviewInvitation.deleted_at.is_(None),
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
                ends_at < datetime.now(UTC),
                # Everyone with a time has an invitation, also after a decision
                Application.stage.not_in(FINAL_STAGES),
                ~exists().where(
                    StepLeftOut.application_id == InterviewInvitation.application_id,
                    StepLeftOut.step_id == InterviewInvitation.step_id,
                    StepLeftOut.deleted_at.is_(None),
                ),
                # Also not in writing, on the personal page
                ~exists().where(
                    Attempt.application_id == InterviewInvitation.application_id,
                    Attempt.step_id.is_not_distinct_from(InterviewInvitation.step_id),
                    Attempt.created_at >= InterviewInvitation.created_at,
                    Attempt.deleted_at.is_(None),
                ),
            )
            .limit(SWEEP_BATCH)
            .with_for_update(of=InterviewInvitation, skip_locked=True)
        )
        for invitation, organisation_id in rows.all():
            invitation.no_show_at = datetime.now(UTC)
            invitation.mark_updated(None)
            record_event(
                session,
                action=AuditAction.NO_SHOW,
                entity_type="application",
                entity_id=invitation.application_id,
                organisation_id=organisation_id,
                after={"invitation_id": invitation.id},
            )
        await session.commit()
