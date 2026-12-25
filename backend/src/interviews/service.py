import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts import service as attempt_service
from src.attempts.constants import (
    EXTRA_TIME_FACTOR,
    AttemptMode,
    AttemptState,
    SubmittedBy,
)
from src.attempts.models import Attempt, SecondTry, TestAnswer
from src.audit.service import record_event
from src.auth.service import AuthContext
from src.campaigns.constants import CampaignStatus, StepKind
from src.campaigns.models import Campaign, CampaignStep
from src.candidate_portal.dependencies import CandidateContext
from src.candidates import service as candidate_service
from src.candidates.constants import Stage
from src.candidates.models import Application
from src.exceptions import NotFoundError
from src.interviews.constants import (
    MANAGER_QUESTIONS,
    MANAGER_QUESTIONS_WITHOUT_OWN_ANSWER,
    MAX_DOMAIN_QUESTIONS,
    MAX_HR_QUESTIONS,
    OWN_ANSWER_FOLLOW_UP,
    OWN_ANSWER_QUESTION,
    OWN_ANSWER_QUOTE_LENGTH,
    AuditAction,
    InterviewMessage,
    TurnKind,
)
from src.interviews.exceptions import (
    InterviewFinishedError,
    InterviewStoppedError,
    NoInterviewQuestionsError,
    NotCurrentTurnError,
    RequestIdUsedError,
    WindowNotAllowedError,
)
from src.interviews.models import InterviewTurn, InterviewWindow
from src.interviews.schemas import (
    InterviewProgress,
    InterviewRead,
    TurnAnswerRequest,
    TurnAnswerResult,
    TurnQuestion,
    TurnRead,
    WindowRead,
    WindowResult,
    WindowSaved,
    WindowUpdate,
)
from src.interviews.utils import is_short_answer, shorten_quote, window_state
from src.messages import service as message_service
from src.messages.constants import MessageTemplate
from src.questions import service as question_service
from src.questions.constants import InterviewerRole, QuestionType
from src.questions.models import TestQuestion
from src.reviews.models import StepLeftOut

# The question plan. It is never saved: questions are locked once someone starts, so
# the same rows give the same plan at every turn


@dataclass(frozen=True)
class PlannedQuestion:
    asked_by: str
    kind: TurnKind
    skill_id: str
    body: str
    follow_up: str
    question_id: str | None = None
    test_question_id: str | None = None

    @property
    def key(self) -> str:
        """The ID of the question behind it. It is unique in the plan."""
        return self.question_id or self.test_question_id or ""


async def _plan_own_answer(
    session: AsyncSession, application_id: str
) -> PlannedQuestion | None:
    """Ask about the first written or case answer of the latest finished test."""
    latest_test = (
        select(Attempt.id)
        .join(CampaignStep, CampaignStep.id == Attempt.step_id)
        .where(
            Attempt.application_id == application_id,
            Attempt.state == AttemptState.SUBMITTED,
            Attempt.deleted_at.is_(None),
            CampaignStep.kind == StepKind.TEST,
            CampaignStep.deleted_at.is_(None),
        )
        .order_by(Attempt.number.desc())
        .limit(1)
        .scalar_subquery()
    )
    rows = await session.execute(
        select(TestAnswer.value, TestQuestion.id, TestQuestion.skill_id)
        .join(TestQuestion, TestQuestion.id == TestAnswer.question_id)
        .where(
            TestAnswer.attempt_id == latest_test,
            TestAnswer.deleted_at.is_(None),
            TestQuestion.type.in_([QuestionType.WRITTEN, QuestionType.CASE]),
            TestQuestion.deleted_at.is_(None),
        )
        .order_by(TestQuestion.position, TestQuestion.created_at, TestQuestion.id)
    )
    for value, question_id, skill_id in rows:
        answer = value.get("text") if isinstance(value, dict) else None
        if isinstance(answer, str) and answer.strip():
            return PlannedQuestion(
                asked_by=InterviewerRole.DOMAIN,
                kind=TurnKind.OWN_ANSWER,
                skill_id=skill_id,
                body=OWN_ANSWER_QUESTION.format(
                    quote=shorten_quote(answer, OWN_ANSWER_QUOTE_LENGTH)
                ),
                follow_up=OWN_ANSWER_FOLLOW_UP,
                test_question_id=question_id,
            )
    return None


async def _build_plan(
    session: AsyncSession, application: Application
) -> list[PlannedQuestion]:
    """HR, then domain, then the candidate's own answer, then the manager."""
    questions = await question_service.list_interview_questions(
        session, application.campaign_job_id
    )
    own_answer = await _plan_own_answer(session, application.id)

    def pick(role: InterviewerRole, limit: int) -> list[PlannedQuestion]:
        chosen = [question for question in questions if question.asked_by == role]
        return [
            PlannedQuestion(
                asked_by=question.asked_by,
                kind=TurnKind.QUESTION,
                skill_id=question.skill_id,
                body=question.body,
                follow_up=question.follow_up,
                question_id=question.id,
            )
            for question in chosen[:limit]
        ]

    return [
        *pick(InterviewerRole.HR, MAX_HR_QUESTIONS),
        *pick(InterviewerRole.DOMAIN, MAX_DOMAIN_QUESTIONS),
        *([own_answer] if own_answer else []),
        *pick(
            InterviewerRole.MANAGER,
            MANAGER_QUESTIONS if own_answer else MANAGER_QUESTIONS_WITHOUT_OWN_ANSWER,
        ),
    ]


def _find_follow_up(turn: InterviewTurn, plan: Sequence[PlannedQuestion]) -> str | None:
    """The follow-up to ask after this answer, if any. A follow-up never gets one."""
    if turn.kind == TurnKind.FOLLOW_UP or not turn.answer:
        return None
    is_short = is_short_answer(turn.answer)
    if turn.kind == TurnKind.OWN_ANSWER:
        return OWN_ANSWER_FOLLOW_UP if is_short else None
    if not is_short and turn.asked_by != InterviewerRole.DOMAIN:
        return None
    for planned in plan:
        if planned.question_id == turn.question_id:
            return planned.follow_up.strip() or None
    return None


def _find_next_question(
    turns: Sequence[InterviewTurn], plan: Sequence[PlannedQuestion]
) -> PlannedQuestion | None:
    """The first planned question that was not asked yet."""
    asked = {turn.question_id for turn in turns if turn.question_id}
    own_answer_asked = any(turn.kind == TurnKind.OWN_ANSWER for turn in turns)
    for planned in plan:
        if planned.kind == TurnKind.OWN_ANSWER:
            if not own_answer_asked:
                return planned
        elif planned.question_id not in asked:
            return planned
    return None


def _measure_progress(
    turns: Sequence[InterviewTurn], plan: Sequence[PlannedQuestion]
) -> InterviewProgress:
    now = sum(turn.kind != TurnKind.FOLLOW_UP for turn in turns)
    return InterviewProgress(now=now, about=max(now, len(plan)))


# Turns


async def _list_turns(session: AsyncSession, attempt_id: str) -> list[InterviewTurn]:
    rows = await session.scalars(
        select(InterviewTurn)
        .where(
            InterviewTurn.attempt_id == attempt_id, InterviewTurn.deleted_at.is_(None)
        )
        .order_by(InterviewTurn.position)
    )
    return list(rows)


async def _add_question(
    session: AsyncSession, attempt: Attempt, planned: PlannedQuestion, position: int
) -> InterviewTurn:
    turn = InterviewTurn(
        attempt_id=attempt.id,
        position=position,
        question_id=planned.question_id,
        test_question_id=planned.test_question_id,
        asked_by=planned.asked_by,
        kind=planned.kind,
        skill_id=planned.skill_id,
        body=planned.body,
        answer="",
        asked_at=datetime.now(UTC),
    )
    turn.mark_created(None)
    session.add(turn)
    await session.flush()
    return turn


async def _add_follow_up(
    session: AsyncSession, parent: InterviewTurn, body: str
) -> InterviewTurn:
    turn = InterviewTurn(
        attempt_id=parent.attempt_id,
        position=parent.position + 1,
        question_id=parent.question_id,
        test_question_id=parent.test_question_id,
        asked_by=parent.asked_by,
        kind=TurnKind.FOLLOW_UP,
        parent_id=parent.id,
        skill_id=parent.skill_id,
        body=body,
        answer="",
        asked_at=datetime.now(UTC),
    )
    turn.mark_created(None)
    session.add(turn)
    await session.flush()
    return turn


async def start_interview(
    session: AsyncSession, candidate: CandidateContext, attempt: Attempt
) -> None:
    """Ask the first question of a new attempt. The caller commits."""
    # A new attempt gets its ID here
    await session.flush()
    plan = await _build_plan(session, candidate.application)
    if not plan:
        raise NoInterviewQuestionsError
    await _add_question(session, attempt, plan[0], position=0)


# Used by the voice interview. It asks the same questions and saves the same turns


async def list_open_questions(
    session: AsyncSession, application: Application, attempt_id: str
) -> list[PlannedQuestion]:
    """The planned questions that were not answered or skipped yet, in order."""
    done = {
        turn.question_id or turn.test_question_id
        for turn in await _list_turns(session, attempt_id)
        if turn.kind != TurnKind.FOLLOW_UP and turn.answered_at is not None
    }
    plan = await _build_plan(session, application)
    return [planned for planned in plan if planned.key not in done]


async def add_spoken_question(
    session: AsyncSession,
    attempt: Attempt,
    application: Application,
    *,
    key: str,
    asked_at: datetime,
) -> str | None:
    """Save that a planned question was asked aloud. Returns the ID of its turn.

    Load the attempt with a lock. The caller commits.
    """
    turns = await _list_turns(session, attempt.id)
    # It can be there already: on screen, or from a call that was cut off
    turn = next(
        (
            turn
            for turn in turns
            if turn.kind != TurnKind.FOLLOW_UP
            and key in (turn.question_id, turn.test_question_id)
        ),
        None,
    )
    if turn is None:
        plan = await _build_plan(session, application)
        planned = next((planned for planned in plan if planned.key == key), None)
        if planned is None:
            return None
        position = turns[-1].position + 1 if turns else 0
        turn = await _add_question(session, attempt, planned, position)
        turn.asked_at = asked_at
    elif turn.answered_at is not None:
        # Answered by typing in the meantime. That answer stays
        return None
    _skip_unanswered(turns, turn, asked_at)
    return turn.id


async def add_spoken_follow_up(
    session: AsyncSession,
    attempt: Attempt,
    parent_id: str,
    *,
    body: str,
    asked_at: datetime,
) -> str | None:
    """Save a follow-up that was asked aloud. Returns the ID of its turn."""
    turns = await _list_turns(session, attempt.id)
    parent = next((turn for turn in turns if turn.id == parent_id), None)
    if parent is None:
        return None
    turn = await _add_follow_up(session, parent, body)
    turn.asked_at = asked_at
    _skip_unanswered(turns, turn, asked_at)
    return turn.id


def _skip_unanswered(
    turns: Sequence[InterviewTurn], current: InterviewTurn, now: datetime
) -> None:
    """The interviewer moved on, so only the newest question can still be open."""
    for turn in turns:
        if turn.id != current.id and turn.answered_at is None:
            turn.answered_at = now
            turn.mark_updated(None)


async def save_spoken_answer(
    session: AsyncSession, turn_id: str, text: str, answered_at: datetime
) -> None:
    """Save what was said. A longer version of the same answer replaces it."""
    turn = await session.scalar(
        select(InterviewTurn).where(
            InterviewTurn.id == turn_id, InterviewTurn.deleted_at.is_(None)
        )
    )
    if turn is not None:
        turn.answer = text
        turn.answered_at = answered_at
        turn.mark_updated(None)


async def continue_in_text(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> None:
    """Put the next question on screen when a voice call left none open. Commits."""
    attempt, _ = await _lock_interview(session, candidate, attempt_id)
    turns = await _list_turns(session, attempt.id)
    if attempt.state == AttemptState.SUBMITTED or any(
        turn.answered_at is None for turn in turns
    ):
        return
    plan = await _build_plan(session, candidate.application)
    if planned := _find_next_question(turns, plan):
        position = turns[-1].position + 1 if turns else 0
        await _add_question(session, attempt, planned, position)
        await session.commit()


async def _lock_interview(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> tuple[Attempt, CampaignStep]:
    attempt, step = await attempt_service.get_own_attempt(
        session, candidate, attempt_id, for_update=True
    )
    if step.kind != StepKind.INTERVIEW:
        raise NotFoundError
    return attempt, step


async def get_interview(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> InterviewRead:
    """Everything needed to join again. It counts as contact with the candidate."""
    attempt, _ = await _lock_interview(session, candidate, attempt_id)
    now = datetime.now(UTC)
    if attempt.state != AttemptState.SUBMITTED:
        attempt_service.note_contact(attempt, now)
    turns = await _list_turns(session, attempt.id)
    plan = await _build_plan(session, candidate.application)
    await session.commit()

    current = None
    if attempt.state != AttemptState.SUBMITTED:
        current = next((turn for turn in turns if turn.answered_at is None), None)
    return InterviewRead(
        state=AttemptState(attempt.state),
        mode=AttemptMode(attempt.mode),
        server_now=now,
        deadline_at=attempt.deadline_at,
        turns=[
            TurnRead(
                id=turn.id,
                asked_by=InterviewerRole(turn.asked_by),
                kind=TurnKind(turn.kind),
                body=turn.body,
                answer=turn.answer,
                answered=turn.answered_at is not None,
            )
            for turn in turns
        ],
        current=TurnQuestion.model_validate(current) if current else None,
        progress=_measure_progress(turns, plan),
    )


async def answer_turn(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    turn_id: str,
    data: TurnAnswerRequest,
) -> TurnAnswerResult:
    """Save one answer, then ask the next question or end the interview.

    The attempt stays locked, so two sends of one answer cannot both add a question.
    """
    attempt, step = await _lock_interview(session, candidate, attempt_id)
    turns = await _list_turns(session, attempt.id)
    turn = next((turn for turn in turns if turn.id == turn_id), None)
    if turn is None:
        raise NotFoundError

    # A repeated send is answered first, also when the interview has ended since
    earlier = next((t for t in turns if t.request_id == data.request_id), None)
    if earlier is not None:
        if earlier.id != turn.id:
            raise RequestIdUsedError
        plan = await _build_plan(session, candidate.application)
        until_next = turns[: turns.index(turn) + 2]
        return _build_result(
            attempt,
            until_next[-1] if until_next[-1] is not turn else None,
            _measure_progress(until_next, plan),
        )

    if attempt.state == AttemptState.SUBMITTED:
        raise InterviewFinishedError
    now = datetime.now(UTC)
    attempt_service.note_contact(attempt, now)
    if attempt.state == AttemptState.NEEDS_TEAM:
        # The team must see that it stopped, although this answer is refused
        await session.commit()
        raise InterviewStoppedError
    if turn.answered_at is not None:
        raise NotCurrentTurnError

    turn.answer = data.text
    turn.answered_at = now
    turn.request_id = data.request_id
    turn.mark_updated(None)

    plan = await _build_plan(session, candidate.application)
    next_turn = None
    # After the deadline the current question is finished and no new one is asked
    if not attempt_service.is_time_up(attempt, now):
        if follow_up := _find_follow_up(turn, plan):
            next_turn = await _add_follow_up(session, turn, follow_up)
        elif planned := _find_next_question(turns, plan):
            next_turn = await _add_question(
                session, attempt, planned, position=turn.position + 1
            )
    if next_turn is None:
        await session.flush()
        await attempt_service.finish_attempt(
            session, attempt, step, SubmittedBy.CANDIDATE
        )
    else:
        turns.append(next_turn)
    result = _build_result(attempt, next_turn, _measure_progress(turns, plan))
    await session.commit()
    return result


def _build_result(
    attempt: Attempt, next_turn: InterviewTurn | None, progress: InterviewProgress
) -> TurnAnswerResult:
    return TurnAnswerResult(
        state=AttemptState(attempt.state),
        next=TurnQuestion.model_validate(next_turn) if next_turn else None,
        progress=progress,
    )


# When a candidate can join


async def get_window(
    session: AsyncSession, application_id: str
) -> InterviewWindow | None:
    return await session.scalar(
        select(InterviewWindow).where(
            InterviewWindow.application_id == application_id,
            InterviewWindow.deleted_at.is_(None),
        )
    )


async def set_window(
    session: AsyncSession,
    *,
    application: Application,
    starts_at: datetime,
    ends_at: datetime,
    time_zone: str,
    actor_id: str | None,
) -> InterviewWindow:
    """Create or replace the interview time and clear a request for another one.

    The caller locks the application and commits. Saving the same time again changes
    nothing, so `updated_at` tells whether this is a new offer. It is set here and not
    by the database, so it can be read without another query.
    """
    window = await get_window(session, application.id)
    if window is None:
        window = InterviewWindow(
            application_id=application.id,
            starts_at=starts_at,
            ends_at=ends_at,
            time_zone=time_zone,
            updated_at=datetime.now(UTC),
        )
        window.mark_created(actor_id)
        session.add(window)
    elif (
        window.starts_at != starts_at
        or window.ends_at != ends_at
        or window.time_zone != time_zone
        or window.new_time_request is not None
    ):
        window.starts_at = starts_at
        window.ends_at = ends_at
        window.time_zone = time_zone
        window.new_time_request = None
        window.updated_at = datetime.now(UTC)
        window.mark_updated(actor_id)
    await session.flush()
    return window


async def _check_can_offer_time(
    session: AsyncSession, application: Application
) -> CampaignStep:
    """Refuse a time that the candidate could not use. Returns the interview step."""
    if application.withdrawn_at is not None:
        raise WindowNotAllowedError(InterviewMessage.WITHDRAWN)
    if application.stage != Stage.INTERVIEW:
        raise WindowNotAllowedError(InterviewMessage.NOT_IN_INTERVIEW)
    row = (
        await session.execute(
            select(CampaignStep, Campaign.status)
            .join(Campaign, Campaign.id == CampaignStep.campaign_id)
            .where(
                CampaignStep.campaign_job_id == application.campaign_job_id,
                CampaignStep.kind == StepKind.INTERVIEW,
                CampaignStep.deleted_at.is_(None),
                Campaign.deleted_at.is_(None),
                ~exists().where(
                    StepLeftOut.step_id == CampaignStep.id,
                    StepLeftOut.application_id == application.id,
                    StepLeftOut.deleted_at.is_(None),
                ),
            )
        )
    ).one_or_none()
    if row is None:
        raise WindowNotAllowedError(InterviewMessage.NO_INTERVIEW_STEP)
    step, campaign_status = row
    if campaign_status == CampaignStatus.CLOSED:
        raise WindowNotAllowedError(InterviewMessage.CAMPAIGN_CLOSED)

    states = (
        await session.scalars(
            select(Attempt.state).where(
                Attempt.application_id == application.id,
                Attempt.step_id == step.id,
                Attempt.deleted_at.is_(None),
            )
        )
    ).all()
    if any(state != AttemptState.SUBMITTED for state in states):
        raise WindowNotAllowedError(InterviewMessage.UNFINISHED_ATTEMPT)
    if states:
        second_try = await session.scalar(
            select(SecondTry.id).where(
                SecondTry.application_id == application.id,
                SecondTry.step_id == step.id,
                SecondTry.used_at.is_(None),
                SecondTry.deleted_at.is_(None),
            )
        )
        if second_try is None:
            raise WindowNotAllowedError(InterviewMessage.ALREADY_DONE)
    return step


def _describe_window(window: InterviewWindow) -> dict[str, str]:
    return {
        "starts_at": window.starts_at.isoformat(),
        "ends_at": window.ends_at.isoformat(),
        "time_zone": window.time_zone,
    }


def _read_window(window: InterviewWindow) -> WindowRead:
    return WindowRead(
        starts_at=window.starts_at,
        ends_at=window.ends_at,
        time_zone=window.time_zone,
        state=window_state(window, datetime.now(UTC)),
        new_time_request=window.new_time_request,
    )


async def read_window(
    session: AsyncSession, context: AuthContext, application_id: str
) -> WindowResult:
    application = await candidate_service.get_application(
        session, context, application_id
    )
    window = await get_window(session, application.id)
    return WindowResult(window=_read_window(window) if window else None)


async def offer_window(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    data: WindowUpdate,
) -> WindowSaved:
    """Offer an interview time, with its message in the same transaction."""
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    step = await _check_can_offer_time(session, application)
    previous = await get_window(session, application.id)
    before = _describe_window(previous) if previous else None
    window = await set_window(
        session,
        application=application,
        starts_at=data.starts_at,
        ends_at=data.ends_at,
        time_zone=data.time_zone,
        actor_id=context.user.id,
    )
    record_event(
        session,
        action=AuditAction.WINDOW_CHANGED,
        entity_type="application",
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        before=before,
        after=_describe_window(window),
    )

    message = None
    if data.notify:
        minutes = step.minutes
        if application.extra_time:
            minutes = math.ceil(minutes * EXTRA_TIME_FACTOR)
        message = await message_service.queue_message(
            session,
            application=application,
            template=(
                MessageTemplate.NEW_TIME
                if previous
                else MessageTemplate.INTERVIEW_INVITE
            ),
            # A repeated click keeps `updated_at`, so it does not send twice
            dedupe_key=f"window:{window.id}:{window.updated_at.isoformat()}",
            values={**_describe_window(window), "minutes": str(minutes)},
            body=data.message or None,
            actor_id=context.user.id,
        )
    await session.commit()
    return WindowSaved(window=_read_window(window), message_queued=message is not None)
