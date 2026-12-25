import asyncio
import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import ColumnElement, and_, exists, or_, select, update

from src.ai.config import ai_settings
from src.ai.constants import AIErrorCode
from src.ai.exceptions import AIError
from src.ai.service import generate
from src.attempts import service
from src.attempts.constants import (
    AI_CALLS_AT_ONCE,
    CLOSE_EXPIRED_BATCH,
    DROP_AFTER,
    INTERVIEW_OVERTIME,
    LATE_ANSWER_ALLOWANCE,
    MARK_ATTEMPT_JOB,
    MARKING_FEATURE,
    MARKING_INSTRUCTIONS,
    MARKING_PROMPT_VERSION,
    RECONNECT_LIMIT,
    AttemptState,
    MarkedBy,
    SubmittedBy,
)
from src.attempts.models import Attempt, Mark, TestAnswer
from src.attempts.schemas import SuggestedMark
from src.attempts.utils import is_quote_in, mentions_honesty
from src.background_jobs import service as job_service
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.campaigns.constants import StepKind
from src.campaigns.models import CampaignSkill, CampaignStep
from src.candidates.models import Application
from src.database import async_session_factory
from src.gd_evaluations.constants import EvaluationStatus as DiscussionStatus
from src.gd_evaluations.models import DiscussionEvaluation
from src.interviews.constants import TurnKind
from src.interviews.models import CandidateQuestion, InterviewTurn
from src.questions.constants import QuestionType
from src.questions.models import InterviewQuestion, TestQuestion
from src.reports.constants import RECOMMEND_JOB
from src.voice_interviews.constants import RUNNING_STATUSES
from src.voice_interviews.models import VoiceSession

logger = logging.getLogger(__name__)

# Marks


@dataclass
class AnswerToMark:
    """Everything the AI may see about one answer. Never the candidate's name."""

    mark_id: str
    question: str
    skill: str
    score_guide: Any
    expected_points: list[str]
    answer: str
    # A voice interview can ask more than one
    follow_ups: list[tuple[str, str]] = field(default_factory=list)


# A person's mark, or an earlier suggestion, is never replaced
UNTOUCHED = and_(
    Mark.score.is_(None),
    Mark.marked_by == MarkedBy.PERSON,
    Mark.changed_at.is_(None),
    Mark.changed_by.is_(None),
    Mark.deleted_at.is_(None),
)


async def mark_attempt(job: BackgroundJob) -> None:
    """Suggest marks for written and interview answers. The rest waits for a person."""
    if (
        ai_settings.AI_PROVIDER == "demo"
        or not ai_settings.OPEN_AI_API_KEY.get_secret_value()
    ):
        return
    answers = await _load_answers(job)
    limit = asyncio.Semaphore(AI_CALLS_AT_ONCE)
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(_mark_answer(answer, job.organisation_id, limit))
            for answer in answers
        ]
    errors = [error for task in tasks if (error := task.result()) is not None]
    if errors:
        # The other marks are saved, so a new try only asks for the missing ones
        raise next((error for error in errors if error.can_retry), errors[0])
    await queue_recommendation(job.subject_id, job.organisation_id)


async def queue_recommendation(attempt_id: str, organisation_id: str | None) -> None:
    """After the last round, AI sums up the whole application for the recruiter.

    Marks and the score of a group discussion are made at the same time. Whichever is
    done last starts it, so that it knows the whole score.
    """
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(Attempt.application_id, CampaignStep)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .join(Application, Application.id == Attempt.application_id)
                .where(
                    Attempt.id == attempt_id,
                    Attempt.state == AttemptState.SUBMITTED,
                    Attempt.deleted_at.is_(None),
                    Application.organisation_id == organisation_id,
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                )
            )
        ).one_or_none()
        if row is None or organisation_id is None:
            return
        application_id, step = row
        is_waiting = await session.scalar(
            select(
                or_(
                    exists().where(
                        VoiceSession.attempt_id == attempt_id,
                        VoiceSession.deleted_at.is_(None),
                        DiscussionEvaluation.session_id == VoiceSession.id,
                        DiscussionEvaluation.is_current,
                        DiscussionEvaluation.status == DiscussionStatus.PROCESSING,
                        DiscussionEvaluation.deleted_at.is_(None),
                    ),
                    # A running one could be at this very check, so it does not wait
                    exists().where(
                        BackgroundJob.kind == MARK_ATTEMPT_JOB,
                        BackgroundJob.subject_id == attempt_id,
                        BackgroundJob.status == JobStatus.QUEUED,
                        BackgroundJob.deleted_at.is_(None),
                    ),
                )
            )
        )
        if is_waiting:
            return
        later = await session.scalar(
            select(
                exists().where(
                    CampaignStep.campaign_job_id == step.campaign_job_id,
                    CampaignStep.position > step.position,
                    CampaignStep.deleted_at.is_(None),
                )
            )
        )
        if not later:
            await job_service.add_job(
                session,
                kind=RECOMMEND_JOB,
                subject_type=Application.__tablename__,
                subject_id=application_id,
                organisation_id=organisation_id,
                actor_id=None,
            )
            await session.commit()


async def _load_answers(job: BackgroundJob) -> list[AnswerToMark]:
    async with async_session_factory() as session:
        attempt_id = await session.scalar(
            select(Attempt.id)
            .join(Application, Application.id == Attempt.application_id)
            .where(
                Attempt.id == job.subject_id,
                Attempt.state == AttemptState.SUBMITTED,
                Attempt.deleted_at.is_(None),
                Application.organisation_id == job.organisation_id,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
        )
        if attempt_id is None:
            return []

        test_rows = await session.execute(
            select(Mark.id, TestQuestion, TestAnswer.value, CampaignSkill)
            .join(TestQuestion, TestQuestion.id == Mark.question_id)
            .join(
                TestAnswer,
                and_(
                    TestAnswer.attempt_id == Mark.attempt_id,
                    TestAnswer.question_id == Mark.question_id,
                ),
            )
            .join(CampaignSkill, CampaignSkill.id == TestQuestion.skill_id)
            .where(
                Mark.attempt_id == attempt_id,
                UNTOUCHED,
                TestQuestion.type.in_([QuestionType.WRITTEN, QuestionType.CASE]),
                TestQuestion.deleted_at.is_(None),
                TestAnswer.deleted_at.is_(None),
                CampaignSkill.deleted_at.is_(None),
            )
        )
        answers = [
            AnswerToMark(
                mark_id=mark_id,
                question=question.body,
                skill=skill.name,
                score_guide=skill.score_guide,
                expected_points=question.expected_points,
                answer=value.get("text", ""),
            )
            for mark_id, question, value, skill in test_rows
        ]

        turn_rows = await session.execute(
            select(
                Mark.id,
                InterviewTurn,
                CampaignSkill,
                InterviewQuestion.expected_points,
                CandidateQuestion.expected_points,
                TestQuestion.expected_points,
            )
            .join(InterviewTurn, InterviewTurn.id == Mark.turn_id)
            .join(CampaignSkill, CampaignSkill.id == InterviewTurn.skill_id)
            .outerjoin(
                InterviewQuestion,
                and_(
                    InterviewQuestion.id == InterviewTurn.question_id,
                    InterviewQuestion.deleted_at.is_(None),
                ),
            )
            .outerjoin(
                CandidateQuestion,
                and_(
                    CandidateQuestion.id == InterviewTurn.candidate_question_id,
                    CandidateQuestion.deleted_at.is_(None),
                ),
            )
            # The question about the candidate's own test answer
            .outerjoin(
                TestQuestion,
                and_(
                    TestQuestion.id == InterviewTurn.test_question_id,
                    TestQuestion.deleted_at.is_(None),
                ),
            )
            .where(
                Mark.attempt_id == attempt_id,
                UNTOUCHED,
                InterviewTurn.deleted_at.is_(None),
                CampaignSkill.deleted_at.is_(None),
            )
        )
        follow_ups: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for turn in await session.scalars(
            select(InterviewTurn)
            .where(
                InterviewTurn.attempt_id == attempt_id,
                InterviewTurn.kind == TurnKind.FOLLOW_UP,
                InterviewTurn.deleted_at.is_(None),
            )
            .order_by(InterviewTurn.position)
        ):
            follow_ups[turn.parent_id or ""].append((turn.body, turn.answer))
        for mark_id, turn, skill, points, resume_points, test_points in turn_rows:
            answers.append(
                AnswerToMark(
                    mark_id=mark_id,
                    question=turn.body,
                    skill=skill.name,
                    score_guide=skill.score_guide,
                    expected_points=points or resume_points or test_points or [],
                    answer=turn.answer,
                    follow_ups=follow_ups[turn.id],
                )
            )
    # A skipped answer stays without a mark until a person decides
    return [answer for answer in answers if answer.answer.strip()]


async def _mark_answer(
    answer: AnswerToMark, organisation_id: str | None, limit: asyncio.Semaphore
) -> AIError | None:
    """Mark one answer and save it at once. An AI problem is returned, not raised."""
    content = {
        "question": answer.question,
        "skill": answer.skill,
        "score_guide": answer.score_guide,
        "expected_points": [
            {"number": number, "point": point}
            for number, point in enumerate(answer.expected_points, start=1)
        ],
        "answer": answer.answer,
    }
    if len(answer.follow_ups) == 1:
        question, reply = answer.follow_ups[0]
        content["follow_up_question"] = question
        content["follow_up_answer"] = reply
    elif answer.follow_ups:
        content["follow_ups"] = [
            {"question": question, "answer": reply}
            for question, reply in answer.follow_ups
        ]
    async with limit:
        try:
            suggestion = await generate(
                SuggestedMark,
                instructions=MARKING_INSTRUCTIONS,
                content=json.dumps(content, ensure_ascii=False),
                feature=MARKING_FEATURE,
                prompt_version=MARKING_PROMPT_VERSION,
                organisation_id=organisation_id,
            )
        except AIError as exc:
            # A declined answer is one for a person; asking again would not help
            return None if exc.code == AIErrorCode.DECLINED else exc
    if _is_usable(suggestion, answer):
        await _save_suggestion(answer, suggestion)
    return None


def _is_usable(suggestion: SuggestedMark, answer: AnswerToMark) -> bool:
    return (
        0 <= suggestion.score <= 100
        and is_quote_in(
            suggestion.quote,
            [answer.answer, *(reply for _, reply in answer.follow_ups)],
        )
        and not mentions_honesty(suggestion.reason)
    )


async def _save_suggestion(answer: AnswerToMark, suggestion: SuggestedMark) -> None:
    covered = set(suggestion.covered_points)
    points = list(enumerate(answer.expected_points, start=1))
    async with async_session_factory() as session:
        await session.execute(
            update(Mark)
            .where(
                Mark.id == answer.mark_id,
                # A person may have marked it while the AI was working
                UNTOUCHED,
                # Or the candidate's data was removed
                exists().where(
                    Attempt.id == Mark.attempt_id,
                    Attempt.deleted_at.is_(None),
                    Application.id == Attempt.application_id,
                    Application.withdrawn_at.is_(None),
                ),
            )
            .values(
                score=suggestion.score,
                marked_by=MarkedBy.AI,
                reason=suggestion.reason.strip(),
                quote=suggestion.quote.strip(),
                covered_points=[point for number, point in points if number in covered],
                missed_points=[
                    point for number, point in points if number not in covered
                ],
                updated_by=None,
            )
            .execution_options(synchronize_session=False)
        )
        await session.commit()


# Time limits


def _is_due(now: datetime) -> ColumnElement[bool]:
    """Attempts that need a change now. Test and interview follow different rules.

    A live voice interview has its own clock: `src/voice_interviews/tasks.py`.
    """
    is_by_voice = exists().where(
        VoiceSession.attempt_id == Attempt.id,
        VoiceSession.status.in_(RUNNING_STATUSES),
    )
    return ~is_by_voice & or_(
        and_(
            CampaignStep.kind == StepKind.TEST,
            Attempt.state == AttemptState.OPEN,
            Attempt.deadline_at < now - LATE_ANSWER_ALLOWANCE,
        ),
        and_(
            CampaignStep.kind == StepKind.INTERVIEW,
            Attempt.state == AttemptState.OPEN,
            or_(
                Attempt.last_seen_at < now - DROP_AFTER,
                Attempt.deadline_at < now - INTERVIEW_OVERTIME,
            ),
        ),
        and_(
            CampaignStep.kind == StepKind.INTERVIEW,
            Attempt.state == AttemptState.DROPPED,
            Attempt.last_seen_at < now - RECONNECT_LIMIT,
        ),
    )


async def close_expired() -> None:
    """Submit tests whose time is over, and notice interviews that lost contact."""
    last_id = ""
    while True:
        async with async_session_factory() as session:
            rows = await session.scalars(
                select(Attempt.id)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .join(Application, Application.id == Attempt.application_id)
                .where(
                    Attempt.id > last_id,
                    Attempt.deleted_at.is_(None),
                    CampaignStep.deleted_at.is_(None),
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                    _is_due(datetime.now(UTC)),
                )
                .order_by(Attempt.id)
                .limit(CLOSE_EXPIRED_BATCH)
            )
            attempt_ids = list(rows)
        for attempt_id in attempt_ids:
            try:
                await _close_one(attempt_id)
            except Exception as exc:
                # One broken attempt must not stop the others. Tried again in a minute
                logger.error("Attempt %s: %s", attempt_id, type(exc).__name__)
        if len(attempt_ids) < CLOSE_EXPIRED_BATCH:
            return
        last_id = attempt_ids[-1]


async def _close_one(attempt_id: str) -> None:
    async with async_session_factory() as session:
        now = datetime.now(UTC)
        # Checked again under the lock: the candidate may have come back or submitted
        row = (
            await session.execute(
                select(Attempt, CampaignStep)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .where(
                    Attempt.id == attempt_id,
                    Attempt.deleted_at.is_(None),
                    _is_due(now),
                )
                .with_for_update(of=Attempt, skip_locked=True)
            )
        ).one_or_none()
        if row is None:
            return
        attempt, step = row[0], row[1]
        silent = now - attempt.last_seen_at
        if step.kind == StepKind.TEST or silent <= DROP_AFTER:
            await service.finish_attempt(session, attempt, step, SubmittedBy.TIME)
        elif silent > RECONNECT_LIMIT:
            service.stop_session(attempt)
        else:
            attempt.state = AttemptState.DROPPED
            attempt.dropped_at = attempt.last_seen_at
            attempt.mark_updated(None)
        await session.commit()
