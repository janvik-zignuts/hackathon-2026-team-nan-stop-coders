import math
from collections.abc import Collection
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.constants import (
    CAMERA_WARNINGS,
    CANDIDATE_ACTOR,
    DROP_AFTER,
    EXTRA_TIME_FACTOR,
    LATE_ANSWER_ALLOWANCE,
    MARK_ATTEMPT_JOB,
    MAX_WARNINGS_PER_ATTEMPT,
    RECONNECT_LIMIT,
    SAME_WARNING_WITHIN,
    STEP_STARTED_ACTION,
    STEP_SUBMITTED_ACTION,
    VOICE_KINDS,
    AttemptMessage,
    AttemptMode,
    AttemptState,
    MarkedBy,
    StartProblem,
    SubmittedBy,
)
from src.attempts.exceptions import (
    AttemptFinishedError,
    ExplanationRefusedError,
    HeldByVoiceError,
    InvalidFieldError,
    ModeNotAvailableError,
    NotATestError,
    NoticeChangedError,
    SessionStoppedError,
    StepNotStartedError,
    TimeUpError,
)
from src.attempts.models import (
    Attempt,
    AttemptWarning,
    Mark,
    NoticeAcceptance,
    SecondTry,
    TestAnswer,
)
from src.attempts.schemas import (
    AttemptRead,
    AttemptSummary,
    CandidateQuestion,
    ChoiceAnswer,
    CodeAnswer,
    ExplanationCreate,
    SavedAnswer,
    StepNotice,
    SubmitRead,
    TextAnswer,
    WarningCreate,
)
from src.attempts.utils import shuffle_ids, shuffle_options
from src.audit.service import SYSTEM_ACTOR, record_event
from src.background_jobs.service import add_job
from src.billing import service as billing_service
from src.campaigns import service as campaign_service
from src.campaigns.constants import (
    CALL_KINDS,
    CampaignStatus,
    Monitoring,
    StepKind,
)
from src.campaigns.models import Campaign, CampaignJob, CampaignStep
from src.campaigns.utils import build_monitoring_notice
from src.candidate_portal.dependencies import CandidateContext
from src.candidates.constants import FINAL_STAGES
from src.candidates.models import Application
from src.exceptions import NotFoundError
from src.interviews.constants import TurnKind
from src.interviews.models import InterviewTurn, InterviewWindow
from src.models import generate_id
from src.proctoring import utils as proctoring_utils
from src.questions import service as question_service
from src.questions.constants import QuestionType
from src.questions.models import TestQuestion
from src.reviews.models import StepLeftOut
from src.rounds.constants import RUNNABLE_KINDS
from src.voice_interviews.constants import InterviewPlace
from src.voice_interviews.models import InterviewInvitation, VoiceSession
from src.work_tasks.models import WorkFile, WorkSubmission

ANSWER_TYPES = {
    QuestionType.CHOICE: ChoiceAnswer,
    QuestionType.WRITTEN: TextAnswer,
    QuestionType.CASE: TextAnswer,
    QuestionType.CODE: CodeAnswer,
}

# Functions that other modules use


async def latest_attempts(
    session: AsyncSession, application_ids: Collection[str]
) -> dict[tuple[str, str], Attempt]:
    """The newest attempt of each person at each step: (application_id, step_id)."""
    if not application_ids:
        return {}
    rows = await session.scalars(
        select(Attempt)
        .distinct(Attempt.application_id, Attempt.step_id)
        .where(
            Attempt.application_id.in_(application_ids), Attempt.deleted_at.is_(None)
        )
        .order_by(Attempt.application_id, Attempt.step_id, Attempt.number.desc())
    )
    return {(row.application_id, row.step_id): row for row in rows}


async def get_own_attempt(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    *,
    for_update: bool = False,
) -> tuple[Attempt, CampaignStep]:
    """Find an attempt of this candidate, in any state. Anything else gives a 404."""
    return await _load_attempt(
        session, candidate, attempt_id, lock="update" if for_update else None
    )


async def _load_attempt(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    *,
    lock: Literal["share", "update"] | None,
) -> tuple[Attempt, CampaignStep]:
    query = (
        select(Attempt, CampaignStep)
        .join(CampaignStep, CampaignStep.id == Attempt.step_id)
        .where(
            Attempt.id == attempt_id,
            Attempt.application_id == candidate.application.id,
            Attempt.deleted_at.is_(None),
            CampaignStep.deleted_at.is_(None),
        )
    )
    if lock is not None:
        # "share" lets answers be saved side by side, but not while submitting
        query = query.with_for_update(of=Attempt, read=lock == "share")
        query = query.execution_options(populate_existing=True)
    row = (await session.execute(query)).one_or_none()
    if row is None:
        raise NotFoundError
    return row[0], row[1]


async def check_not_by_voice(session: AsyncSession, attempt: Attempt) -> None:
    """Refuse a change while the AI interviewers hold this interview in a live call."""
    held = await session.scalar(
        select(VoiceSession.id).where(
            VoiceSession.attempt_id == attempt.id, VoiceSession.deleted_at.is_(None)
        )
    )
    if held is not None:
        raise HeldByVoiceError


def is_time_up(attempt: Attempt, now: datetime) -> bool:
    """Whether the time is over, with a few seconds for slow networks."""
    return now > attempt.deadline_at + LATE_ANSWER_ALLOWANCE


def _paused_time(attempt: Attempt, now: datetime) -> timedelta:
    """How long the clock of an interview stood still since the last contact.

    Below zero after a person let the candidate continue: the contact time is then set
    ahead, and the part of the waiting time that is not needed is taken off again.
    """
    silent = now - attempt.last_seen_at
    is_paused = silent > DROP_AFTER or silent < timedelta(0)
    return silent if is_paused else timedelta(0)


def get_deadline(attempt: Attempt, kind: str, now: datetime) -> datetime:
    """The deadline to show. `note_contact` saves it when the candidate is back.

    While the clock of an interview is paused, the time left stays the same.
    """
    if kind in CALL_KINDS and attempt.state != AttemptState.SUBMITTED:
        return attempt.deadline_at + _paused_time(attempt, now)
    return attempt.deadline_at


def note_contact(attempt: Attempt, now: datetime) -> None:
    """Record that an interview is still connected. Load the attempt with a lock.

    After a lost connection the clock was paused, so the lost time is given back. When
    the candidate comes back too late, a person decides what happens. A stopped or
    submitted attempt does not change.
    """
    if attempt.state not in (AttemptState.OPEN, AttemptState.DROPPED):
        return
    if now - attempt.last_seen_at > RECONNECT_LIMIT:
        stop_session(attempt)
        return
    attempt.deadline_at += _paused_time(attempt, now)
    attempt.state = AttemptState.OPEN
    attempt.dropped_at = None
    attempt.last_seen_at = now
    attempt.mark_updated(None)


def stop_session(attempt: Attempt) -> None:
    """The connection was lost for too long. Only a person decides how it goes on."""
    attempt.state = AttemptState.NEEDS_TEAM
    attempt.dropped_at = attempt.dropped_at or attempt.last_seen_at
    attempt.mark_updated(None)


async def finish_attempt(
    session: AsyncSession,
    attempt: Attempt,
    step: CampaignStep,
    submitted_by: SubmittedBy,
) -> None:
    """Submit an attempt and add a mark for every answer. Does not commit.

    Load the attempt with `for_update`. Works from every unfinished state, and a second
    call changes nothing. The stage of the application never changes here: only a person
    moves a candidate.
    """
    if attempt.state == AttemptState.SUBMITTED:
        return
    organisation_id = await session.scalar(
        select(Campaign.organisation_id).where(Campaign.id == step.campaign_id)
    )
    if organisation_id is None:
        raise NotFoundError

    attempt.state = AttemptState.SUBMITTED
    attempt.submitted_at = datetime.now(UTC)
    attempt.submitted_by = submitted_by
    attempt.mark_updated(None)

    if step.kind == StepKind.TEST:
        marks = await _build_test_marks(session, attempt, step)
    elif step.kind == StepKind.INTERVIEW:
        marks = await _build_interview_marks(session, attempt)
    elif step.kind == StepKind.GROUP_DISCUSSION:
        # It has a score of its own: `src/gd_evaluations`
        marks = []
    else:
        marks = _build_criteria_marks(
            attempt, step, is_empty=not await _has_result(session, attempt, step)
        )
    for mark in marks:
        mark.mark_created(None)
    session.add_all(marks)

    await add_job(
        session,
        kind=MARK_ATTEMPT_JOB,
        subject_type="attempt",
        subject_id=attempt.id,
        organisation_id=organisation_id,
        actor_id=None,
    )
    record_event(
        session,
        action=STEP_SUBMITTED_ACTION,
        entity_type="application",
        entity_id=attempt.application_id,
        organisation_id=organisation_id,
        actor_label=(
            CANDIDATE_ACTOR if submitted_by == SubmittedBy.CANDIDATE else SYSTEM_ACTOR
        ),
        after={
            "attempt_id": attempt.id,
            "step_id": step.id,
            "submitted_by": submitted_by,
        },
    )


async def _build_test_marks(
    session: AsyncSession, attempt: Attempt, step: CampaignStep
) -> list[Mark]:
    questions = await question_service.list_test_questions(
        session, step.campaign_job_id, step_id=step.id, approved_only=True
    )
    answers = {
        answer.question_id: answer.value
        for answer in await _list_answers(session, attempt)
    }
    marks = []
    for question in questions:
        score, marked_by = _mark_by_key(question, answers.get(question.id, {}))
        marks.append(
            Mark(
                attempt_id=attempt.id,
                question_id=question.id,
                score=score,
                marked_by=marked_by,
            )
        )
    return marks


def _mark_by_key(
    question: TestQuestion, value: dict[str, Any]
) -> tuple[int | None, MarkedBy]:
    """The mark that needs no judgement. Everything else waits for the AI or a person."""
    if question.type == QuestionType.CHOICE:
        option = value.get("option")
        is_right = option is not None and option == question.correct_option
        return (100 if is_right else 0), MarkedBy.KEY
    field = "code" if question.type == QuestionType.CODE else "text"
    if not value.get(field, "").strip():
        return 0, MarkedBy.KEY
    return None, MarkedBy.PERSON


async def _build_interview_marks(session: AsyncSession, attempt: Attempt) -> list[Mark]:
    # A follow-up has no mark of its own. It is read together with its question
    turn_ids = await session.scalars(
        select(InterviewTurn.id).where(
            InterviewTurn.attempt_id == attempt.id,
            InterviewTurn.kind.in_([TurnKind.QUESTION, TurnKind.OWN_ANSWER]),
            InterviewTurn.deleted_at.is_(None),
        )
    )
    return [
        Mark(
            attempt_id=attempt.id,
            turn_id=turn_id,
            score=None,
            marked_by=MarkedBy.PERSON,
        )
        for turn_id in turn_ids
    ]


def _build_criteria_marks(
    attempt: Attempt, step: CampaignStep, *, is_empty: bool
) -> list[Mark]:
    """One for each line of the scoring guide. Nothing handed in needs no judgement."""
    return [
        Mark(
            attempt_id=attempt.id,
            criterion=number,
            score=0 if is_empty else None,
            marked_by=MarkedBy.KEY if is_empty else MarkedBy.PERSON,
        )
        for number, _ in enumerate(step.content.get("criteria", []))
    ]


async def _has_result(
    session: AsyncSession, attempt: Attempt, step: CampaignStep
) -> bool:
    """Whether the candidate did anything in a round with a scoring guide."""
    found = {
        StepKind.WORK_TASK: or_(
            exists().where(
                WorkSubmission.attempt_id == attempt.id,
                WorkSubmission.deleted_at.is_(None),
                or_(
                    func.btrim(WorkSubmission.body) != "",
                    WorkSubmission.link != "",
                    func.btrim(WorkSubmission.code) != "",
                    WorkSubmission.code_answers.is_not(None),
                    WorkSubmission.project_files.is_not(None),
                ),
            ),
            exists().where(
                WorkFile.attempt_id == attempt.id, WorkFile.deleted_at.is_(None)
            ),
        ),
    }.get(StepKind(step.kind))
    return found is None or bool(await session.scalar(select(found)))


async def _list_answers(session: AsyncSession, attempt: Attempt) -> list[TestAnswer]:
    rows = await session.scalars(
        select(TestAnswer).where(
            TestAnswer.attempt_id == attempt.id, TestAnswer.deleted_at.is_(None)
        )
    )
    return list(rows)


# Notice


async def _get_step(
    session: AsyncSession, candidate: CandidateContext, step_id: str
) -> CampaignStep:
    step = await session.scalar(
        select(CampaignStep).where(
            CampaignStep.id == step_id,
            CampaignStep.campaign_job_id == candidate.application.campaign_job_id,
            CampaignStep.deleted_at.is_(None),
        )
    )
    if step is None:
        raise NotFoundError
    return step


def get_monitoring(application: Application, step: CampaignStep) -> Monitoring:
    """What is checked for this person. Approved help can switch the camera off."""
    if application.camera_off:
        return Monitoring.SCREEN
    return Monitoring(step.monitoring)


async def _has_accepted_notice(
    session: AsyncSession, application_id: str, step: CampaignStep
) -> bool:
    row = await session.scalar(
        select(NoticeAcceptance.id).where(
            NoticeAcceptance.application_id == application_id,
            NoticeAcceptance.step_id == step.id,
            NoticeAcceptance.version == step.notice_version,
            NoticeAcceptance.deleted_at.is_(None),
        )
    )
    return row is not None


async def _find_invitation(
    session: AsyncSession, application_id: str
) -> InterviewInvitation | None:
    """The current invitation of this person to a voice interview."""
    return await session.scalar(
        select(InterviewInvitation).where(
            InterviewInvitation.application_id == application_id,
            InterviewInvitation.revoked_at.is_(None),
            InterviewInvitation.deleted_at.is_(None),
        )
    )


def _is_held_in_person(
    invitation: InterviewInvitation | None, step: CampaignStep
) -> bool:
    return (
        invitation is not None
        and invitation.place == InterviewPlace.IN_PERSON
        and invitation.step_id == step.id
    )


async def _build_notice(
    session: AsyncSession,
    candidate: CandidateContext,
    step: CampaignStep,
    *,
    accepted: bool,
) -> StepNotice:
    monitoring = get_monitoring(candidate.application, step)
    invitation = checks = None
    if step.kind in CALL_KINDS:
        invitation = await _find_invitation(session, candidate.application.id)
    if invitation is not None:
        checks = proctoring_utils.find_setup(invitation, candidate.application)
    return StepNotice(
        step_id=step.id,
        kind=StepKind(step.kind),
        version=step.notice_version,
        monitoring=monitoring,
        notice=build_monitoring_notice(
            kind=StepKind(step.kind),
            monitoring=monitoring,
            version=step.notice_version,
            has_camera_checks=checks is not None and checks.can_ask,
            is_in_person=_is_held_in_person(invitation, step),
        ),
        accepted=accepted,
    )


async def get_notice(
    session: AsyncSession, candidate: CandidateContext, step_id: str
) -> StepNotice:
    step = await _get_step(session, candidate, step_id)
    accepted = await _has_accepted_notice(session, candidate.application.id, step)
    return await _build_notice(session, candidate, step, accepted=accepted)


async def accept_notice(
    session: AsyncSession, candidate: CandidateContext, step_id: str, version: int
) -> StepNotice:
    """Accept the current version. Accepting twice changes nothing. Commits."""
    step = await _get_step(session, candidate, step_id)
    if version != step.notice_version:
        raise NoticeChangedError
    await session.execute(
        insert(NoticeAcceptance)
        .values(
            id=generate_id(),
            application_id=candidate.application.id,
            step_id=step.id,
            version=version,
        )
        .on_conflict_do_nothing(
            index_elements=["application_id", "step_id", "version"],
            index_where=NoticeAcceptance.deleted_at.is_(None),
        )
    )
    await session.commit()
    return await _build_notice(session, candidate, step, accepted=True)


# Start


async def start_attempt(
    session: AsyncSession,
    candidate: CandidateContext,
    step_id: str,
    mode: AttemptMode,
    *,
    is_at_company: bool = False,
    is_by_voice: bool = False,
) -> tuple[Attempt, CampaignStep, bool]:
    """Start a step, or return the attempt that is already running.

    `is_at_company` is only for the hiring team's Start of an in-person interview, and
    `is_by_voice` for a live call. A group discussion has no written form.

    The last value tells if the attempt is new. Does not commit, so the first question
    of an interview can be saved in the same transaction.
    """
    campaign, link, application = await _lock_for_start(session, candidate)
    step = await _get_step(session, candidate, step_id)
    now = datetime.now(UTC)

    # Comes first, because a started step can be finished in a paused campaign
    running = await _get_unfinished(session, application.id, step.id)
    if running is not None:
        await _finish_if_time_up(session, running, step, now)
        return running, step, False
    # Hold is private, so the answer is the same as for any step that is not open
    if application.on_hold:
        raise StepNotStartedError(StartProblem.STEP_NOT_AVAILABLE)
    if step.kind == StepKind.GROUP_DISCUSSION and not is_by_voice:
        raise StepNotStartedError(StartProblem.STEP_NOT_AVAILABLE)
    if step.kind in CALL_KINDS and not is_at_company:
        invitation = await _find_invitation(session, application.id)
        if _is_held_in_person(invitation, step):
            raise StepNotStartedError(StartProblem.HELD_IN_PERSON)

    second_try = await session.scalar(
        select(SecondTry)
        .where(
            SecondTry.application_id == application.id,
            SecondTry.step_id == step.id,
            SecondTry.used_at.is_(None),
            SecondTry.deleted_at.is_(None),
        )
        .with_for_update()
    )
    last_number = await session.scalar(
        select(func.max(Attempt.number)).where(
            Attempt.application_id == application.id,
            Attempt.step_id == step.id,
            Attempt.deleted_at.is_(None),
        )
    )
    problem = await _find_start_problem(
        session,
        campaign,
        application,
        step,
        has_second_try=second_try is not None,
        has_finished=last_number is not None,
        now=now,
    )
    if problem is not None:
        raise StepNotStartedError(problem)

    minutes = step.minutes
    if application.extra_time:
        # Rounded up, the same as in the invitation
        minutes = math.ceil(minutes * EXTRA_TIME_FACTOR)
    is_text = application.text_only or step.kind not in VOICE_KINDS
    attempt = Attempt(
        id=generate_id(),
        application_id=application.id,
        step_id=step.id,
        number=(last_number or 0) + 1,
        state=AttemptState.OPEN,
        mode=AttemptMode.TEXT if is_text else mode,
        started_at=now,
        deadline_at=now + timedelta(minutes=minutes),
        last_seen_at=now,
        is_shuffled=step.kind == StepKind.TEST,
        warnings_explained=False,
    )
    attempt.mark_created(None)
    try:
        async with session.begin_nested():
            session.add(attempt)
    except IntegrityError:
        # Another request started it at the same moment
        running = await _get_unfinished(session, application.id, step.id)
        if running is None:
            raise
        return running, step, False

    if second_try is not None:
        second_try.used_at = now
        second_try.mark_updated(None)
    if step.kind in CALL_KINDS:
        await _clear_time_request(session, application.id)
        if last_number is None:
            await billing_service.use_credit(
                session, application.organisation_id, application.id
            )
    if link.scoring_locked_at is None:
        # From now on everyone who applies for this job gets the same questions
        link.scoring_locked_at = now
        link.mark_updated(None)
        campaign_service.touch_campaign(campaign, None)
    record_event(
        session,
        action=STEP_STARTED_ACTION,
        entity_type="application",
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_label=CANDIDATE_ACTOR,
        after={"attempt_id": attempt.id, "step_id": step.id, "number": attempt.number},
    )
    return attempt, step, True


async def _clear_time_request(session: AsyncSession, application_id: str) -> None:
    """Someone who starts the interview does not need the other time they asked for."""
    await session.execute(
        update(InterviewWindow)
        .where(
            InterviewWindow.application_id == application_id,
            InterviewWindow.new_time_request.is_not(None),
            InterviewWindow.deleted_at.is_(None),
        )
        .values(new_time_request=None, updated_by=None)
        .execution_options(synchronize_session=False)
    )


async def _lock_for_start(
    session: AsyncSession, candidate: CandidateContext
) -> tuple[Campaign, CampaignJob, Application]:
    """Lock the campaign and then the application, and read both again."""
    link_query = select(CampaignJob).where(
        CampaignJob.id == candidate.application.campaign_job_id,
        CampaignJob.deleted_at.is_(None),
    )
    link = await session.scalar(link_query)
    is_first_start = link is None or link.scoring_locked_at is None
    campaign = await session.scalar(
        select(Campaign)
        .where(Campaign.id == candidate.campaign.id, Campaign.deleted_at.is_(None))
        # Later starts only need the status to stay the same, so they can run together
        .with_for_update(read=not is_first_start)
        .execution_options(populate_existing=True)
    )
    # Again, because another first start or an edit could have held the lock
    link = await session.scalar(link_query.execution_options(populate_existing=True))
    application = await session.scalar(
        select(Application)
        .where(
            Application.id == candidate.application.id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if campaign is None or link is None or application is None:
        raise NotFoundError
    return campaign, link, application


async def _get_unfinished(
    session: AsyncSession, application_id: str, step_id: str
) -> Attempt | None:
    return await session.scalar(
        select(Attempt)
        .where(
            Attempt.application_id == application_id,
            Attempt.step_id == step_id,
            Attempt.state != AttemptState.SUBMITTED,
            Attempt.deleted_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )


async def _find_start_problem(
    session: AsyncSession,
    campaign: Campaign,
    application: Application,
    step: CampaignStep,
    *,
    has_second_try: bool,
    has_finished: bool,
    now: datetime,
) -> StartProblem | None:
    if campaign.status != CampaignStatus.PUBLISHED:
        return StartProblem.CAMPAIGN_NOT_ACTIVE
    if application.stage in FINAL_STAGES or (
        application.current_step_id != step.id and not has_second_try
    ):
        return StartProblem.STEP_NOT_AVAILABLE
    left_out = await session.scalar(
        select(StepLeftOut.id).where(
            StepLeftOut.application_id == application.id,
            StepLeftOut.step_id == step.id,
            StepLeftOut.deleted_at.is_(None),
        )
    )
    if left_out is not None:
        return StartProblem.STEP_NOT_AVAILABLE
    if step.kind not in RUNNABLE_KINDS:
        return StartProblem.STEP_NOT_AVAILABLE
    if has_finished and not has_second_try:
        return StartProblem.ALREADY_FINISHED
    if application.data_notice_accepted_at is None:
        return StartProblem.DATA_NOTICE_NEEDED
    if not await _has_accepted_notice(session, application.id, step):
        return StartProblem.MONITORING_NOTICE_NEEDED
    if step.kind in CALL_KINDS:
        open_window = await session.scalar(
            select(InterviewWindow.id).where(
                InterviewWindow.application_id == application.id,
                # Not the time of an earlier interview
                or_(
                    InterviewWindow.step_id == step.id,
                    InterviewWindow.step_id.is_(None),
                ),
                InterviewWindow.starts_at <= now,
                InterviewWindow.ends_at > now,
                InterviewWindow.deleted_at.is_(None),
            )
        )
        if open_window is None:
            return StartProblem.INTERVIEW_NOT_OPEN
        # Another try of someone who already used a credit is free
        if not has_finished and not await billing_service.can_start_interview(
            session, application.organisation_id, application.id
        ):
            return StartProblem.INTERVIEW_LIMIT_REACHED
    return None


# Read


async def _finish_if_time_up(
    session: AsyncSession, attempt: Attempt, step: CampaignStep, now: datetime
) -> None:
    """End a step at its deadline. An interview may finish its current question."""
    if (
        step.kind not in CALL_KINDS
        and attempt.state != AttemptState.SUBMITTED
        and is_time_up(attempt, now)
    ):
        await finish_attempt(session, attempt, step, SubmittedBy.TIME)


def build_summary(
    candidate: CandidateContext, attempt: Attempt, step: CampaignStep
) -> AttemptSummary:
    now = datetime.now(UTC)
    return AttemptSummary(
        id=attempt.id,
        step_id=step.id,
        kind=StepKind(step.kind),
        number=attempt.number,
        state=AttemptState(attempt.state),
        mode=AttemptMode(attempt.mode),
        monitoring=get_monitoring(candidate.application, step),
        started_at=attempt.started_at,
        deadline_at=get_deadline(attempt, step.kind, now),
        server_now=now,
        submitted_at=attempt.submitted_at,
    )


async def read_attempt(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> AttemptRead:
    """The attempt with its questions and saved answers. Ends one that is over."""
    attempt, step = await get_own_attempt(session, candidate, attempt_id)
    is_test = step.kind == StepKind.TEST
    now = datetime.now(UTC)
    if (
        step.kind not in CALL_KINDS
        and attempt.state != AttemptState.SUBMITTED
        and is_time_up(attempt, now)
    ):
        attempt, step = await get_own_attempt(
            session, candidate, attempt_id, for_update=True
        )
        await _finish_if_time_up(session, attempt, step, now)
        await session.commit()

    questions: list[TestQuestion] = []
    answers: list[TestAnswer] = []
    # A finished test does not show its questions again
    if is_test and attempt.state != AttemptState.SUBMITTED:
        questions = arrange_questions(
            attempt,
            await question_service.list_test_questions(
                session, step.campaign_job_id, step_id=step.id, approved_only=True
            ),
        )
        answers = await _list_answers(session, attempt)
    by_id = {question.id: question for question in questions}
    return AttemptRead(
        **build_summary(candidate, attempt, step).model_dump(),
        questions=[_hide_keys(attempt, question) for question in questions],
        answers=[
            SavedAnswer(
                question_id=answer.question_id,
                value=_show_answer(attempt, by_id[answer.question_id], answer.value),
                saved_at=answer.saved_at,
            )
            for answer in answers
            if answer.question_id in by_id
        ],
    )


def arrange_questions(
    attempt: Attempt, questions: list[TestQuestion]
) -> list[TestQuestion]:
    """The questions in the order this candidate sees them."""
    if not attempt.is_shuffled:
        return questions
    by_id = {question.id: question for question in questions}
    return [by_id[item] for item in shuffle_ids(attempt.id, list(by_id))]


def _list_option_order(attempt: Attempt, question: TestQuestion) -> list[int]:
    """The original index of each option, as shown. Answers are saved with the original."""
    if not attempt.is_shuffled:
        return list(range(len(question.options)))
    return shuffle_options(attempt.id, question.id, question.options)


def _show_answer(
    attempt: Attempt, question: TestQuestion, value: dict[str, Any]
) -> dict[str, Any]:
    option = value.get("option")
    order = _list_option_order(attempt, question)
    if question.type != QuestionType.CHOICE or option not in order:
        return value
    return {"option": order.index(option)}


def _hide_keys(attempt: Attempt, question: TestQuestion) -> CandidateQuestion:
    """Copy only what a candidate may see, field by field."""
    is_code = question.type == QuestionType.CODE
    code = question.code or {}
    return CandidateQuestion(
        id=question.id,
        type=QuestionType(question.type),
        body=question.body,
        marks=question.marks,
        options=(
            [question.options[i] for i in _list_option_order(attempt, question)]
            if question.type == QuestionType.CHOICE
            else []
        ),
        starter=(code.get("starter") or {}) if is_code else {},
        sample_tests=(code.get("sample_tests") or []) if is_code else [],
    )


# Answers


async def _get_question(
    session: AsyncSession, step: CampaignStep, question_id: str
) -> TestQuestion:
    question = await session.scalar(
        select(TestQuestion).where(
            TestQuestion.id == question_id,
            TestQuestion.campaign_job_id == step.campaign_job_id,
            TestQuestion.step_id == step.id,
            TestQuestion.approved_at.is_not(None),
            TestQuestion.deleted_at.is_(None),
        )
    )
    if question is None:
        raise NotFoundError
    return question


def _check_test_running(attempt: Attempt, step: CampaignStep, now: datetime) -> None:
    if step.kind != StepKind.TEST:
        raise NotATestError
    if attempt.state == AttemptState.SUBMITTED:
        raise AttemptFinishedError
    if is_time_up(attempt, now):
        raise TimeUpError


async def save_answer(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    question_id: str,
    answer: ChoiceAnswer | TextAnswer | CodeAnswer,
) -> datetime:
    """Save one answer over the earlier one, and return when. Commits."""
    attempt, step = await _load_attempt(session, candidate, attempt_id, lock="share")
    # After the lock, because waiting for it can take until the deadline
    now = datetime.now(UTC)
    _check_test_running(attempt, step, now)
    question = await _get_question(session, step, question_id)
    if not isinstance(answer, ANSWER_TYPES[QuestionType(question.type)]):
        raise InvalidFieldError("body", AttemptMessage.ANSWER_WRONG_TYPE)
    if (
        isinstance(answer, ChoiceAnswer)
        and answer.option is not None
        and answer.option >= len(question.options)
    ):
        raise InvalidFieldError("body.option", AttemptMessage.OPTION_UNKNOWN)

    value = answer.model_dump(mode="json")
    if isinstance(answer, ChoiceAnswer) and answer.option is not None:
        value["option"] = _list_option_order(attempt, question)[answer.option]
    await session.execute(
        insert(TestAnswer)
        .values(
            id=generate_id(),
            attempt_id=attempt.id,
            question_id=question.id,
            value=value,
            saved_at=now,
        )
        .on_conflict_do_update(
            index_elements=["attempt_id", "question_id"],
            index_where=TestAnswer.deleted_at.is_(None),
            set_={"value": value, "saved_at": now, "updated_at": now},
        )
    )
    await session.commit()
    return now


# Warnings


async def _list_warnings(
    session: AsyncSession, attempt_id: str
) -> list[AttemptWarning]:
    rows = await session.scalars(
        select(AttemptWarning)
        .where(
            AttemptWarning.attempt_id == attempt_id, AttemptWarning.deleted_at.is_(None)
        )
        .order_by(AttemptWarning.happened_at, AttemptWarning.id)
    )
    return list(rows)


async def add_warnings(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    items: list[WarningCreate],
) -> int:
    """Save new warnings and return how many. They never stop a step or change a mark."""
    attempt, step = await get_own_attempt(
        session, candidate, attempt_id, for_update=True
    )
    if attempt.state == AttemptState.SUBMITTED:
        raise AttemptFinishedError
    if get_monitoring(candidate.application, step) == Monitoring.SCREEN:
        for index, item in enumerate(items):
            if item.type in CAMERA_WARNINGS:
                raise InvalidFieldError(
                    f"body.items.{index}.type", AttemptMessage.WARNING_TYPE_OFF
                )

    latest = datetime.now(UTC)
    if step.kind not in CALL_KINDS:
        latest = min(latest, attempt.deadline_at)
    saved = await _list_warnings(session, attempt.id)
    client_ids = {warning.client_id for warning in saved}
    times: dict[str, list[datetime]] = {}
    for warning in saved:
        times.setdefault(warning.type, []).append(warning.happened_at)

    added = 0
    for item in sorted(items, key=lambda item: item.happened_at):
        if len(saved) + added >= MAX_WARNINGS_PER_ATTEMPT:
            break
        happened_at = max(attempt.started_at, min(item.happened_at, latest))
        same_type = times.setdefault(item.type, [])
        if item.client_id in client_ids or any(
            abs(happened_at - other) < SAME_WARNING_WITHIN for other in same_type
        ):
            continue
        warning = AttemptWarning(
            attempt_id=attempt.id,
            client_id=item.client_id,
            type=item.type,
            happened_at=happened_at,
            seconds=item.seconds,
            characters=item.characters,
            place=item.place,
        )
        warning.mark_created(None)
        session.add(warning)
        client_ids.add(item.client_id)
        same_type.append(happened_at)
        added += 1
    await session.commit()
    return added


async def list_own_warnings(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> tuple[Attempt, list[AttemptWarning]]:
    attempt, _ = await get_own_attempt(session, candidate, attempt_id)
    return attempt, await _list_warnings(session, attempt.id)


async def add_explanations(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    items: list[ExplanationCreate],
) -> tuple[Attempt, list[AttemptWarning]]:
    """Save the candidate's words about warnings. An empty list skips it. Commits."""
    # The lock keeps a decision from being made in between
    stage = await session.scalar(
        select(Application.stage)
        .where(
            Application.id == candidate.application.id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
        )
        .with_for_update(read=True)
    )
    if stage is None:
        # The person's data was deleted while this request was waiting
        raise NotFoundError
    attempt, _ = await get_own_attempt(session, candidate, attempt_id, for_update=True)
    if attempt.state != AttemptState.SUBMITTED:
        raise ExplanationRefusedError(AttemptMessage.NOT_FINISHED)
    if stage in FINAL_STAGES:
        raise ExplanationRefusedError

    warnings = await _list_warnings(session, attempt.id)
    by_id = {warning.id: warning for warning in warnings}
    for item in items:
        warning = by_id.get(item.warning_id)
        if warning is None:
            raise NotFoundError
        text = item.text.strip()
        # The same text again is a repeated request, not a change
        if not text or warning.explanation == text:
            continue
        if warning.explanation is not None:
            raise ExplanationRefusedError(AttemptMessage.EXPLANATION_EXISTS)
        warning.explanation = text
        warning.mark_updated(None)
    attempt.warnings_explained = True
    attempt.mark_updated(None)
    await session.commit()
    return attempt, warnings


# Contact, mode and submit


async def save_contact(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> Attempt:
    """Record that the candidate is still there. Commits."""
    attempt, step = await get_own_attempt(
        session, candidate, attempt_id, for_update=True
    )
    now = datetime.now(UTC)
    if step.kind in CALL_KINDS:
        if attempt.state != AttemptState.SUBMITTED:
            await check_not_by_voice(session, attempt)
        note_contact(attempt, now)
    elif attempt.state != AttemptState.SUBMITTED:
        # Only the clock of an interview can pause
        attempt.last_seen_at = now
        attempt.mark_updated(None)
        await _finish_if_time_up(session, attempt, step, now)
    await session.commit()
    return attempt


async def change_mode(
    session: AsyncSession,
    candidate: CandidateContext,
    attempt_id: str,
    mode: AttemptMode,
) -> tuple[Attempt, CampaignStep]:
    """Switch between voice and text. It never affects the score. Commits."""
    attempt, step = await get_own_attempt(
        session, candidate, attempt_id, for_update=True
    )
    if attempt.state == AttemptState.SUBMITTED:
        raise AttemptFinishedError
    await check_not_by_voice(session, attempt)
    if mode == AttemptMode.VOICE and (
        candidate.application.text_only or step.kind not in VOICE_KINDS
    ):
        raise ModeNotAvailableError
    if attempt.mode != mode:
        attempt.mode = mode
        attempt.mark_updated(None)
        await session.commit()
    return attempt, step


async def submit_attempt(
    session: AsyncSession, candidate: CandidateContext, attempt_id: str
) -> SubmitRead:
    """Finish the step. Submitting again returns the same result. Commits."""
    attempt, step = await get_own_attempt(
        session, candidate, attempt_id, for_update=True
    )
    now = datetime.now(UTC)
    if attempt.state != AttemptState.SUBMITTED:
        await check_not_by_voice(session, attempt)
        is_late = step.kind not in CALL_KINDS and is_time_up(attempt, now)
        if step.kind in CALL_KINDS:
            note_contact(attempt, now)
        if attempt.state == AttemptState.NEEDS_TEAM:
            await session.commit()
            raise SessionStoppedError
        await finish_attempt(
            session,
            attempt,
            step,
            SubmittedBy.TIME if is_late else SubmittedBy.CANDIDATE,
        )
        await session.commit()

    to_explain = 0
    if not attempt.warnings_explained:
        to_explain = await session.scalar(
            select(func.count())
            .select_from(AttemptWarning)
            .where(
                AttemptWarning.attempt_id == attempt.id,
                AttemptWarning.explanation.is_(None),
                AttemptWarning.deleted_at.is_(None),
            )
        )
    return SubmitRead(
        state=AttemptState(attempt.state),
        submitted_at=attempt.submitted_at or now,
        warnings_to_explain=to_explain or 0,
    )
