"""Voice interviews: invitations, live sessions and their results.

A voice interview is one way to do an attempt. The attempt, its questions and marks stay
in the tables that written interviews use, so reports and reviews work for both.
"""

import hashlib
import hmac
import json
import logging
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts import service as attempt_service
from src.attempts.constants import (
    CANDIDATE_ACTOR,
    EXTRA_TIME_FACTOR,
    STEP_SUBMITTED_ACTION,
    AttemptMode,
    AttemptState,
    StartProblem,
    SubmittedBy,
)
from src.attempts.exceptions import StepNotStartedError
from src.attempts.models import Attempt, SecondTry
from src.audit.service import SYSTEM_ACTOR, record_event
from src.auth import utils as auth_utils
from src.auth.service import AuthContext
from src.background_jobs.service import add_job
from src.campaigns import service as campaign_service
from src.campaigns.constants import StepKind
from src.campaigns.models import Campaign, CampaignStep
from src.campaigns.utils import build_data_notice
from src.candidate_portal import service as portal_service
from src.candidate_portal.dependencies import CandidateContext
from src.candidates import service as candidate_service
from src.candidates.constants import FINAL_STAGES
from src.candidates.models import Application
from src.discussion_topics import service as topic_service
from src.exceptions import AppError, NotFoundError
from src.gd_evaluations import service as discussion_score_service
from src.group_discussions.constants import (
    MAX_BRIEF_LENGTH,
    TopicSource,
)
from src.group_discussions.schemas import DiscussionIntro, DiscussionSetup
from src.interview_plans import service as plan_service
from src.interview_plans.constants import NEXT_STEPS
from src.interview_plans.schemas import OwnQuestion, PlanRequest
from src.interviews import service as interview_service
from src.interviews.models import InterviewTurn, InterviewWindow
from src.jobs.models import Job
from src.live_view import service as live_view_service
from src.live_view.config import live_view_settings
from src.livekit import client as livekit_client
from src.livekit.config import livekit_settings
from src.messages import service as message_service
from src.messages.constants import MessageTemplate
from src.messages.utils import first_name
from src.models import generate_id
from src.organisations.constants import OrganisationStatus
from src.organisations.models import Organisation, OrganisationSettings
from src.proctoring import service as proctoring_service
from src.proctoring import utils as proctoring_utils
from src.proctoring.constants import OPEN_STATES
from src.proctoring.schemas import ProctoringSetup, ScanCheck, ScanTask
from src.proctoring.utils import build_camera_notice
from src.questions.constants import InterviewerRole
from src.recordings import service as recording_service
from src.recordings import utils as recording_utils
from src.recordings.models import InterviewRecording
from src.reports import service as report_service
from src.rounds import utils as round_utils
from src.rounds.schemas import DiscussionContent
from src.voice_interviews.constants import (
    CODE_TRIES,
    CONSENT_VERSION,
    EARLY_ARRIVAL,
    END_EMAIL_JOB,
    EVALUATE_JOB,
    INTEGRITY_EVENTS,
    INVITATION_PATH,
    MAX_EVENTS_PER_SESSION,
    MAX_MINUTES,
    MAX_STATIONS,
    MIN_MINUTES,
    RECORDING_FAILED,
    RECORDING_TRIES,
    REPEAT_AFTER,
    REPEATED_EVENTS,
    RUNNING_STATUSES,
    SCAN_CHECK_SECONDS,
    SESSION_SUBJECT,
    TEAM_START_PROBLEMS,
    AuditAction,
    BrowserEvent,
    EvaluationStatus,
    ExportFormat,
    InterviewPlace,
    InvitationState,
    LinkUnavailableReason,
    RecordingMode,
    SessionStatus,
    VoiceMessage,
)
from src.voice_interviews.exceptions import (
    InvitationNotValidError,
    NoInvitationError,
    RecordingUnavailableError,
    VoiceConflictError,
)
from src.voice_interviews.models import (
    ChatMessage,
    InterviewError,
    InterviewEvaluation,
    InterviewEvent,
    InterviewInvitation,
    TranscriptLine,
    VoiceSession,
)
from src.voice_interviews.schemas import (
    BrowserEvents,
    CandidateQuestionRead,
    ChatRead,
    ConsentCreate,
    ConsentRead,
    DiscussionResult,
    ErrorList,
    ErrorRead,
    EvaluationRead,
    EvaluationResult,
    EventList,
    EventRead,
    EventReview,
    ExportedEntry,
    ExportedTranscript,
    InterviewerIntro,
    InterviewInfo,
    InvitationCreate,
    InvitationCreated,
    InvitationDiscussion,
    InvitationEmailResult,
    InvitationLink,
    InvitationLinkResult,
    InvitationQuestion,
    InvitationRead,
    InvitationResult,
    JoinDetails,
    QuestionRead,
    RecordedMoment,
    SessionList,
    SessionRead,
    SessionState,
    TranscriptExport,
    TranscriptLineRead,
    TranscriptRead,
)
from src.voice_interviews.utils import (
    build_consent_notice,
    derive_code,
    derive_link_token,
    describe_event,
    format_clock,
    hash_code,
    write_transcript,
)
from voice_agent import contract as live_contract

logger = logging.getLogger(__name__)


@dataclass
class VoiceCandidate:
    """The person who opened an invitation. `campaign` is empty without one."""

    application: Application
    organisation: Organisation
    campaign: Campaign | None
    step: CampaignStep | None
    invitation: InterviewInvitation


@dataclass(frozen=True)
class _Times:
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    minutes: int


# Shared


async def _get_step(
    session: AsyncSession, application: Application, invitation: InterviewInvitation
) -> CampaignStep | None:
    """The interview round of an invitation. A job can have several."""
    if application.campaign_job_id is None:
        return None
    steps = await campaign_service.list_job_steps(session, application.campaign_job_id)
    for step in steps:
        if step.id == invitation.step_id:
            return step
    return await interview_service.find_interview_step(session, application)


def _is_time_of(window: InterviewWindow, step: CampaignStep) -> bool:
    """Not the time of another interview of the same candidate."""
    return window.step_id in (None, step.id)


def _get_times(
    invitation: InterviewInvitation,
    application: Application,
    step: CampaignStep | None,
    window: InterviewWindow | None,
) -> _Times:
    """In a campaign the interview time decides, because the team can still move it."""
    source: InterviewWindow | InterviewInvitation = invitation
    if step is not None and window is not None and _is_time_of(window, step):
        source = window
    minutes = step.minutes if step is not None else invitation.minutes
    if application.extra_time:
        minutes = math.ceil(minutes * EXTRA_TIME_FACTOR)
    return _Times(source.starts_at, source.ends_at, source.time_zone, minutes)


_RECORDING_SCOPE = [RecordingMode.OFF, RecordingMode.AUDIO, RecordingMode.VIDEO]


def _get_recording_mode(
    invitation: InterviewInvitation, application: Application
) -> RecordingMode:
    """Camera and voice, always. Only the voice at the company, where no camera is used,
    and with approved help without camera.

    What an older invitation says does not count any more.
    """
    if application.camera_off or _is_in_person(invitation):
        return RecordingMode.AUDIO
    return RecordingMode.VIDEO


def _has_consent(invitation: InterviewInvitation, application: Application) -> bool:
    """Whether they agreed to this notice and to everything that will be recorded."""
    if (
        invitation.consent_version != CONSENT_VERSION
        or invitation.consent_recording is None
    ):
        return False
    agreed = RecordingMode(invitation.consent_recording)
    needed = _get_recording_mode(invitation, application)
    return _RECORDING_SCOPE.index(agreed) >= _RECORDING_SCOPE.index(needed)


async def _find_latest_session(
    session: AsyncSession, application_id: str, step_id: str | None = None
) -> tuple[VoiceSession, Attempt] | None:
    """The newest call of a candidate, or of one interview round."""
    query = (
        select(VoiceSession, Attempt)
        .join(Attempt, Attempt.id == VoiceSession.attempt_id)
        .where(
            VoiceSession.application_id == application_id,
            VoiceSession.deleted_at.is_(None),
            Attempt.deleted_at.is_(None),
        )
    )
    if step_id is not None:
        query = query.where(Attempt.step_id == step_id)
    row = (
        await session.execute(query.order_by(VoiceSession.created_at.desc()).limit(1))
    ).one_or_none()
    return (row[0], row[1]) if row else None


def _find_state(
    times: _Times, latest: tuple[VoiceSession, Attempt] | None, now: datetime
) -> InvitationState | None:
    """None when the time has passed and nobody joined."""
    if latest is not None:
        voice, attempt = latest
        if voice.status in RUNNING_STATUSES:
            return InvitationState.RUNNING
        if attempt.state in (AttemptState.OPEN, AttemptState.DROPPED):
            # The team let them continue after a problem
            return InvitationState.RUNNING
        if attempt.state == AttemptState.NEEDS_TEAM:
            return InvitationState.STOPPED
        return InvitationState.FINISHED
    if now < times.starts_at:
        return InvitationState.UPCOMING
    if now < times.ends_at:
        return InvitationState.OPEN
    return None


async def _find_current(
    session: AsyncSession, invitation: InterviewInvitation
) -> tuple[VoiceSession, Attempt] | None:
    """The newest call, unless the team has allowed a new one after it."""
    latest = await _find_latest_session(
        session, invitation.application_id, invitation.step_id
    )
    if latest is None or latest[1].state != AttemptState.SUBMITTED:
        return latest
    voice, attempt = latest
    if attempt.step_id is None:
        return latest if voice.invitation_id == invitation.id else None
    can_repeat = await session.scalar(
        select(SecondTry.id).where(
            SecondTry.application_id == attempt.application_id,
            SecondTry.step_id == attempt.step_id,
            SecondTry.used_at.is_(None),
            SecondTry.deleted_at.is_(None),
        )
    )
    return None if can_repeat else latest


async def _active_invitation(
    session: AsyncSession, application_id: str
) -> InterviewInvitation | None:
    return await session.scalar(
        select(InterviewInvitation).where(
            InterviewInvitation.application_id == application_id,
            InterviewInvitation.revoked_at.is_(None),
            InterviewInvitation.deleted_at.is_(None),
        )
    )


# Invitations, for the hiring team


def _is_in_person(invitation: InterviewInvitation) -> bool:
    return invitation.place == InterviewPlace.IN_PERSON


@dataclass(frozen=True)
class _Venue:
    """Where the interview takes place."""

    place: InterviewPlace = InterviewPlace.VIRTUAL
    address: str = ""
    room_name: str = ""

    @property
    def recording_mode(self) -> RecordingMode:
        if self.place is InterviewPlace.IN_PERSON:
            return RecordingMode.AUDIO
        return RecordingMode.VIDEO


def _read_venue(invitation: InterviewInvitation) -> _Venue:
    return _Venue(
        InterviewPlace(invitation.place), invitation.address, invitation.room_name
    )


async def _read_invitation(
    session: AsyncSession,
    context: AuthContext,
    application: Application,
    invitation: InterviewInvitation,
) -> InvitationRead:
    step = await _get_step(session, application, invitation)
    window = await interview_service.get_window(session, application.id)
    times = _get_times(invitation, application, step, window)
    latest = await _find_current(session, invitation)
    state = _find_state(times, latest, datetime.now(UTC))
    code = None
    if _is_in_person(invitation) and "candidates.update" in context.permissions:
        link = recover_link(invitation)
        code = link.code if link else None
    return InvitationRead(
        id=invitation.id,
        state=state or InvitationState.FINISHED,
        place=InterviewPlace(invitation.place),
        address=invitation.address,
        room_name=invitation.room_name,
        code=code,
        starts_at=times.starts_at,
        ends_at=times.ends_at,
        time_zone=times.time_zone,
        minutes=times.minutes,
        recording_mode=_get_recording_mode(invitation, application),
        questions=[InvitationQuestion.model_validate(q) for q in invitation.questions],
        group_discussion=_read_discussion(invitation, step),
        proctoring=proctoring_utils.read_setup(invitation),
        consented_at=invitation.consent_at,
        # A later time from the team makes the invitation usable again
        is_no_show=invitation.no_show_at is not None and state is None,
    )


async def _find_round(
    session: AsyncSession, application: Application
) -> tuple[CampaignStep, _Times]:
    """The interview round this person is in, with the time the team offered."""
    if application.campaign_job_id is None:
        raise VoiceConflictError(VoiceMessage.NO_ROUND, "no_round")
    step = await interview_service.find_interview_step(session, application)
    if step is None:
        raise VoiceConflictError(VoiceMessage.NO_STEP, "no_step")
    if not await interview_service.is_interview_due(session, application, step):
        raise VoiceConflictError(VoiceMessage.NOT_IN_INTERVIEW, "wrong_stage")
    window = await interview_service.get_window(session, application.id)
    if (
        window is None
        or not _is_time_of(window, step)
        or window.ends_at <= datetime.now(UTC)
    ):
        raise VoiceConflictError(VoiceMessage.TIME_NEEDED, "time_needed")
    return step, _read_times(window, step)


def _read_times(window: InterviewWindow, step: CampaignStep) -> _Times:
    return _Times(window.starts_at, window.ends_at, window.time_zone, step.minutes)


async def _check_questions(
    session: AsyncSession, step: CampaignStep, data: InvitationCreate
) -> None:
    """A skill has to be one of the job. Without one, the general skill is used."""
    if _is_discussion(step) and data.questions:
        raise VoiceConflictError(VoiceMessage.ONLY_A_TOPIC, "only_a_topic")
    rows = await campaign_service.list_job_skills(session, step.campaign_job_id)
    names = {row.name.lower() for row in rows}
    if not names:
        raise VoiceConflictError(VoiceMessage.NO_SKILLS, "no_skills")
    if any(
        question.skill and question.skill.lower() not in names
        for question in data.questions
    ):
        raise VoiceConflictError(VoiceMessage.UNKNOWN_SKILL, "unknown_skill")


def _is_discussion(step: CampaignStep | None) -> bool:
    return step is not None and step.kind == StepKind.GROUP_DISCUSSION


def _read_discussion(
    invitation: InterviewInvitation, step: CampaignStep | None
) -> DiscussionSetup | None:
    """An interview has none, also when its older invitation still says so."""
    if invitation.group_discussion is None or not _is_discussion(step):
        return None
    return DiscussionSetup.model_validate(invitation.group_discussion)


async def _choose_discussion(
    session: AsyncSession,
    application: Application,
    step: CampaignStep,
    choice: InvitationDiscussion,
) -> DiscussionSetup | None:
    """The discussion with its topic, so that later changes cannot reach the call."""
    if not _is_discussion(step):
        if choice.topic_id is not None or choice.topic:
            raise VoiceConflictError(VoiceMessage.NOT_A_DISCUSSION, "not_a_discussion")
        return None
    setup = DiscussionSetup.model_validate(
        DiscussionContent.model_validate(step.content).model_dump()
    )
    title, brief, category = setup.topic, setup.brief, setup.category
    topic_id = choice.topic_id
    if choice.topic:
        title, brief = choice.topic, choice.brief
    elif topic_id is None and setup.topic_source is TopicSource.BANK:
        topic_id = setup.topic_id
    elif topic_id is None and setup.topic_source is TopicSource.CHOOSE_AT_PLAN:
        raise VoiceConflictError(VoiceMessage.TOPIC_NEEDED, "topic_needed")
    if topic_id is not None:
        topic = await topic_service.find_topic(
            session, application.organisation_id, topic_id
        )
        if topic is None:
            raise VoiceConflictError(VoiceMessage.TOPIC_NOT_FOUND, "topic_not_found")
        title, brief = topic.title, topic.description[:MAX_BRIEF_LENGTH]
        if topic.category:
            category = live_contract.TopicCategory(topic.category)
    return DiscussionSetup.model_validate(
        setup.model_dump()
        | {
            "topic_source": TopicSource.FIXED,
            "topic_id": topic_id,
            "topic": title,
            "brief": brief,
            "category": category,
        }
    )


def _choose_proctoring(
    step: CampaignStep, choice: ProctoringSetup | None
) -> ProctoringSetup:
    """The box of the invitation decides. Everyone in a round gets the same details."""
    if choice is not None and choice.settings is not None:
        raise VoiceConflictError(VoiceMessage.OWN_PROCTORING, "own_proctoring")
    return proctoring_utils.choose_setup(
        choice, round_utils.read_interview_setup(step).proctoring
    )


async def _check_in_person(
    session: AsyncSession,
    step: CampaignStep,
    discussion: DiscussionSetup | None,
    data: InvitationCreate,
) -> None:
    """What cannot work on the computers of the company."""
    if discussion is not None:
        raise VoiceConflictError(
            VoiceMessage.NO_DISCUSSION_IN_PERSON, "discussion_not_possible"
        )
    if len(await plan_service.load_personas(session, step)) > MAX_STATIONS:
        raise VoiceConflictError(
            VoiceMessage.TOO_MANY_INTERVIEWERS, "too_many_interviewers"
        )
    if data.proctoring is not None and data.proctoring.is_enabled:
        raise VoiceConflictError(
            VoiceMessage.NO_PROCTORING_IN_PERSON, "proctoring_not_possible"
        )


async def create_invitation(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    data: InvitationCreate,
) -> InvitationCreated:
    """Replace the invitation of an interview round, to change what it holds.

    `ensure_invitation` makes the first one when the interview time is set.
    """
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    if application.withdrawn_at is not None or application.stage in FINAL_STAGES:
        raise VoiceConflictError(VoiceMessage.CLOSED, "closed")
    if application.text_only:
        raise VoiceConflictError(VoiceMessage.TEXT_ONLY, "text_only")
    latest = await _find_latest_session(session, application.id)
    if latest is not None and latest[0].status in RUNNING_STATUSES:
        raise VoiceConflictError(VoiceMessage.RUNNING, "running")
    step, times = await _find_round(session, application)
    await _check_questions(session, step, data)
    discussion = await _choose_discussion(
        session, application, step, data.group_discussion
    )
    venue = _Venue(data.place, data.address, data.room_name)
    if data.place is InterviewPlace.IN_PERSON:
        await _check_in_person(session, step, discussion, data)
        # The box of the round is meant for the candidate's own camera
        proctoring = ProctoringSetup(is_enabled=False)
    else:
        proctoring = _choose_proctoring(step, data.proctoring)

    previous = await _active_invitation(session, application.id)
    if previous is not None:
        previous.revoked_at = datetime.now(UTC)
        previous.mark_updated(context.user.id)
    invitation, code = await _add_invitation(
        session,
        application,
        step,
        times,
        questions=[question.model_dump(mode="json") for question in data.questions],
        discussion=discussion.model_dump(mode="json") if discussion else None,
        proctoring=proctoring.model_dump(mode="json"),
        venue=venue,
        actor=context,
    )
    email_queued = data.send_email and await _queue_email(
        session, application, invitation, f"{invitation.id}:created", context.user.id
    )
    result = InvitationCreated(
        invitation=await _read_invitation(session, context, application, invitation),
        url=(
            ""
            if _is_in_person(invitation)
            else auth_utils.build_link(
                INVITATION_PATH, derive_link_token(invitation.id)
            )
        ),
        code=code,
        email_queued=email_queued,
    )
    await session.commit()
    return result


async def ensure_invitation(
    session: AsyncSession,
    application: Application,
    step: CampaignStep,
    window: InterviewWindow,
    actor: AuthContext | None,
) -> InterviewInvitation | None:
    """Make the voice interview of a round ready for a person with an interview time.

    Call it whenever the time is set. The caller locks the application and commits.
    None: they answer in writing, or the team still has to choose the topic of their
    group discussion with `create_invitation`. `actor` is None for the candidate.
    """
    if application.text_only:
        return None
    actor_id = actor.user.id if actor else None
    times = _read_times(window, step)
    previous = await _active_invitation(session, application.id)
    is_same_round = previous is not None and previous.step_id == step.id
    if previous is not None and is_same_round and not await _is_used(session, previous):
        previous.starts_at, previous.ends_at = times.starts_at, times.ends_at
        previous.time_zone = times.time_zone
        previous.recording_mode = _read_venue(previous).recording_mode
        previous.no_show_at = None
        previous.mark_updated(actor_id)
        await session.flush()
        return previous

    questions: list[dict[str, Any]] = []
    venue = _Venue()
    if previous is not None:
        previous.revoked_at = datetime.now(UTC)
        previous.mark_updated(actor_id)
        await session.flush()
    if previous is not None and is_same_round:
        # Another try of the same interview, so what the team chose for them stays
        questions = previous.questions
        discussion = previous.group_discussion
        proctoring = previous.proctoring
        venue = _read_venue(previous)
    else:
        try:
            setup = await _choose_discussion(
                session, application, step, InvitationDiscussion()
            )
        except VoiceConflictError as exc:
            if exc.data == {"reason": "topic_needed"}:
                # The round leaves the topic to a choice for each person. Without this,
                # nobody could be moved to it
                return None
            raise
        discussion = setup.model_dump(mode="json") if setup else None
        proctoring = _choose_proctoring(step, None).model_dump(mode="json")
    invitation, _ = await _add_invitation(
        session,
        application,
        step,
        times,
        questions=questions,
        discussion=discussion,
        proctoring=proctoring,
        venue=venue,
        actor=actor,
    )
    return invitation


async def _is_used(session: AsyncSession, invitation: InterviewInvitation) -> bool:
    """Whether they already did this interview, by voice or in writing."""
    used = await session.scalar(
        select(Attempt.id)
        .where(
            Attempt.application_id == invitation.application_id,
            Attempt.step_id == invitation.step_id,
            Attempt.created_at >= invitation.created_at,
            Attempt.deleted_at.is_(None),
        )
        .limit(1)
    )
    return used is not None


async def _add_invitation(
    session: AsyncSession,
    application: Application,
    step: CampaignStep,
    times: _Times,
    *,
    questions: list[dict[str, Any]],
    discussion: dict[str, Any] | None,
    proctoring: dict[str, Any] | None,
    venue: _Venue,
    actor: AuthContext | None,
) -> tuple[InterviewInvitation, str]:
    """Save a new invitation and return it with its code. Revoke an earlier one first."""
    # The earlier one has to be saved first, because only one can be active
    await session.flush()
    invitation_id = generate_id()
    invitation = InterviewInvitation(
        id=invitation_id,
        application_id=application.id,
        step_id=step.id,
        token_hash=auth_utils.hash_token(derive_link_token(invitation_id)),
        starts_at=times.starts_at,
        ends_at=times.ends_at,
        time_zone=times.time_zone,
        # Only a copy: the minutes of the round count
        minutes=min(max(times.minutes, MIN_MINUTES), MAX_MINUTES),
        place=venue.place,
        address=venue.address,
        room_name=venue.room_name,
        recording_mode=venue.recording_mode,
        questions=questions,
        group_discussion=discussion,
        proctoring=proctoring,
    )
    invitation.mark_created(actor.user.id if actor else None)
    code = await _save_with_code(session, invitation)
    record_event(
        session,
        action=AuditAction.INVITED,
        entity_type="application",
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=actor.user.id if actor else None,
        actor_label=actor.user.name if actor else SYSTEM_ACTOR,
        after={
            "invitation_id": invitation.id,
            "place": venue.place,
            "recording": venue.recording_mode,
            "has_group_discussion": discussion is not None,
            "has_proctoring": bool(proctoring and proctoring["is_enabled"]),
        },
    )
    return invitation, code


async def _queue_email(
    session: AsyncSession,
    application: Application,
    invitation: InterviewInvitation,
    key: str,
    actor_id: str,
) -> bool:
    """False when the same email was added before."""
    template = MessageTemplate.VOICE_INTERVIEW_VIRTUAL
    if _is_in_person(invitation):
        template = MessageTemplate.VOICE_INTERVIEW_IN_PERSON
    elif _is_discussion(await _get_step(session, application, invitation)):
        template = MessageTemplate.DISCUSSION_NEXT
    message = await message_service.queue_message(
        session,
        application=application,
        template=template,
        dedupe_key=f"voice_invitation:{key}",
        actor_id=actor_id,
    )
    return message is not None


async def send_invitation_email(
    session: AsyncSession, context: AuthContext, application_id: str
) -> InvitationEmailResult:
    """Email the current invitation, for the first time or again."""
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    invitation = await _active_invitation(session, application.id)
    if invitation is None or application.withdrawn_at is not None:
        raise VoiceConflictError(VoiceMessage.NO_INVITATION_TO_SEND, "no_invitation")
    now = datetime.now(UTC)
    if await _find_open_state(session, application, invitation, now) is None:
        raise VoiceConflictError(VoiceMessage.TIME_PASSED, "time_passed")
    if not _is_in_person(invitation) and recover_link(invitation) is None:
        raise VoiceConflictError(VoiceMessage.LINK_NOT_RECOVERABLE, "not_recoverable")
    # A double click sends one email, and a later click sends it again
    is_queued = await _queue_email(
        session,
        application,
        invitation,
        f"{invitation.id}:{now:%Y%m%d%H%M}",
        context.user.id,
    )
    await session.commit()
    return InvitationEmailResult(email_queued=is_queued)


async def _save_with_code(
    session: AsyncSession, invitation: InterviewInvitation
) -> str:
    for attempt in range(1, CODE_TRIES + 1):
        code = derive_code(invitation.id, attempt)
        invitation.code_hash = hash_code(code)
        try:
            async with session.begin_nested():
                session.add(invitation)
            return code
        except IntegrityError:
            # Someone else has this code
            if attempt == CODE_TRIES:
                raise
    raise AssertionError("unreachable")


async def read_invitation(
    session: AsyncSession, context: AuthContext, application_id: str
) -> InvitationResult:
    application = await candidate_service.get_application(
        session, context, application_id
    )
    invitation = await _active_invitation(session, application.id)
    return InvitationResult(
        invitation=(
            await _read_invitation(session, context, application, invitation)
            if invitation
            else None
        )
    )


async def read_invitation_link(
    session: AsyncSession, context: AuthContext, application_id: str
) -> InvitationLinkResult:
    """The link and the code again. They are worked out, because only hashes are saved."""
    application = await candidate_service.get_application(
        session, context, application_id
    )
    invitation = await _active_invitation(session, application.id)
    if invitation is None:
        return _no_link(LinkUnavailableReason.NONE)
    now = datetime.now(UTC)
    if await _find_open_state(session, application, invitation, now) is None:
        return _no_link(LinkUnavailableReason.CLOSED)
    if _is_in_person(invitation):
        return _no_link(LinkUnavailableReason.IN_PERSON)
    link = recover_link(invitation)
    if link is None:
        return _no_link(LinkUnavailableReason.NOT_RECOVERABLE)
    return InvitationLinkResult(link=link, unavailable_reason=None)


async def _find_open_state(
    session: AsyncSession,
    application: Application,
    invitation: InterviewInvitation,
    now: datetime,
) -> InvitationState | None:
    """None when the interview is over, stopped or missed."""
    step = await _get_step(session, application, invitation)
    window = await interview_service.get_window(session, application.id)
    times = _get_times(invitation, application, step, window)
    latest = await _find_current(session, invitation)
    state = _find_state(times, latest, now)
    if state in (InvitationState.STOPPED, InvitationState.FINISHED):
        return None
    return state


def _no_link(reason: LinkUnavailableReason) -> InvitationLinkResult:
    return InvitationLinkResult(link=None, unavailable_reason=reason)


def recover_link(invitation: InterviewInvitation) -> InvitationLink | None:
    """None for an older invitation, or after SECRET_KEY has changed."""
    token = derive_link_token(invitation.id)
    if not hmac.compare_digest(auth_utils.hash_token(token), invitation.token_hash):
        return None
    for attempt in range(1, CODE_TRIES + 1):
        code = derive_code(invitation.id, attempt)
        if hmac.compare_digest(hash_code(code), invitation.code_hash):
            url = auth_utils.build_link(INVITATION_PATH, token)
            return InvitationLink(url=url, code=code)
    return None


async def revoke_invitation(
    session: AsyncSession, context: AuthContext, application_id: str
) -> None:
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    invitation = await _active_invitation(session, application.id)
    if invitation is None:
        raise NotFoundError
    latest = await _find_latest_session(session, application.id)
    if latest is not None and latest[0].status in RUNNING_STATUSES:
        raise VoiceConflictError(VoiceMessage.RUNNING, "running")
    invitation.revoked_at = datetime.now(UTC)
    invitation.mark_updated(context.user.id)
    record_event(
        session,
        action=AuditAction.REVOKED,
        entity_type="application",
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"invitation_id": invitation.id},
    )
    await session.commit()


# The candidate


async def open_invitation(
    session: AsyncSession, *, token: str | None, code: str | None
) -> str:
    """Return the ID of the invitation that belongs to a valid link or code."""
    candidate = await _find_invited(session, token=token, code=code)
    if _is_in_person(candidate.invitation):
        # Or it could start on one screen by mistake
        raise InvitationNotValidError(VoiceMessage.AT_COMPANY, "in_person")
    return candidate.invitation.id


async def _find_invited(
    session: AsyncSession, *, token: str | None, code: str | None
) -> VoiceCandidate:
    if token is not None:
        match = InterviewInvitation.token_hash == auth_utils.hash_token(token)
    else:
        match = InterviewInvitation.code_hash == hash_code(code or "")
    invitation = await session.scalar(
        select(InterviewInvitation)
        .where(match, InterviewInvitation.deleted_at.is_(None))
        # A code that was withdrawn can belong to a newer invitation too
        .order_by(
            InterviewInvitation.revoked_at.is_not(None),
            InterviewInvitation.created_at.desc(),
        )
        .limit(1)
    )
    if invitation is None:
        raise InvitationNotValidError(VoiceMessage.CODE_NOT_VALID, "not_found")
    if invitation.revoked_at is not None:
        raise InvitationNotValidError(VoiceMessage.WITHDRAWN, "revoked")
    candidate = await load_candidate(session, invitation.id)
    window = await interview_service.get_window(session, candidate.application.id)
    times = _get_times(invitation, candidate.application, candidate.step, window)
    latest = await _find_current(session, invitation)
    if _find_state(times, latest, datetime.now(UTC)) is None:
        raise InvitationNotValidError(VoiceMessage.EXPIRED, "expired")
    return candidate


async def open_from_portal(session: AsyncSession, candidate: CandidateContext) -> str:
    """Return the ID of the invitation to the interview that is open for this person.

    Their time can be older than automatic invitations, so a missing one is made here.
    """
    application = await session.scalar(
        select(Application)
        .where(
            Application.id == candidate.application.id,
            Application.withdrawn_at.is_(None),
            Application.deleted_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if application is None:
        raise NoInvitationError
    active = await _active_invitation(session, application.id)
    if active is not None:
        latest = await _find_current(session, active)
        if latest is not None and latest[1].state in (
            AttemptState.OPEN,
            AttemptState.DROPPED,
        ):
            if _is_in_person(active):
                raise VoiceConflictError(VoiceMessage.AT_COMPANY, "in_person")
            # A started interview can always be finished
            return active.id
    if application.text_only:
        raise VoiceConflictError(VoiceMessage.TEXT_ONLY, "text_only")
    step = await interview_service.find_interview_step(session, application)
    if (
        step is None
        or application.on_hold
        or not await interview_service.is_interview_due(session, application, step)
    ):
        raise VoiceConflictError(VoiceMessage.NOT_OPEN, "not_open")
    window = await interview_service.get_window(session, application.id)
    if window is None or not _is_time_of(window, step):
        raise VoiceConflictError(VoiceMessage.NOT_OPEN, "not_open")
    invitation = active
    if active is None or active.step_id != step.id:
        if window.ends_at <= datetime.now(UTC):
            raise InvitationNotValidError(VoiceMessage.EXPIRED, "expired")
        if active is None and await _was_withdrawn(session, window, step):
            raise InvitationNotValidError(VoiceMessage.WITHDRAWN, "revoked")
        invitation = await ensure_invitation(session, application, step, window, None)
    if invitation is None:
        raise VoiceConflictError(VoiceMessage.NOT_READY, "not_ready")
    if _is_in_person(invitation):
        raise VoiceConflictError(VoiceMessage.AT_COMPANY, "in_person")
    times = _get_times(invitation, application, step, window)
    state = _find_state(
        times, await _find_current(session, invitation), datetime.now(UTC)
    )
    if state is None:
        raise InvitationNotValidError(VoiceMessage.EXPIRED, "expired")
    if state == InvitationState.STOPPED:
        raise VoiceConflictError(VoiceMessage.STOPPED, "stopped")
    if state == InvitationState.FINISHED:
        raise VoiceConflictError(VoiceMessage.FINISHED, "finished")
    invitation_id = invitation.id
    await session.commit()
    return invitation_id


async def _was_withdrawn(
    session: AsyncSession, window: InterviewWindow, step: CampaignStep
) -> bool:
    """Whether the team took the invitation back after it had offered this time."""
    withdrawn = await session.scalar(
        select(InterviewInvitation.id)
        .where(
            InterviewInvitation.application_id == window.application_id,
            InterviewInvitation.step_id == step.id,
            InterviewInvitation.revoked_at > window.updated_at,
            InterviewInvitation.deleted_at.is_(None),
        )
        .limit(1)
    )
    return withdrawn is not None


async def load_candidate(session: AsyncSession, invitation_id: str) -> VoiceCandidate:
    """Only the invitation they opened counts, so a replaced one lets nobody in."""
    row = (
        await session.execute(
            select(Application, Organisation, Campaign, InterviewInvitation)
            .join(Organisation, Organisation.id == Application.organisation_id)
            .outerjoin(Campaign, Campaign.id == Application.campaign_id)
            .join(
                InterviewInvitation,
                InterviewInvitation.application_id == Application.id,
            )
            .where(
                InterviewInvitation.id == invitation_id,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
                Organisation.deleted_at.is_(None),
                Organisation.status == OrganisationStatus.ACTIVE,
                or_(Application.campaign_id.is_(None), Campaign.deleted_at.is_(None)),
                InterviewInvitation.revoked_at.is_(None),
                InterviewInvitation.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NoInvitationError
    application = row[0]
    return VoiceCandidate(
        application=application,
        organisation=row[1],
        campaign=row[2],
        step=await _get_step(session, application, row[3]),
        invitation=row[3],
    )


def _campaign_context(candidate: VoiceCandidate) -> CandidateContext | None:
    if candidate.campaign is None:
        return None
    return CandidateContext(
        application=candidate.application,
        campaign=candidate.campaign,
        organisation=candidate.organisation,
    )


async def get_info(session: AsyncSession, candidate: VoiceCandidate) -> InterviewInfo:
    application, invitation = candidate.application, candidate.invitation
    window = await interview_service.get_window(session, application.id)
    times = _get_times(invitation, application, candidate.step, window)
    latest = await _find_current(session, invitation)
    now = datetime.now(UTC)
    mode = _get_recording_mode(candidate.invitation, application)
    title = await session.scalar(select(Job.title).where(Job.id == application.job_id))
    personas = await plan_service.load_personas(session, candidate.step)
    discussion = _describe_discussion(candidate, times)
    if latest is not None and latest[0].status in RUNNING_STATUSES:
        # What they agreed to does not change any more
        mode = RecordingMode(latest[0].recording_mode)
    checks = proctoring_utils.find_setup(invitation, application)
    return InterviewInfo(
        state=_find_state(times, latest, now) or InvitationState.FINISHED,
        first_name=first_name(application.name),
        company=candidate.organisation.name,
        job_title=title or "",
        minutes=times.minutes,
        starts_at=times.starts_at,
        ends_at=times.ends_at,
        waiting_room_at=times.starts_at - EARLY_ARRIVAL,
        time_zone=times.time_zone,
        server_now=now,
        recording_mode=mode,
        needs_camera=mode == RecordingMode.VIDEO
        or (checks is not None and checks.state in OPEN_STATES),
        interviewers=[
            InterviewerIntro(name=persona.name, role=persona.role)
            for persona in personas
        ],
        discussion=discussion,
        consent=await _read_consent(
            session, candidate, mode, has_discussion=discussion is not None
        ),
        next_steps=NEXT_STEPS,
    )


def _describe_discussion(
    candidate: VoiceCandidate, times: _Times
) -> DiscussionIntro | None:
    setup = _read_discussion(candidate.invitation, candidate.step)
    if setup is None:
        return None
    return plan_service.describe_discussion(
        candidate.application,
        setup,
        minutes=times.minutes,
        seed=candidate.invitation.id,
    )


async def _read_consent(
    session: AsyncSession,
    candidate: VoiceCandidate,
    mode: RecordingMode,
    *,
    has_discussion: bool,
) -> ConsentRead:
    data_notice = monitoring_notice = None
    context = _campaign_context(candidate)
    if candidate.application.data_notice_accepted_at is None:
        retention = await session.scalar(
            select(OrganisationSettings.retention_days).where(
                OrganisationSettings.organisation_id == candidate.organisation.id,
                OrganisationSettings.deleted_at.is_(None),
            )
        )
        data_notice = build_data_notice(
            organisation_name=candidate.organisation.name,
            retention_days=retention,
            has_interview=True,
        )
    if context is not None and candidate.step is not None:
        notice = await attempt_service.get_notice(session, context, candidate.step.id)
        monitoring_notice = None if notice.accepted else notice.notice
    is_accepted = _has_consent(candidate.invitation, candidate.application)
    proctoring_notice = None
    checks = proctoring_utils.find_setup(candidate.invitation, candidate.application)
    if checks is not None and checks.can_ask and not is_accepted:
        proctoring_notice = build_camera_notice(
            checks.settings,
            retention_days=await proctoring_service.get_retention_days(
                session, candidate.organisation.id, checks.settings
            ),
            version=CONSENT_VERSION,
        )
    return ConsentRead(
        is_needed=not is_accepted
        or data_notice is not None
        or monitoring_notice is not None,
        version=CONSENT_VERSION,
        notice=build_consent_notice(
            mode,
            has_discussion=has_discussion,
            can_be_watched=live_view_settings.LIVE_VIEW_MAX_VIEWERS > 0,
            is_in_person=_is_in_person(candidate.invitation),
        ),
        data_notice=data_notice,
        monitoring_notice=monitoring_notice,
        proctoring_notice=proctoring_notice,
    )


async def accept_consent(
    session: AsyncSession, candidate: VoiceCandidate, data: ConsentCreate
) -> None:
    """Save the agreement. Without it no session, and so no recording, can start."""
    if data.version != CONSENT_VERSION:
        raise VoiceConflictError(VoiceMessage.CONSENT_CHANGED, "consent_changed")
    context = _campaign_context(candidate)
    if context is not None and candidate.step is not None:
        if data.monitoring_version is not None:
            await attempt_service.accept_notice(
                session, context, candidate.step.id, data.monitoring_version
            )
        await portal_service.accept_data_notice(session, context)
    now = datetime.now(UTC)
    application = await session.scalar(
        select(Application)
        .where(
            Application.id == candidate.application.id,
            Application.withdrawn_at.is_(None),
            Application.deleted_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    invitation = await session.get(
        InterviewInvitation, candidate.invitation.id, populate_existing=True
    )
    if application is None or invitation is None or invitation.revoked_at is not None:
        raise NoInvitationError
    if application.data_notice_accepted_at is None:
        application.data_notice_accepted_at = now
        application.mark_updated(None)
    if not _has_consent(invitation, application):
        invitation.consent_at = now
        invitation.consent_version = CONSENT_VERSION
        invitation.consent_recording = _get_recording_mode(invitation, application)
        checks = proctoring_utils.find_setup(invitation, application)
        # A page that does not know the question sends no answer, which is a no
        invitation.consent_proctoring = (
            bool(data.accept_proctoring) if checks and checks.can_ask else None
        )
        invitation.mark_updated(None)
        record_event(
            session,
            action=AuditAction.CONSENTED,
            entity_type="application",
            entity_id=application.id,
            organisation_id=application.organisation_id,
            actor_label=CANDIDATE_ACTOR,
            after={
                "invitation_id": invitation.id,
                "version": CONSENT_VERSION,
                "recording": invitation.consent_recording,
                "proctoring": invitation.consent_proctoring,
            },
        )
    await session.commit()


# Joining


async def send_agent(session_id: str, room: str, plan: dict[str, Any]) -> None:
    """Send the interviewers to the room, unless they are there already."""
    metadata: dict[str, Any] = {"interview_id": session_id}
    is_in_person = plan.get("place") == live_contract.Place.IN_PERSON
    if is_in_person:
        # The agent waits for these computers before it reads the plan
        metadata["stations"] = [agent["role_type"] for agent in plan["agents"]]
    await livekit_client.open_room_with_agent(
        room, json.dumps(metadata), is_in_person=is_in_person
    )


async def join(session: AsyncSession, candidate: VoiceCandidate) -> JoinDetails:
    """Create the session on the first join, and give back the same one after that."""
    if _is_in_person(candidate.invitation):
        raise VoiceConflictError(VoiceMessage.AT_COMPANY, "in_person")
    if not _has_consent(candidate.invitation, candidate.application):
        raise VoiceConflictError(VoiceMessage.CONSENT_NEEDED, "consent_needed")
    # First, because the first join uses a credit
    livekit_client.check_configured()
    voice, is_new = await _find_or_create(session, candidate)
    now = datetime.now(UTC)
    session_id, room, plan = voice.id, voice.room, voice.plan
    needs_agent = voice.lease_expires_at is None or voice.lease_expires_at < now
    checks = await proctoring_service.prepare_join(
        session, voice, candidate.invitation, candidate.application
    )
    needs_scan = checks is not None and proctoring_service.needs_scan(checks, voice)
    scan_seconds = checks.settings["scan_seconds"] if checks else 0
    # Ends the transaction, so none is open while LiveKit is called
    await session.commit()
    if needs_scan:
        # The interviewer comes after the look around the room
        await livekit_client.open_room(room)
    elif needs_agent:
        await send_agent(session_id, room, plan)
    if checks is not None:
        await proctoring_service.request_proctor(session_id)
    return JoinDetails(
        session_id=session_id,
        url=livekit_settings.LIVEKIT_URL,
        token=livekit_client.create_join_token(
            room, livekit_client.get_candidate_identity(session_id)
        ),
        is_new=is_new,
        scan=(
            ScanTask(seconds=scan_seconds, check_every_seconds=SCAN_CHECK_SECONDS)
            if needs_scan
            else None
        ),
    )


# In person. The computers themselves are in src/interview_stations


@dataclass(frozen=True)
class InPersonState:
    """One in-person interview, for the page of the team and for each computer."""

    first_name: str
    job_title: str
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    # The names of the interviewers by role, in their order
    names: dict[InterviewerRole, str]
    # None before Start
    voice: VoiceSession | None
    is_over: bool


async def open_in_person(session: AsyncSession, code: str) -> VoiceCandidate:
    """The interview of a room code, once its computers may be set up."""
    candidate = await _find_invited(session, token=None, code=code)
    if not _is_in_person(candidate.invitation):
        raise VoiceConflictError(VoiceMessage.NOT_IN_PERSON, "not_in_person")
    state = await read_in_person(session, candidate)
    if state.is_over:
        raise VoiceConflictError(VoiceMessage.FINISHED, "finished")
    if state.voice is None and datetime.now(UTC) < state.starts_at - EARLY_ARRIVAL:
        raise VoiceConflictError(VoiceMessage.STATIONS_TOO_EARLY, "too_early")
    return candidate


async def load_in_person(
    session: AsyncSession, context: AuthContext, application_id: str
) -> VoiceCandidate:
    """The current in-person interview of a candidate, for the hiring team."""
    application = await candidate_service.get_application(
        session, context, application_id
    )
    invitation = await _active_invitation(session, application.id)
    if invitation is None:
        raise VoiceConflictError(VoiceMessage.NO_INVITATION_TO_SEND, "no_invitation")
    if not _is_in_person(invitation):
        raise VoiceConflictError(VoiceMessage.NOT_IN_PERSON, "not_in_person")
    try:
        return await load_candidate(session, invitation.id)
    except NoInvitationError as exc:
        # A 401 would log the team out
        raise VoiceConflictError(
            VoiceMessage.NO_INVITATION_TO_SEND, "no_invitation"
        ) from exc


async def read_in_person(
    session: AsyncSession, candidate: VoiceCandidate
) -> InPersonState:
    application = candidate.application
    window = await interview_service.get_window(session, application.id)
    times = _get_times(candidate.invitation, application, candidate.step, window)
    latest = await _find_current(session, candidate.invitation)
    state = _find_state(times, latest, datetime.now(UTC))
    voice = None
    if latest is not None and latest[0].status in RUNNING_STATUSES:
        voice = latest[0]
    if voice is not None:
        # The round can change, but not an interview that has started
        roles = {kind: role for role, kind in plan_service.ROLE_TYPES.items()}
        names = {
            roles[live_contract.RoleType(agent["role_type"])]: agent["display_name"]
            for agent in voice.plan["agents"]
        }
    else:
        personas = await plan_service.load_personas(session, candidate.step)
        names = {persona.role: persona.name for persona in personas}
        if len(personas) > MAX_STATIONS:
            raise VoiceConflictError(
                VoiceMessage.TOO_MANY_INTERVIEWERS, "too_many_interviewers"
            )
    title = await session.scalar(select(Job.title).where(Job.id == application.job_id))
    return InPersonState(
        first_name=first_name(application.name),
        job_title=title or "",
        starts_at=times.starts_at,
        ends_at=times.ends_at,
        time_zone=times.time_zone,
        names=names,
        voice=voice,
        is_over=state in (None, InvitationState.STOPPED, InvitationState.FINISHED),
    )


async def read_consent(session: AsyncSession, candidate: VoiceCandidate) -> ConsentRead:
    mode = _get_recording_mode(candidate.invitation, candidate.application)
    return await _read_consent(session, candidate, mode, has_discussion=False)


async def start_in_person(
    session: AsyncSession, candidate: VoiceCandidate
) -> VoiceSession:
    """Create the session, which uses a credit. The caller commits and sends the agent."""
    if (await read_consent(session, candidate)).is_needed:
        raise VoiceConflictError(
            VoiceMessage.CANDIDATE_CONSENT_NEEDED, "consent_needed"
        )
    livekit_client.check_configured()
    try:
        voice, _ = await _find_or_create(session, candidate)
    except (VoiceConflictError, StepNotStartedError) as exc:
        # Those texts speak to the candidate, but here the team reads them
        reason = str((exc.data or {}).get("reason"))
        if reason == StartProblem.INTERVIEW_LIMIT_REACHED:
            reason = "no_credits"
        text = TEAM_START_PROBLEMS.get(reason)
        if text is None:
            raise
        raise VoiceConflictError(text, reason) from exc
    return voice


async def check_scan(session: AsyncSession, candidate: VoiceCandidate) -> ScanCheck:
    """Where the look around the room is. It also sends the interviewer in time."""
    latest = await _find_latest_session(session, candidate.application.id)
    if latest is None or latest[0].status not in RUNNING_STATUSES:
        raise NotFoundError
    return await proctoring_service.check_scan(session, latest[0])


async def _find_or_create(
    session: AsyncSession, candidate: VoiceCandidate
) -> tuple[VoiceSession, bool]:
    application = candidate.application
    latest = await _find_current(session, candidate.invitation)
    if latest is not None:
        voice, attempt = latest
        if voice.status in RUNNING_STATUSES:
            return voice, False
        if attempt.state in (AttemptState.OPEN, AttemptState.DROPPED):
            _check_can_record()
            return await _revive(session, voice.id), False
        if attempt.state == AttemptState.NEEDS_TEAM:
            raise VoiceConflictError(VoiceMessage.STOPPED, "stopped")
    window = await interview_service.get_window(session, application.id)
    times = _get_times(candidate.invitation, application, candidate.step, window)
    now = datetime.now(UTC)
    state = _find_state(times, latest, now)
    if state == InvitationState.UPCOMING:
        raise VoiceConflictError(VoiceMessage.TOO_EARLY, "too_early")
    if state == InvitationState.FINISHED:
        raise VoiceConflictError(VoiceMessage.FINISHED, "finished")
    if state is None:
        raise VoiceConflictError(VoiceMessage.NOT_OPEN, "not_open")

    context = _campaign_context(candidate)
    if context is None or candidate.step is None:
        # An older invitation without a round. Only a started one can be finished
        raise VoiceConflictError(VoiceMessage.NOT_OPEN, "not_open")
    # Before the attempt, because that uses a credit
    _check_can_record()
    attempt, _, is_new = await attempt_service.start_attempt(
        session,
        context,
        candidate.step.id,
        AttemptMode.VOICE,
        is_at_company=_is_in_person(candidate.invitation),
        is_by_voice=True,
    )
    if not is_new:
        return await _get_running(session, attempt), False
    if attempt.mode == AttemptMode.TEXT:
        raise VoiceConflictError(VoiceMessage.TEXT_ONLY, "text_only")
    voice = await _create_session(session, candidate, attempt, times)
    return voice, True


def _check_can_record() -> None:
    """No interview goes on without its recording."""
    if not recording_service.is_available():
        raise RecordingUnavailableError


async def _get_running(session: AsyncSession, attempt: Attempt) -> VoiceSession:
    """The session of an attempt that another request started a moment ago."""
    voice = await session.scalar(
        select(VoiceSession).where(
            VoiceSession.attempt_id == attempt.id, VoiceSession.deleted_at.is_(None)
        )
    )
    if voice is None:
        raise VoiceConflictError(VoiceMessage.STARTED_IN_WRITING, "started_in_writing")
    return voice


async def _revive(session: AsyncSession, session_id: str) -> VoiceSession:
    """The team let the candidate go on, so the next agent uses the saved state."""
    voice = await session.get(
        VoiceSession, session_id, with_for_update=True, populate_existing=True
    )
    if voice is None:
        raise NotFoundError
    if voice.status not in RUNNING_STATUSES:
        voice.status = SessionStatus.READY
        voice.end_reason = None
        voice.ended_at = None
        voice.lease_expires_at = None
        voice.evaluation_status = EvaluationStatus.NONE
        voice.mark_updated(None)
        attempt = await session.get(Attempt, voice.attempt_id, with_for_update=True)
        if attempt is not None:
            # Gives back the time that passed while they waited for the team
            now = datetime.now(UTC)
            attempt.deadline_at = now + (attempt.deadline_at - attempt.last_seen_at)
            attempt.last_seen_at = now
            attempt.state = AttemptState.OPEN
            attempt.dropped_at = None
            attempt.mark_updated(None)
    return voice


async def _create_session(
    session: AsyncSession, candidate: VoiceCandidate, attempt: Attempt, times: _Times
) -> VoiceSession:
    session_id = generate_id()
    mode = _get_recording_mode(candidate.invitation, candidate.application)
    plan = await plan_service.build_plan(
        session,
        candidate.application,
        candidate.step,
        PlanRequest(
            interview_id=session_id,
            minutes=times.minutes,
            recording=mode,
            place=candidate.invitation.place,
            questions=[
                OwnQuestion(
                    text=question["text"],
                    skill=question["skill"],
                    asked_by=question["asked_by"],
                    is_practical=question["is_practical"],
                )
                for question in candidate.invitation.questions
            ],
            discussion=_read_discussion(candidate.invitation, candidate.step),
            discussion_seed=candidate.invitation.id,
        ),
    )
    values = plan.model_dump(mode="json")
    voice = VoiceSession(
        id=session_id,
        organisation_id=candidate.application.organisation_id,
        application_id=candidate.application.id,
        attempt_id=attempt.id,
        invitation_id=candidate.invitation.id,
        room=f"interview-{session_id}",
        status=SessionStatus.READY,
        plan=values,
        plan_hash=hashlib.sha256(
            json.dumps(values, sort_keys=True).encode()
        ).hexdigest(),
        contract_version=plan.contract_version,
        recording_mode=mode,
        lease_epoch=0,
        checkpoint_sequence=0,
        evaluation_status=EvaluationStatus.NONE,
    )
    voice.mark_created(None)
    session.add(voice)
    await session.flush()
    await proctoring_service.create_session(
        session, voice, candidate.invitation, candidate.application
    )
    return voice


# During and after the call, for the candidate


def _names(voice: VoiceSession) -> dict[str, str]:
    return {
        **{agent["agent_id"]: agent["display_name"] for agent in voice.plan["agents"]},
        **live_contract.names_in_discussion(voice.plan),
    }


async def _list_turns(session: AsyncSession, attempt_id: str) -> list[InterviewTurn]:
    rows = await session.scalars(
        select(InterviewTurn)
        .where(
            InterviewTurn.attempt_id == attempt_id, InterviewTurn.deleted_at.is_(None)
        )
        .order_by(InterviewTurn.position)
    )
    return list(rows)


async def _list_chat(session: AsyncSession, session_id: str) -> list[ChatRead]:
    rows = await session.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id, ChatMessage.deleted_at.is_(None))
        .order_by(ChatMessage.sent_at, ChatMessage.id)
    )
    return [
        ChatRead(
            id=row.id,
            sender=row.sender,
            name=row.agent_name,
            text=row.body,
            is_code=row.is_code,
            question_id=row.turn_id,
            sent_at=row.sent_at,
        )
        for row in rows
    ]


async def read_state(session: AsyncSession, candidate: VoiceCandidate) -> SessionState:
    """To show the call again after a reload. It has no marks and no expected points."""
    now = datetime.now(UTC)
    latest = await _find_latest_session(session, candidate.application.id)
    if latest is None:
        return SessionState(
            session_id=None,
            status=None,
            end_reason=None,
            is_saved=False,
            questions=[],
            chat=[],
            server_now=now,
        )
    voice, attempt = latest
    names = _names(voice)
    return SessionState(
        session_id=voice.id,
        status=SessionStatus(voice.status),
        end_reason=voice.end_reason,
        is_saved=attempt.state == AttemptState.SUBMITTED,
        questions=[
            CandidateQuestionRead(
                id=turn.id,
                asked_by=names.get(turn.agent_id or "", ""),
                text=turn.body,
                is_answered=turn.answered_at is not None,
            )
            for turn in await _list_turns(session, attempt.id)
        ],
        chat=await _list_chat(session, voice.id),
        server_now=now,
    )


async def _find_last_events(
    session: AsyncSession, session_id: str
) -> dict[str, datetime]:
    """When each kind that can come very often was last saved."""
    rows = await session.execute(
        select(InterviewEvent.category, func.max(InterviewEvent.happened_at))
        .where(
            InterviewEvent.session_id == session_id,
            InterviewEvent.category.in_(REPEATED_EVENTS),
        )
        .group_by(InterviewEvent.category)
    )
    return {row[0]: row[1] for row in rows}


async def save_browser_events(
    session: AsyncSession, candidate: VoiceCandidate, data: BrowserEvents
) -> None:
    """Keep what the page noticed. It never changes the interview or a mark."""
    latest = await _find_latest_session(session, candidate.application.id)
    if latest is None or latest[0].status not in RUNNING_STATUSES:
        return
    voice = latest[0]
    count = await session.scalar(
        select(func.count())
        .select_from(InterviewEvent)
        .where(InterviewEvent.session_id == voice.id)
    )
    if (count or 0) + len(data.events) > MAX_EVENTS_PER_SESSION:
        return
    now = datetime.now(UTC)
    rows = []
    last_at = await _find_last_events(session, voice.id)
    for event in sorted(data.events, key=lambda event: event.at):
        if event.kind in REPEATED_EVENTS:
            last = last_at.get(event.kind)
            if last is not None and event.at - last < REPEAT_AFTER:
                continue
            last_at[event.kind] = event.at
        # Choosing a window to share always leaves the page for a moment
        is_expected = event.is_sharing and event.kind != BrowserEvent.FULLSCREEN_LEFT
        is_integrity = event.kind in INTEGRITY_EVENTS and not is_expected
        rows.append(
            {
                "id": event.id,
                "session_id": voice.id,
                "type": "integrity" if is_integrity else "control",
                "category": event.kind,
                "detail": (
                    f"For {event.seconds} seconds." if event.seconds is not None else ""
                ),
                # A wrong clock on their computer must not move it out of the interview
                "happened_at": min(max(event.at, voice.created_at), now),
            }
        )
    if not rows:
        return
    await session.execute(
        insert(InterviewEvent)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["id"])
    )
    await session.commit()


async def end_by_candidate(session: AsyncSession, candidate: VoiceCandidate) -> None:
    """The candidate leaves for good. The answers so far count. Safe to repeat."""
    latest = await _find_latest_session(session, candidate.application.id)
    if latest is None:
        raise NotFoundError
    voice = await lock_session(session, latest[0].id)
    if voice is None or voice.status not in RUNNING_STATUSES:
        return
    room = voice.room
    await end_session(
        session,
        voice,
        status=SessionStatus.FINISHED,
        end_reason=live_contract.EndReason.CANDIDATE_ENDED,
    )
    await session.commit()
    await close_room(room)


async def close_room(room: str) -> None:
    """LiveKit also closes an empty room by itself, so a failure here is no problem."""
    try:
        await livekit_client.close_room(room)
    except AppError as exc:
        logger.warning("Room not closed: %s", type(exc).__name__)


# Ending. The agent, the candidate and the worker all use this


async def lock_session(session: AsyncSession, session_id: str) -> VoiceSession | None:
    return await session.scalar(
        select(VoiceSession)
        .where(VoiceSession.id == session_id, VoiceSession.deleted_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )


# The candidate cannot help these, so a person decides how it goes on
_NEEDS_TEAM = frozenset(
    {
        live_contract.EndReason.ERROR,
        live_contract.EndReason.CANDIDATE_LEFT,
        live_contract.EndReason.NO_SHOW,
    }
)


async def end_session(
    session: AsyncSession, voice: VoiceSession, *, status: str, end_reason: str
) -> None:
    """End a locked session once. Technical problems never look like a finished one."""
    if voice.status not in RUNNING_STATUSES:
        return
    now = datetime.now(UTC)
    if end_reason in _NEEDS_TEAM and status == SessionStatus.FINISHED:
        status = SessionStatus.FAILED
    voice.status = status
    voice.end_reason = end_reason
    voice.ended_at = now
    voice.lease_expires_at = None
    voice.mark_updated(None)
    await recording_service.request_stop(session, voice.id)
    await proctoring_service.finish(session, voice.id)
    await live_view_service.end_all(session, voice.id)
    # Also after an early end: what was said until then can be enough
    await discussion_score_service.queue_first(session, voice)
    attempt = await session.get(
        Attempt, voice.attempt_id, with_for_update=True, populate_existing=True
    )
    if attempt is None:
        raise NotFoundError
    if status != SessionStatus.FINISHED:
        if attempt.state != AttemptState.SUBMITTED:
            attempt_service.stop_session(attempt)
        return

    await _reconcile_answers(session, voice)
    if attempt.state != AttemptState.SUBMITTED:
        submitted_by = (
            SubmittedBy.TIME
            if end_reason == live_contract.EndReason.TIME_UP
            else SubmittedBy.CANDIDATE
        )
        step = await session.get(CampaignStep, attempt.step_id or "")
        if step is not None:
            await attempt_service.finish_attempt(session, attempt, step, submitted_by)
        else:
            application = await session.get(Application, voice.application_id)
            if application is None:
                raise NotFoundError
            _submit_direct(session, application, attempt, submitted_by)
    if not discussion_score_service.is_own_round(voice):
        # A group discussion has no answers to assess, only its own score
        await queue_evaluation(session, voice, actor_id=None)
        if end_reason == live_contract.EndReason.CANDIDATE_ENDED:
            # A job of its own: an email also locks the application, and that must never
            # happen after the session is locked
            await add_job(
                session,
                kind=END_EMAIL_JOB,
                subject_type=SESSION_SUBJECT,
                subject_id=voice.id,
                organisation_id=voice.organisation_id,
                actor_id=None,
            )


async def stop_unrecorded(session: AsyncSession, session_id: str) -> None:
    """End a live call whose recording never started. Commits.

    The agent notices it at its next heartbeat. The attempt stays open, so joining again
    goes on with it, sends a new agent and tries to record again. It uses no credit.
    """
    voice = await lock_session(session, session_id)
    if (
        voice is None
        or voice.status != SessionStatus.LIVE
        # Only a call that began before every interview was recorded
        or voice.recording_mode == RecordingMode.OFF
        or await recording_service.has_recorded(session, session_id)
    ):
        await session.commit()
        return
    tries = await recording_service.count_failed_starts(session, session_id)
    room = voice.room
    if tries and tries % RECORDING_TRIES == 0:
        await end_session(
            session, voice, status=SessionStatus.FAILED, end_reason=RECORDING_FAILED
        )
    else:
        voice.status = SessionStatus.FAILED
        voice.end_reason = RECORDING_FAILED
        voice.ended_at = datetime.now(UTC)
        voice.lease_expires_at = None
        await recording_service.request_stop(session, voice.id)
        await proctoring_service.finish(session, voice.id)
        await live_view_service.end_all(session, voice.id)
    # What the old agent still sends must not change the next call
    voice.lease_epoch += 1
    voice.mark_updated(None)
    logger.error(
        "Interview stopped: the recording did not start", extra={"tries": tries}
    )
    await session.commit()
    await close_room(room)


def _submit_direct(
    session: AsyncSession,
    application: Application,
    attempt: Attempt,
    submitted_by: SubmittedBy,
) -> None:
    """Without a campaign there are no weights, so no marks: only the assessment."""
    attempt.state = AttemptState.SUBMITTED
    attempt.submitted_at = datetime.now(UTC)
    attempt.submitted_by = submitted_by
    attempt.mark_updated(None)
    record_event(
        session,
        action=STEP_SUBMITTED_ACTION,
        entity_type="application",
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_label=(
            CANDIDATE_ACTOR if submitted_by == SubmittedBy.CANDIDATE else SYSTEM_ACTOR
        ),
        after={"attempt_id": attempt.id, "submitted_by": submitted_by},
    )


async def _reconcile_answers(session: AsyncSession, voice: VoiceSession) -> None:
    """Fill an answer that was lost from the transcript, then close open questions."""
    await session.flush()
    said: dict[str, list[str]] = {}
    lines = await session.scalars(
        select(TranscriptLine)
        .where(
            TranscriptLine.session_id == voice.id,
            TranscriptLine.speaker == "candidate",
            TranscriptLine.turn_id.is_not(None),
            TranscriptLine.deleted_at.is_(None),
        )
        .order_by(TranscriptLine.started_at)
    )
    for line in lines:
        said.setdefault(line.turn_id or "", []).append(line.body)
    now = datetime.now(UTC)
    for turn in await _list_turns(session, voice.attempt_id):
        if turn.answered_at is not None or turn.status == "unanswered":
            continue
        turn.answer = " ".join(said.get(turn.id, []))
        turn.answered_at = now
        turn.status = "answered" if turn.answer else "unanswered"
        turn.mark_updated(None)
    await session.flush()


async def queue_evaluation(
    session: AsyncSession, voice: VoiceSession, *, actor_id: str | None
) -> None:
    voice.evaluation_status = EvaluationStatus.PROCESSING
    voice.mark_updated(actor_id)
    await add_job(
        session,
        kind=EVALUATE_JOB,
        subject_type=SESSION_SUBJECT,
        subject_id=voice.id,
        organisation_id=voice.organisation_id,
        actor_id=actor_id,
    )


# Results, for the hiring team


async def _get_session(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    *,
    for_update: bool = False,
) -> VoiceSession:
    query = select(VoiceSession).where(
        VoiceSession.id == session_id,
        VoiceSession.organisation_id == context.organisation_id,
        VoiceSession.deleted_at.is_(None),
    )
    if for_update:
        query = query.with_for_update()
    voice = await session.scalar(query)
    if voice is None:
        raise NotFoundError
    # Also checks that the candidate is assigned to this person
    await candidate_service.get_application(session, context, voice.application_id)
    return voice


async def list_sessions(
    session: AsyncSession, context: AuthContext, application_id: str
) -> SessionList:
    await candidate_service.get_application(session, context, application_id)
    rows = await session.scalars(
        select(VoiceSession)
        .where(
            VoiceSession.application_id == application_id,
            VoiceSession.organisation_id == context.organisation_id,
            VoiceSession.deleted_at.is_(None),
        )
        .order_by(VoiceSession.created_at)
    )
    return SessionList(items=[SessionRead.model_validate(row) for row in rows])


def _count_discussion_lines(
    voice: VoiceSession, lines: Sequence[TranscriptLine]
) -> int:
    """How many lines at the start belong to the group discussion."""
    if not live_contract.names_in_discussion(voice.plan):
        return 0
    interviewers = {agent["agent_id"] for agent in voice.plan["agents"]}
    # An interviewer always speaks first in the interview
    return next(
        (n for n, line in enumerate(lines) if line.speaker_id in interviewers),
        len(lines),
    )


async def _list_lines(
    session: AsyncSession, session_id: str
) -> Sequence[TranscriptLine]:
    rows = await session.scalars(
        select(TranscriptLine)
        .where(
            TranscriptLine.session_id == session_id,
            TranscriptLine.deleted_at.is_(None),
        )
        .order_by(TranscriptLine.started_at, TranscriptLine.seq)
    )
    return rows.all()


async def read_transcript(
    session: AsyncSession, context: AuthContext, session_id: str
) -> TranscriptRead:
    voice = await _get_session(session, context, session_id)
    names = _names(voice)
    lines = await _list_lines(session, voice.id)
    parts = (await recording_service.list_parts(session, voice.id)).playable
    in_discussion = _count_discussion_lines(voice, lines)
    result = TranscriptRead(
        session=SessionRead.model_validate(voice),
        questions=[
            QuestionRead(
                id=turn.id,
                position=turn.position,
                parent_id=turn.parent_id,
                asked_by=names.get(turn.agent_id or "", ""),
                origin=turn.origin,
                skill=turn.skill_name,
                text=turn.body,
                answer=turn.answer,
                status=turn.status,
                asked_at=turn.asked_at,
                answered_at=turn.answered_at,
            )
            for turn in await _list_turns(session, voice.attempt_id)
        ],
        lines=[
            TranscriptLineRead(
                id=line.id,
                speaker=line.speaker,
                name=line.agent_name,
                part="discussion" if number < in_discussion else "interview",
                speaker_id=line.speaker_id,
                text=line.body,
                was_interrupted=line.was_interrupted,
                interrupted_by=(
                    names.get(line.interrupted_by, "") if line.interrupted_by else None
                ),
                started_at=line.started_at,
                ended_at=line.ended_at,
                round_id=line.round_id,
                phase=line.phase,
                is_fixed_line=line.is_fixed_line,
                moment=_find_moment(parts, line.started_at),
            )
            for number, line in enumerate(lines)
        ],
        chat=await _list_chat(session, voice.id),
        discussion=(
            DiscussionResult(
                **voice.discussion_summary,
                is_scored=await discussion_score_service.is_scored(session, voice.id),
            )
            if voice.discussion_summary
            else None
        ),
    )
    record_event(
        session,
        action=AuditAction.TRANSCRIPT_OPENED,
        entity_type="application",
        entity_id=voice.application_id,
        organisation_id=voice.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"session_id": voice.id},
    )
    await session.commit()
    return result


def _find_moment(
    parts: Sequence[InterviewRecording], at: datetime
) -> RecordedMoment | None:
    moment = recording_utils.find_moment(parts, at)
    return RecordedMoment(**asdict(moment)) if moment is not None else None


async def export_transcript(
    session: AsyncSession, context: AuthContext, session_id: str, format: ExportFormat
) -> TranscriptExport:
    voice = await _get_session(session, context, session_id)
    transcript = await _build_export(session, voice)
    record_event(
        session,
        action=AuditAction.TRANSCRIPT_EXPORTED,
        entity_type="application",
        entity_id=voice.application_id,
        organisation_id=voice.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"session_id": voice.id, "format": format},
    )
    await session.commit()
    # Without the name of the candidate, because file names end up in many places
    name = f"interview-transcript-{session_id[:8]}"
    if format is ExportFormat.JSON:
        return TranscriptExport(
            filename=f"{name}.json",
            mime_type="application/json",
            content=transcript.model_dump_json(indent=2),
        )
    return TranscriptExport(
        filename=f"{name}.txt",
        mime_type="text/plain",
        content=write_transcript(transcript),
    )


async def _build_export(
    session: AsyncSession, voice: VoiceSession
) -> ExportedTranscript:
    """Words, typed messages and events in one list, on one clock."""
    discussion = discussion_score_service.find_round(voice)
    moderator_id = ((discussion or {}).get("moderator") or {}).get("participant_id")
    interviewers = {agent["agent_id"] for agent in voice.plan["agents"]}
    candidate = (voice.plan.get("candidate") or {}).get("first_name") or "Candidate"
    names = {**_names(voice), "candidate": candidate}
    lines = await _list_lines(session, voice.id)
    parts = (await recording_service.list_parts(session, voice.id)).playable
    chat = await _list_chat(session, voice.id)
    events = await session.scalars(
        select(InterviewEvent)
        .where(
            InterviewEvent.session_id == voice.id,
            InterviewEvent.type.in_(["discussion", "control", "system"]),
            InterviewEvent.deleted_at.is_(None),
        )
        .order_by(InterviewEvent.happened_at)
    )
    begins = [parts[0].started_at if parts else None, voice.started_at]
    begins += [line.started_at for line in lines[:1]]
    start = next((moment for moment in begins if moment is not None), None)

    def entry(at: datetime, **values: Any) -> ExportedEntry:
        moment = recording_utils.find_moment(parts, at)
        return ExportedEntry(
            at=at,
            clock=format_clock((at - (start or at)).total_seconds()),
            recording_id=moment.recording_id if moment else None,
            offset_ms=moment.offset_ms if moment else None,
            **values,
        )

    def role(speaker: str, speaker_id: str | None) -> str:
        if speaker == "candidate":
            return "candidate"
        if speaker_id is None or speaker_id in interviewers:
            return "interviewer"
        return "moderator" if speaker_id == moderator_id else "participant"

    entries = [
        entry(
            line.started_at,
            type="line",
            phase=line.phase,
            role=role(line.speaker, line.speaker_id),
            name=candidate if line.speaker == "candidate" else line.agent_name,
            text=line.body,
            was_interrupted=line.was_interrupted,
            interrupted_by=names.get(line.interrupted_by or ""),
        )
        for line in lines
    ]
    entries += [
        entry(
            message.sent_at,
            type="message",
            role=role(message.sender, None),
            name=candidate if message.sender == "candidate" else message.name,
            text=message.text,
        )
        for message in chat
    ]
    entries += [
        entry(event.happened_at, type="event", text=text)
        for event in events
        if (text := describe_event(event.category, event.detail, names)) is not None
    ]
    entries.sort(key=lambda one: one.at)
    return ExportedTranscript(
        session_id=voice.id,
        started_at=voice.started_at,
        ended_at=voice.ended_at,
        discussion_topic=discussion["topic"] if discussion else None,
        entries=entries,
    )


async def list_events(
    session: AsyncSession, context: AuthContext, session_id: str
) -> EventList:
    voice = await _get_session(session, context, session_id)
    rows = await session.scalars(
        select(InterviewEvent)
        .where(
            InterviewEvent.session_id == voice.id, InterviewEvent.deleted_at.is_(None)
        )
        .order_by(InterviewEvent.happened_at, InterviewEvent.id)
    )
    return EventList(items=[EventRead.model_validate(row) for row in rows])


async def review_event(
    session: AsyncSession,
    context: AuthContext,
    session_id: str,
    event_id: str,
    data: EventReview,
) -> EventRead:
    """Keep what a person concluded. It changes no mark and no stage."""
    voice = await _get_session(session, context, session_id)
    event = await session.scalar(
        select(InterviewEvent)
        .where(
            InterviewEvent.id == event_id,
            InterviewEvent.session_id == voice.id,
            InterviewEvent.type == "integrity",
            InterviewEvent.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if event is None:
        raise NotFoundError
    event.review = data.review
    event.review_note = data.note or None
    event.reviewed_by = context.user.id
    event.reviewed_at = datetime.now(UTC)
    event.mark_updated(context.user.id)
    record_event(
        session,
        action=AuditAction.EVENT_REVIEWED,
        entity_type="application",
        entity_id=voice.application_id,
        organisation_id=voice.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"event_id": event.id, "review": data.review},
    )
    await session.commit()
    return EventRead.model_validate(event)


async def read_evaluation(
    session: AsyncSession, context: AuthContext, session_id: str
) -> EvaluationResult:
    voice = await _get_session(session, context, session_id)
    application = await candidate_service.get_application(
        session, context, voice.application_id
    )
    if not await report_service.can_see_marks(session, context, application):
        # They rate first, so the AI does not influence them
        return EvaluationResult(
            status=EvaluationStatus(voice.evaluation_status),
            evaluation=None,
            marks_hidden=True,
        )
    evaluation = None
    if voice.evaluation_status == EvaluationStatus.READY:
        evaluation = await session.scalar(
            select(InterviewEvaluation).where(
                InterviewEvaluation.session_id == voice.id,
                InterviewEvaluation.deleted_at.is_(None),
            )
        )
    return EvaluationResult(
        status=EvaluationStatus(voice.evaluation_status),
        evaluation=EvaluationRead.model_validate(evaluation) if evaluation else None,
    )


async def request_evaluation(
    session: AsyncSession, context: AuthContext, session_id: str
) -> EvaluationResult:
    """Assess again, or assess the answers of an interview that broke off."""
    voice = await _get_session(session, context, session_id, for_update=True)
    if voice.status in RUNNING_STATUSES:
        raise VoiceConflictError(VoiceMessage.NOT_ENDED, "not_ended")
    if discussion_score_service.is_own_round(voice):
        raise VoiceConflictError(VoiceMessage.NO_ANSWERS, "no_answers")
    await queue_evaluation(session, voice, actor_id=context.user.id)
    await session.commit()
    return EvaluationResult(status=EvaluationStatus.PROCESSING, evaluation=None)


async def list_errors(session: AsyncSession, session_id: str) -> ErrorList:
    """Only for platform admins. The rows hold no words of the candidate."""
    rows = await session.scalars(
        select(InterviewError)
        .where(
            InterviewError.session_id == session_id, InterviewError.deleted_at.is_(None)
        )
        .order_by(InterviewError.happened_at)
        .limit(500)
    )
    return ErrorList(items=[ErrorRead.model_validate(row) for row in rows])


async def set_evaluation_failed(session: AsyncSession, session_id: str) -> None:
    await session.execute(
        update(VoiceSession)
        .where(
            VoiceSession.id == session_id,
            VoiceSession.evaluation_status == EvaluationStatus.PROCESSING,
        )
        .values(evaluation_status=EvaluationStatus.FAILED, updated_by=None)
        .execution_options(synchronize_session=False)
    )
    await session.commit()
