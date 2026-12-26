import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, exists, or_, select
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
from src.background_jobs import schemas as job_schemas
from src.background_jobs import service as job_service
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.campaigns import service as campaign_service
from src.campaigns.constants import CampaignStatus, StepKind
from src.campaigns.exceptions import EditsWouldBeLostError
from src.campaigns.models import Campaign, CampaignStep
from src.candidate_portal.dependencies import CandidateContext
from src.candidates import service as candidate_service
from src.candidates.constants import FINAL_STAGES, MatchStatus
from src.candidates.models import Application, Resume
from src.exceptions import NotFoundError
from src.interview_plans.constants import FALLBACK_QUESTIONS
from src.interviews.constants import (
    EXPERT_ROLES,
    MAX_GENERAL_QUESTIONS,
    OWN_ANSWER_FOLLOW_UP,
    OWN_ANSWER_QUESTION,
    OWN_ANSWER_QUOTE_LENGTH,
    PREPARE_QUESTIONS_JOB,
    AuditAction,
    InterviewMessage,
    QuestionsStatus,
    TurnKind,
)
from src.interviews.exceptions import (
    InterviewFinishedError,
    InterviewStoppedError,
    NoInterviewQuestionsError,
    NotCurrentTurnError,
    QuestionsLockedError,
    QuestionsNotPossibleError,
    RequestIdUsedError,
    WindowNotAllowedError,
)
from src.interviews.models import CandidateQuestion, InterviewTurn, InterviewWindow
from src.interviews.schemas import (
    InterviewProgress,
    InterviewRead,
    ResumeQuestionRead,
    ResumeQuestions,
    ResumeQuestionUpdate,
    TurnAnswerRequest,
    TurnAnswerResult,
    TurnQuestion,
    TurnRead,
    WindowRead,
    WindowResult,
    WindowSaved,
    WindowUpdate,
)
from src.interviews.utils import (
    is_personal,
    is_short_answer,
    shorten_quote,
    window_state,
)
from src.messages import service as message_service
from src.messages.constants import MessageTemplate
from src.questions import service as question_service
from src.questions.constants import (
    DEFAULT_FOLLOW_UP,
    Difficulty,
    InterviewerRole,
    QuestionType,
)
from src.questions.models import TestQuestion
from src.reviews.exceptions import InvalidFieldError
from src.reviews.models import StepLeftOut
from src.rounds import utils as round_utils
from src.rounds.constants import MINUTES_PER_QUESTION

# The question plan. It is never saved: the must-ask questions are locked once someone
# applied, and those about the resume once the interview starts, so the same rows give the
# same plan at every turn


@dataclass(frozen=True)
class PlannedQuestion:
    asked_by: str
    kind: TurnKind
    skill_id: str
    body: str
    follow_up: str
    question_id: str | None = None
    test_question_id: str | None = None
    candidate_question_id: str | None = None
    difficulty: str = Difficulty.MEDIUM
    answer_seconds: int | None = None

    @property
    def key(self) -> str:
        """The ID of the question behind it, or its words. Unique in the plan."""
        return _question_key(self)

    @property
    def is_about_resume(self) -> bool:
        return self.candidate_question_id is not None


def _question_key(row: "PlannedQuestion | InterviewTurn") -> str:
    ids = (row.question_id, row.candidate_question_id, row.test_question_id)
    # A question that was not prepared has only its words
    return next((value for value in ids if value), row.body)


async def find_interview_step(
    session: AsyncSession, application: Application
) -> CampaignStep | None:
    """The interview or group discussion that comes next for them, or came last."""
    steps = await campaign_service.list_job_steps(session, application.campaign_job_id)
    second_tries = await session.scalars(
        select(SecondTry.step_id).where(
            SecondTry.application_id == application.id,
            SecondTry.used_at.is_(None),
            SecondTry.deleted_at.is_(None),
        )
    )
    return round_utils.choose_interview_step(
        steps, application.current_step_id, set(second_tries)
    )


async def is_interview_due(
    session: AsyncSession, application: Application, step: CampaignStep
) -> bool:
    """Whether this candidate is in this interview now, or may take it again."""
    if application.stage in FINAL_STAGES:
        return False
    if application.current_step_id == step.id:
        return True
    second_try = await session.scalar(
        select(SecondTry.id).where(
            SecondTry.application_id == application.id,
            SecondTry.step_id == step.id,
            SecondTry.used_at.is_(None),
            SecondTry.deleted_at.is_(None),
        )
    )
    return second_try is not None


async def _plan_own_answer(
    session: AsyncSession, application_id: str, asked_by: InterviewerRole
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
        .order_by(Attempt.submitted_at.desc(), Attempt.number.desc())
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
                asked_by=asked_by,
                kind=TurnKind.OWN_ANSWER,
                skill_id=skill_id,
                body=OWN_ANSWER_QUESTION.format(
                    quote=shorten_quote(answer, OWN_ANSWER_QUOTE_LENGTH)
                ),
                follow_up=OWN_ANSWER_FOLLOW_UP,
                test_question_id=question_id,
            )
    return None


async def _plan_general_questions(
    session: AsyncSession, step: CampaignStep, roles: Sequence[InterviewerRole]
) -> list[PlannedQuestion]:
    """Questions that fit every job, one part for each interviewer."""
    skills = await campaign_service.list_job_skills(session, step.campaign_job_id)
    chosen = [skill for skill in skills if skill.id in step.skill_ids] or skills
    if not chosen:
        return []
    total = step.minutes // MINUTES_PER_QUESTION
    count = round_utils.clamp(total // len(roles), 1, MAX_GENERAL_QUESTIONS)
    bodies = [
        (role, body) for role in roles for body in FALLBACK_QUESTIONS[role][:count]
    ]
    return [
        PlannedQuestion(
            asked_by=role,
            kind=TurnKind.QUESTION,
            skill_id=chosen[number % len(chosen)].id,
            body=body,
            follow_up=DEFAULT_FOLLOW_UP,
        )
        for number, (role, body) in enumerate(bodies)
    ]


async def build_question_plan(
    session: AsyncSession,
    application: Application,
    step: CampaignStep,
    turns: Sequence[InterviewTurn] = (),
) -> list[PlannedQuestion]:
    """The part of each interviewer in a written interview, one after the other.

    A part has general questions, then those that AI wrote from the resume. The question
    about the candidate's own test answer is in the expert's part. Saved questions are
    only for an interview that already began with them.
    """
    questions = (
        await question_service.list_interview_questions(
            session, step.campaign_job_id, step_id=step.id
        )
        if any(turn.question_id for turn in turns)
        else []
    )
    resume_questions = await list_resume_questions(session, application.id, step.id)
    setup = round_utils.read_interview_setup(step)
    roles = [lead.role for lead in setup.interviewers]
    limits = {lead.role: lead.max_questions for lead in setup.interviewers}
    expert = round_utils.choose_expert(roles)
    own_answer = await _plan_own_answer(session, application.id, expert)
    # Someone who is no longer in the setup still asks what was approved
    asking = [*roles, *(InterviewerRole(row.asked_by) for row in questions)]
    general = [] if questions else await _plan_general_questions(session, step, roles)

    plan: list[PlannedQuestion] = []
    for role in dict.fromkeys(asking):
        plan += [
            PlannedQuestion(
                asked_by=role,
                kind=TurnKind.QUESTION,
                skill_id=question.skill_id,
                body=question.body,
                follow_up=question.follow_up,
                question_id=question.id,
                difficulty=question.difficulty,
                answer_seconds=question.answer_seconds,
            )
            for question in questions
            if question.asked_by == role
        ]
        plan += [question for question in general if question.asked_by == role]
        if own_answer is not None and role == expert:
            plan.append(own_answer)
        personal = [row for row in resume_questions if row.asked_by == role]
        limit = limits.get(role)
        if limit is not None:
            must_ask = sum(planned.asked_by == role for planned in plan)
            personal = personal[: max(0, limit - must_ask)]
        plan += [
            PlannedQuestion(
                asked_by=role,
                kind=TurnKind.QUESTION,
                skill_id=question.skill_id,
                body=question.body,
                follow_up=question.follow_up,
                candidate_question_id=question.id,
            )
            for question in personal
        ]
    return plan


def _find_follow_up(
    turn: InterviewTurn, plan: Sequence[PlannedQuestion], limits: dict[str, int]
) -> str | None:
    """The follow-up to ask after this answer, if any. A follow-up never gets one."""
    if turn.kind == TurnKind.FOLLOW_UP or not turn.answer:
        return None
    if limits.get(turn.asked_by) == 0:
        return None
    is_short = is_short_answer(turn.answer)
    if turn.kind == TurnKind.OWN_ANSWER:
        return OWN_ANSWER_FOLLOW_UP if is_short else None
    if not is_short and turn.asked_by not in EXPERT_ROLES:
        return None
    for planned in plan:
        if planned.key == _question_key(turn):
            return planned.follow_up.strip() or None
    return None


def _find_next_question(
    turns: Sequence[InterviewTurn],
    plan: Sequence[PlannedQuestion],
    time_left: timedelta,
) -> PlannedQuestion | None:
    """The first planned question that was not asked yet.

    A question about the resume waits when the time is only enough for the must-ask ones.
    """
    asked = {_question_key(turn) for turn in turns}
    own_answer_asked = any(turn.kind == TurnKind.OWN_ANSWER for turn in turns)
    left = [
        planned
        for planned in plan
        if planned.key not in asked
        and not (planned.kind == TurnKind.OWN_ANSWER and own_answer_asked)
    ]
    must_ask = [planned for planned in left if not planned.is_about_resume]
    if time_left < timedelta(minutes=MINUTES_PER_QUESTION) * (len(must_ask) + 1):
        return next(iter(must_ask or left), None)
    return next(iter(left), None)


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
        candidate_question_id=planned.candidate_question_id,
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
        candidate_question_id=parent.candidate_question_id,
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
    session: AsyncSession,
    candidate: CandidateContext,
    attempt: Attempt,
    step: CampaignStep,
) -> None:
    """Ask the first question of a new attempt. The caller commits."""
    # A new attempt gets its ID here
    await session.flush()
    plan = await build_question_plan(session, candidate.application, step)
    if not plan:
        raise NoInterviewQuestionsError
    await _add_question(session, attempt, plan[0], position=0)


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
    attempt, step = await _lock_interview(session, candidate, attempt_id)
    now = datetime.now(UTC)
    if attempt.state != AttemptState.SUBMITTED:
        await attempt_service.check_not_by_voice(session, attempt)
        attempt_service.note_contact(attempt, now)
    turns = await _list_turns(session, attempt.id)
    plan = await build_question_plan(session, candidate.application, step, turns)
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
    await attempt_service.check_not_by_voice(session, attempt)
    turns = await _list_turns(session, attempt.id)
    turn = next((turn for turn in turns if turn.id == turn_id), None)
    if turn is None:
        raise NotFoundError

    # A repeated send is answered first, also when the interview has ended since
    earlier = next((t for t in turns if t.request_id == data.request_id), None)
    if earlier is not None:
        if earlier.id != turn.id:
            raise RequestIdUsedError
        plan = await build_question_plan(session, candidate.application, step, turns)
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

    plan = await build_question_plan(session, candidate.application, step, turns)
    next_turn = None
    # After the deadline the current question is finished and no new one is asked
    if not attempt_service.is_time_up(attempt, now):
        limits: dict[str, int] = {
            lead.role: lead.max_follow_ups
            for lead in round_utils.read_interview_setup(step).interviewers
        }
        if follow_up := _find_follow_up(turn, plan, limits):
            next_turn = await _add_follow_up(session, turn, follow_up)
        elif planned := _find_next_question(turns, plan, attempt.deadline_at - now):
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


# Questions about the resume


async def list_resume_questions(
    session: AsyncSession, application_id: str, step_id: str
) -> list[CandidateQuestion]:
    rows = await session.scalars(
        select(CandidateQuestion)
        .where(
            CandidateQuestion.application_id == application_id,
            CandidateQuestion.step_id == step_id,
            CandidateQuestion.deleted_at.is_(None),
        )
        .order_by(CandidateQuestion.position, CandidateQuestion.id)
    )
    return list(rows)


async def has_started(session: AsyncSession, application_id: str, step_id: str) -> bool:
    """From the first try on, the questions of a candidate stay as they are."""
    return bool(
        await session.scalar(
            select(
                exists().where(
                    Attempt.application_id == application_id,
                    Attempt.step_id == step_id,
                    Attempt.deleted_at.is_(None),
                )
            )
        )
    )


async def _find_resume(session: AsyncSession, application_id: str) -> Resume | None:
    return await session.scalar(
        select(Resume).where(
            Resume.application_id == application_id, Resume.deleted_at.is_(None)
        )
    )


def _wants_resume_questions(application: Application, step: CampaignStep) -> bool:
    """Only for a written interview. In a call AI writes them while it runs."""
    setup = round_utils.read_interview_setup(step)
    return application.text_only and setup.resume_percent > 0


async def queue_resume_questions(
    session: AsyncSession,
    application: Application,
    actor_id: str | None,
    step: CampaignStep | None = None,
) -> None:
    """Let AI prepare the questions, once for each resume. Does not commit.

    Called when the interview is offered, when a resume arrives after that, and when
    help to answer in writing is approved. Changes
    that a person made are never replaced here.
    """
    if application.campaign_job_id is None or application.withdrawn_at is not None:
        return
    step = step or await find_interview_step(session, application)
    if step is None or not _wants_resume_questions(application, step):
        return
    resume = await _find_resume(session, application.id)
    if resume is None or await has_started(session, application.id, step.id):
        return
    # Removed ones count too: a person did not want them
    is_done = await session.scalar(
        select(
            exists().where(
                CandidateQuestion.application_id == application.id,
                CandidateQuestion.step_id == step.id,
                or_(
                    CandidateQuestion.file_id == resume.file_id,
                    and_(
                        CandidateQuestion.edited_at.is_not(None),
                        CandidateQuestion.deleted_at.is_(None),
                    ),
                ),
            )
        )
    )
    if not is_done:
        await _add_questions_job(session, application, actor_id)


async def _add_questions_job(
    session: AsyncSession, application: Application, actor_id: str | None
) -> BackgroundJob:
    return await job_service.add_job(
        session,
        kind=PREPARE_QUESTIONS_JOB,
        subject_type=Application.__tablename__,
        subject_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=actor_id,
    )


async def read_resume_questions(
    session: AsyncSession, context: AuthContext, application_id: str
) -> ResumeQuestions:
    application = await candidate_service.get_application(
        session, context, application_id
    )
    return await _read_resume_questions(session, application)


async def _read_resume_questions(
    session: AsyncSession, application: Application
) -> ResumeQuestions:
    step = await find_interview_step(session, application)
    if step is None:
        raise NotFoundError
    planned = (
        round_utils.count_resume_questions(
            round_utils.read_interview_setup(step), step.minutes
        )
        if _wants_resume_questions(application, step)
        else 0
    )
    items = await list_resume_questions(session, application.id, step.id)
    jobs = await campaign_service.list_background_jobs(
        session, application.organisation_id, PREPARE_QUESTIONS_JOB, [application.id]
    )
    job = jobs.get(application.id)
    if not planned:
        status = QuestionsStatus.OFF
    elif job is not None and job.status in (JobStatus.QUEUED, JobStatus.RUNNING):
        status = QuestionsStatus.PREPARING
    elif items:
        status = QuestionsStatus.READY
    elif await _find_resume(session, application.id) is None:
        status = QuestionsStatus.NO_RESUME
    elif job is None:
        status = QuestionsStatus.NOT_STARTED
    elif job.status == JobStatus.FAILED:
        status = QuestionsStatus.FAILED
    else:
        status = QuestionsStatus.READY
    return ResumeQuestions(
        status=status,
        items=[ResumeQuestionRead.model_validate(row) for row in items],
        # Nothing is prepared for everyone any more
        must_ask=0,
        planned=planned,
        can_edit=application.withdrawn_at is None
        and not await has_started(session, application.id, step.id),
        job=job_schemas.JobRead.model_validate(job) if job is not None else None,
    )


async def _lock_resume_questions(
    session: AsyncSession, context: AuthContext, application_id: str
) -> tuple[Application, CampaignStep]:
    """Starting an interview takes the same lock, so nothing changes after the start."""
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    step = await find_interview_step(session, application)
    if step is None or application.withdrawn_at is not None:
        raise NotFoundError
    if await has_started(session, application.id, step.id):
        raise QuestionsLockedError
    return application, step


async def _lock_resume_question(
    session: AsyncSession, context: AuthContext, application_id: str, question_id: str
) -> tuple[Application, CampaignStep, CandidateQuestion]:
    application, step = await _lock_resume_questions(session, context, application_id)
    rows = await list_resume_questions(session, application.id, step.id)
    question = next((row for row in rows if row.id == question_id), None)
    if question is None:
        raise NotFoundError
    return application, step, question


def _record_question(
    session: AsyncSession,
    context: AuthContext,
    application: Application,
    action: str,
    question: CandidateQuestion,
) -> None:
    """Never the text, because it is about a person."""
    record_event(
        session,
        action=action,
        entity_type=Application.__tablename__,
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"question_id": question.id},
    )


async def request_resume_questions(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    *,
    replace_edits: bool,
) -> BackgroundJob:
    """Prepare them now, or again. New ones replace the old ones."""
    application, step = await _lock_resume_questions(session, context, application_id)
    if not _wants_resume_questions(application, step):
        raise QuestionsNotPossibleError
    resume = await _find_resume(session, application.id)
    if resume is None:
        raise QuestionsNotPossibleError(InterviewMessage.RESUME_MISSING)
    if resume.match_status == MatchStatus.UNREADABLE:
        raise QuestionsNotPossibleError(InterviewMessage.RESUME_UNREADABLE)
    rows = await list_resume_questions(session, application.id, step.id)
    if not replace_edits and any(row.edited_at for row in rows):
        raise EditsWouldBeLostError
    job = await _add_questions_job(session, application, context.user.id)
    await session.commit()
    return job


async def update_resume_question(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    question_id: str,
    data: ResumeQuestionUpdate,
) -> ResumeQuestions:
    application, step, question = await _lock_resume_question(
        session, context, application_id, question_id
    )
    changes = data.model_dump(exclude_unset=True)
    for name in ("body", "follow_up"):
        if name in changes and is_personal(changes[name]):
            raise InvalidFieldError(f"body.{name}", InterviewMessage.PERSONAL_TOPIC)
    if is_personal(*changes.get("expected_points", [])):
        raise InvalidFieldError("body.expected_points", InterviewMessage.PERSONAL_TOPIC)
    setup = round_utils.read_interview_setup(step)
    if "asked_by" in changes and changes["asked_by"] not in {
        lead.role for lead in setup.interviewers
    }:
        raise InvalidFieldError("body.asked_by", InterviewMessage.ROLE_NOT_IN_INTERVIEW)
    if any(getattr(question, name) != value for name, value in changes.items()):
        for name, value in changes.items():
            setattr(question, name, value)
        question.edited_at = datetime.now(UTC)
        question.mark_updated(context.user.id)
        _record_question(
            session, context, application, AuditAction.QUESTION_CHANGED, question
        )
    await session.commit()
    return await _read_resume_questions(session, application)


async def remove_resume_question(
    session: AsyncSession, context: AuthContext, application_id: str, question_id: str
) -> ResumeQuestions:
    application, _, question = await _lock_resume_question(
        session, context, application_id, question_id
    )
    question.mark_deleted(context.user.id)
    _record_question(
        session, context, application, AuditAction.QUESTION_REMOVED, question
    )
    await session.commit()
    return await _read_resume_questions(session, application)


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


def get_round_minutes(application: Application, step: CampaignStep) -> int:
    """The time limit of this candidate, with approved extra time."""
    if application.extra_time:
        return math.ceil(step.minutes * EXTRA_TIME_FACTOR)
    return step.minutes


def check_window_length(
    application: Application,
    step: CampaignStep,
    *,
    starts_at: datetime,
    ends_at: datetime,
    field: str,
) -> None:
    """Refuse a time slot in which this candidate cannot finish the round.

    `field` is the path of the end time in the request, for the error.
    """
    minutes = get_round_minutes(application, step)
    if ends_at - starts_at < timedelta(minutes=minutes):
        raise InvalidFieldError(
            field,
            InterviewMessage.window_too_short(
                minutes, extra_time=application.extra_time
            ),
        )


async def set_window(
    session: AsyncSession,
    *,
    application: Application,
    step: CampaignStep,
    starts_at: datetime,
    ends_at: datetime,
    time_zone: str,
    actor_id: str | None,
    field: str,
) -> InterviewWindow:
    """Create or replace the interview time and clear a request for another one.

    The caller locks the application and commits. Saving the same time again changes
    nothing, so `updated_at` tells whether this is a new offer. It is set here and not
    by the database, so it can be read without another query. `field` is the path of
    the end time in the request, for the error when the time slot is too short.
    """
    check_window_length(
        application, step, starts_at=starts_at, ends_at=ends_at, field=field
    )
    window = await get_window(session, application.id)
    if window is None:
        window = InterviewWindow(
            application_id=application.id,
            step_id=step.id,
            starts_at=starts_at,
            ends_at=ends_at,
            time_zone=time_zone,
            updated_at=datetime.now(UTC),
        )
        window.mark_created(actor_id)
        session.add(window)
    elif (
        window.step_id != step.id
        or window.starts_at != starts_at
        or window.ends_at != ends_at
        or window.time_zone != time_zone
        or window.new_time_request is not None
    ):
        window.step_id = step.id
        window.starts_at = starts_at
        window.ends_at = ends_at
        window.time_zone = time_zone
        window.new_time_request = None
        window.updated_at = datetime.now(UTC)
        window.mark_updated(actor_id)
    await session.flush()
    await queue_resume_questions(session, application, actor_id, step)
    return window


async def _check_can_offer_time(
    session: AsyncSession, application: Application
) -> CampaignStep:
    """Refuse a time that the candidate could not use. Returns the interview step."""
    if application.withdrawn_at is not None:
        raise WindowNotAllowedError(InterviewMessage.WITHDRAWN)
    wanted = await find_interview_step(session, application)
    if wanted is None:
        raise WindowNotAllowedError(InterviewMessage.NO_INTERVIEW_STEP)
    if not await is_interview_due(session, application, wanted):
        raise WindowNotAllowedError(InterviewMessage.NOT_IN_INTERVIEW)
    row = (
        await session.execute(
            select(CampaignStep, Campaign.status)
            .join(Campaign, Campaign.id == CampaignStep.campaign_id)
            .where(
                CampaignStep.id == wanted.id,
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
    second_try = await session.scalar(
        select(SecondTry.id).where(
            SecondTry.application_id == application.id,
            SecondTry.step_id == step.id,
            SecondTry.used_at.is_(None),
            SecondTry.deleted_at.is_(None),
        )
    )
    if states and second_try is None:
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
    # The time of an earlier interview does not make this one a change
    is_new_time = previous is not None and previous.step_id in (None, step.id)
    window = await set_window(
        session,
        application=application,
        step=step,
        starts_at=data.starts_at,
        ends_at=data.ends_at,
        time_zone=data.time_zone,
        actor_id=context.user.id,
        field="body.ends_at",
    )
    # Imported here, because the voice interviews use this module
    from src.voice_interviews import service as voice_service

    await voice_service.ensure_invitation(session, application, step, window, context)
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
        minutes = get_round_minutes(application, step)
        message = await message_service.queue_message(
            session,
            application=application,
            template=(
                MessageTemplate.NEW_TIME
                if is_new_time
                else MessageTemplate.DISCUSSION_NEXT
                if step.kind == StepKind.GROUP_DISCUSSION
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
