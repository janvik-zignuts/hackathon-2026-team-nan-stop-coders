import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import ColumnElement, and_, func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.constants import (
    EXTRA_TIME_FACTOR,
    LATE_ANSWER_ALLOWANCE,
    RECONNECT_LIMIT,
    AttemptMode,
    AttemptState,
    SubmittedBy,
)
from src.attempts.models import (
    Attempt,
    AttemptWarning,
    Mark,
    SecondTry,
    TestAnswer,
)
from src.audit import service as audit_service
from src.audit.models import AuditEvent
from src.auth.service import AuthContext
from src.auth.utils import hash_token
from src.campaigns import service as campaign_service
from src.campaigns.constants import (
    CALL_KINDS,
    Availability,
    CampaignStatus,
    StepKind,
)
from src.campaigns.models import Campaign, CampaignRule, CampaignStep
from src.campaigns.schemas import Notice
from src.campaigns.utils import accepts_applications, build_data_notice, today_in
from src.candidate_portal.constants import (
    APPROVED_SETTINGS,
    CALL_CODES,
    CAN_START_CODES,
    CANDIDATE_ACTOR,
    DEFAULT_REPLIES,
    HELP_STATUS_AFTER,
    LEFT_OUT_REASON,
    MAX_WAITING_HELP_REQUESTS,
    NEXT_STEPS,
    OPEN_CODES,
    REMOVED,
    REMOVED_EMAIL,
    RUNNING_CODES,
    STOPPED_CODES,
    ApplyStatus,
    AuditAction,
    DeletionStatus,
    FormField,
    HelpAction,
    HelpStatus,
    HelpType,
    NextStepCode,
    PortalMessage,
    ProgressState,
)
from src.candidate_portal.dependencies import CandidateContext
from src.candidate_portal.exceptions import (
    DataDeletedError,
    HelpAlreadyAnsweredError,
    InvalidFieldsError,
    LinkNotValidError,
    NewTimeNotPossibleError,
    NotAcceptingError,
    TooManyHelpRequestsError,
)
from src.candidate_portal.models import CandidateLink, DeletionRequest, HelpRequest
from src.candidate_portal.schemas import (
    ApplicationForm,
    ApplyResult,
    CandidatePage,
    DeletionRequestRead,
    DeletionResult,
    HelpReply,
    HelpRequestCreate,
    LinkRequest,
    NextStep,
    OwnHelpRequest,
    ProgressStep,
    PublicCampaign,
    PublicCampaignDetails,
    PublicJob,
    PublicStep,
)
from src.candidates import constants as candidate_constants
from src.candidates import service as candidate_service
from src.candidates.constants import (
    MAX_RESUME_SIZE,
    CandidateSource,
    Stage,
)
from src.candidates.exceptions import ResumeNotSupportedError, ResumeTooLargeError
from src.candidates.models import Application, Candidate, Resume
from src.candidates.schemas import ApplicantDetails
from src.code_runs.models import CodeRun
from src.direct_candidates.models import ApplicationProfile, ResumeReading
from src.exceptions import (
    AppError,
    ExternalServiceError,
    NotFoundError,
    UnauthorizedError,
)
from src.files.models import FileAsset
from src.files.utils import detect_extension
from src.gd_evaluations.models import (
    CompetencyScore,
    DiscussionEvaluation,
    DiscussionMetric,
)
from src.interviews import service as interview_service
from src.interviews.constants import (
    TurnKind,
)
from src.interviews.models import CandidateQuestion, InterviewTurn, InterviewWindow
from src.interviews.utils import window_state
from src.jobs import service as campaign_job_service
from src.jobs.models import Job
from src.jobs.service import LinkedJob
from src.livekit import client as livekit_client
from src.messages import service as message_service
from src.messages.constants import MessageStatus, MessageTemplate
from src.messages.models import Message
from src.messages.utils import first_name, format_day
from src.models import AuditedBase, generate_id
from src.organisations.constants import OrganisationStatus
from src.organisations.models import Organisation, OrganisationSettings
from src.pagination import PaginatedData, PaginationParams
from src.proctoring.models import ProctoringEvent, ProctoringSession
from src.projects.models import ProjectRun
from src.recordings import service as recording_service
from src.recordings.models import InterviewRecording
from src.reports.models import Recommendation
from src.reviews.models import Decision, Rating, StepLeftOut, TeamNote
from src.rounds.utils import choose_interview_step
from src.storage import client as storage_client
from src.storage.exceptions import StorageError
from src.voice_interviews.constants import (
    REMOVED_REASON,
    RUNNING_STATUSES,
    EvaluationStatus,
    SessionStatus,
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
from src.work_tasks import service as work_task_service
from src.work_tasks.models import WorkFile, WorkSubmission

logger = logging.getLogger(__name__)

NOT_ACCEPTING_MESSAGES = {
    Availability.NOT_OPEN: PortalMessage.NOT_OPEN,
    Availability.PAUSED: PortalMessage.PAUSED,
    Availability.CLOSED: PortalMessage.CLOSED,
}


@dataclass
class PublicCampaignContext:
    campaign: Campaign
    organisation: Organisation
    settings: OrganisationSettings | None
    state: Availability


@dataclass
class CandidateFacts:
    """What the candidate's page depends on."""

    steps: list[CampaignStep]
    # The newest try of each step
    attempts: dict[str, Attempt] = field(default_factory=dict)
    second_tries: set[str] = field(default_factory=set)
    window: InterviewWindow | None = None
    # Attempts that are done in a call with the AI interviewers
    calls: set[str] = field(default_factory=set)
    # Newest first
    help_requests: Sequence[HelpRequest] = ()


# The public apply page


async def _find_public_campaign(
    session: AsyncSession, slug: str
) -> PublicCampaignContext:
    row = (
        await session.execute(
            select(Campaign, Organisation, OrganisationSettings)
            .join(Organisation, Organisation.id == Campaign.organisation_id)
            .outerjoin(
                OrganisationSettings,
                and_(
                    OrganisationSettings.organisation_id == Organisation.id,
                    OrganisationSettings.deleted_at.is_(None),
                ),
            )
            .where(
                Campaign.public_slug == slug,
                Campaign.status != CampaignStatus.DRAFT,
                Campaign.deleted_at.is_(None),
                Organisation.status == OrganisationStatus.ACTIVE,
                Organisation.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError
    campaign, organisation, settings = row
    state = Availability(accepts_applications(campaign, today_in(_time_zone(settings))))
    if state == Availability.OPEN and not campaign.registration_enabled:
        state = Availability.CLOSED
    return PublicCampaignContext(
        campaign=campaign,
        organisation=organisation,
        settings=settings,
        state=state,
    )


def _time_zone(settings: OrganisationSettings | None) -> str:
    return settings.timezone if settings else "Asia/Kolkata"


def _list_form_fields(rule: CampaignRule | None) -> list[FormField]:
    """The extra fields to ask for: only what a rule needs."""
    if rule is None:
        return []
    needed = {
        FormField.DEGREE: bool(rule.degrees),
        FormField.GRADUATION_YEAR: rule.year_from is not None
        or rule.year_to is not None,
        FormField.MARKS_PERCENT: rule.min_marks is not None,
        FormField.EXPERIENCE_YEARS: rule.min_experience is not None,
        FormField.LOCATION: bool(rule.locations),
    }
    return [form_field for form_field, is_needed in needed.items() if is_needed]


def _build_notice(
    organisation: Organisation,
    settings: OrganisationSettings | None,
    steps: Sequence[CampaignStep],
) -> Notice:
    return build_data_notice(
        organisation_name=organisation.name,
        retention_days=settings.retention_days if settings else None,
        has_interview=any(step.kind in CALL_KINDS for step in steps),
    )


def _read_public_job(
    found: PublicCampaignContext, linked: LinkedJob, steps: Sequence[CampaignStep]
) -> PublicJob:
    return PublicJob(
        **campaign_job_service.read_details(linked).model_dump(),
        steps=[
            PublicStep(kind=StepKind(step.kind), name=step.name, minutes=step.minutes)
            for step in steps
        ],
        has_interview=any(step.kind in CALL_KINDS for step in steps),
        data_notice=_build_notice(found.organisation, found.settings, steps),
    )


async def get_public_campaign(session: AsyncSession, slug: str) -> PublicCampaign:
    found = await _find_public_campaign(session, slug)
    campaign = found.campaign
    details = None
    if found.state == Availability.OPEN:
        rule = await campaign_service.get_rule(session, campaign.id)
        steps = campaign_service.group_by_job(
            await campaign_service.list_campaign_steps(session, [campaign.id])
        )
        jobs = await campaign_job_service.list_jobs_of(session, campaign.id)
        details = PublicCampaignDetails(
            description=campaign.description,
            jobs=[
                _read_public_job(found, linked, steps.get(linked.link.id, []))
                for linked in jobs
                if linked.is_active
            ],
            fields=_list_form_fields(rule),
        )
    return PublicCampaign(
        state=found.state,
        name=campaign.name,
        organisation_name=found.organisation.name,
        opens_on=campaign.opens_on,
        closes_on=campaign.closes_on,
        time_zone=_time_zone(found.settings),
        details=details,
    )


def _read_details(form: ApplicationForm, fields: list[FormField]) -> ApplicantDetails:
    """Check the fields that this campaign shows. The others are not saved."""
    given = form.model_dump()
    problems: dict[str, str] = {
        form_field.value: PortalMessage.FIELD_REQUIRED
        for form_field in fields
        if given[form_field] in (None, "")
    }
    if not form.accept_notice:
        problems["accept_notice"] = PortalMessage.ACCEPT_NOTICE
    if problems:
        raise InvalidFieldsError(problems)
    shown = {"name", "phone", *fields}
    return ApplicantDetails.model_validate(
        {name: value for name, value in given.items() if name in shown}
    )


async def apply(
    session: AsyncSession,
    slug: str,
    form: ApplicationForm,
    resume: tuple[str, bytes] | None,
) -> tuple[ApplyResult, str | None]:
    """Save one application. The second value is its ID, only for a new person.

    `resume` is the file name and content. An email that already applied never opens
    that person's page: the link goes to the address on file.
    """
    found = await _find_public_campaign(session, slug)
    if found.state != Availability.OPEN:
        raise NotAcceptingError(
            NOT_ACCEPTING_MESSAGES[found.state], data={"state": found.state}
        )
    rule = await campaign_service.get_rule(session, found.campaign.id)
    details = _read_details(form, _list_form_fields(rule))
    if resume is not None:
        # Before anything is saved, so the person can choose another file
        filename, content = resume
        if len(content) > MAX_RESUME_SIZE:
            raise ResumeTooLargeError
        if detect_extension(filename, content) is None:
            raise ResumeNotSupportedError

    application, is_new = await candidate_service.add_application(
        session,
        campaign=found.campaign,
        job_id=form.job_id,
        email=form.email,
        details=details,
        source=CandidateSource.PUBLIC_LINK,
        data_notice_accepted=True,
        actor_id=None,
    )
    if not is_new:
        # Their application in this campaign, or one in progress elsewhere. The answer
        # is the same either way, so nobody learns where this email applied. Someone who
        # still waits for the job's setup has no candidate page yet, so gets no link
        if application.campaign_id is not None:
            await _queue_new_link(session, application)
        await session.commit()
        return ApplyResult(status=ApplyStatus.CHECK_EMAIL, resume_saved=None), None

    application_id = application.id
    await message_service.queue_message(
        session,
        application=application,
        template=MessageTemplate.APPLICATION_RECEIVED,
        dedupe_key=f"application_received:{application_id}",
        actor_id=None,
    )
    _record_candidate_event(session, application, AuditAction.APPLICATION_CREATED)
    await session.commit()

    resume_saved = None
    if resume is not None:
        filename, content = resume
        try:
            await candidate_service.attach_resume(
                session, application, filename=filename, content=content, actor_id=None
            )
            resume_saved = True
        except (ExternalServiceError, SQLAlchemyError) as exc:
            # The application is saved, so the person must not have to apply again
            logger.warning("A resume was not saved: %s", type(exc).__name__)
            await session.rollback()
            resume_saved = False
    return (
        ApplyResult(status=ApplyStatus.CREATED, resume_saved=resume_saved),
        application_id,
    )


async def _queue_new_link(session: AsyncSession, application: Application) -> None:
    # The minute in the key stops someone from filling another person's mailbox
    minute = datetime.now(UTC).strftime("%Y%m%d%H%M")
    await message_service.queue_message(
        session,
        application=application,
        template=MessageTemplate.NEW_LINK,
        dedupe_key=f"new_link:{application.id}:{minute}",
        actor_id=None,
    )


async def request_link(session: AsyncSession, data: LinkRequest) -> None:
    """Send a new personal link. The caller never learns whether the email applied."""
    # One for each job, because every application has its own page
    applications = await session.scalars(
        select(Application)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(Campaign, Campaign.id == Application.campaign_id)
        .join(Organisation, Organisation.id == Application.organisation_id)
        .where(
            Campaign.public_slug == data.slug,
            Campaign.deleted_at.is_(None),
            func.lower(Candidate.email) == data.email,
            Candidate.deleted_at.is_(None),
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
            Organisation.status == OrganisationStatus.ACTIVE,
            Organisation.deleted_at.is_(None),
        )
    )
    for application in applications.all():
        await _queue_new_link(session, application)
    await session.commit()


# The candidate's own page


async def open_session(session: AsyncSession, token: str) -> str:
    """Return the application that a personal link belongs to."""
    application_id = await session.scalar(
        select(Application.id)
        .join(CandidateLink, CandidateLink.application_id == Application.id)
        .join(Campaign, Campaign.id == Application.campaign_id)
        .join(Organisation, Organisation.id == Application.organisation_id)
        .where(
            CandidateLink.token_hash == hash_token(token),
            CandidateLink.expires_at > datetime.now(UTC),
            CandidateLink.revoked_at.is_(None),
            CandidateLink.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
            Application.deleted_at.is_(None),
            Campaign.deleted_at.is_(None),
            Organisation.status == OrganisationStatus.ACTIVE,
            Organisation.deleted_at.is_(None),
        )
    )
    if application_id is None:
        raise LinkNotValidError
    return application_id


async def _load_facts(
    session: AsyncSession, application: Application
) -> CandidateFacts:
    left_out = set(
        await session.scalars(
            select(StepLeftOut.step_id).where(
                StepLeftOut.application_id == application.id,
                StepLeftOut.deleted_at.is_(None),
            )
        )
    )
    steps = await campaign_service.list_job_steps(session, application.campaign_job_id)
    attempts = await session.scalars(
        select(Attempt)
        .where(Attempt.application_id == application.id, Attempt.deleted_at.is_(None))
        .order_by(Attempt.number)
    )
    second_tries = await session.scalars(
        select(SecondTry.step_id).where(
            SecondTry.application_id == application.id,
            SecondTry.used_at.is_(None),
            SecondTry.deleted_at.is_(None),
        )
    )
    window = await session.scalar(
        select(InterviewWindow).where(
            InterviewWindow.application_id == application.id,
            InterviewWindow.deleted_at.is_(None),
        )
    )
    calls = await session.scalars(
        select(VoiceSession.attempt_id).where(
            VoiceSession.application_id == application.id,
            VoiceSession.deleted_at.is_(None),
        )
    )
    help_requests = await session.scalars(
        select(HelpRequest)
        .where(
            HelpRequest.application_id == application.id,
            HelpRequest.deleted_at.is_(None),
        )
        .order_by(HelpRequest.created_at.desc())
    )
    return CandidateFacts(
        steps=[step for step in steps if step.id not in left_out],
        # A later number replaces an earlier one
        attempts={attempt.step_id: attempt for attempt in attempts},
        second_tries=set(second_tries),
        window=window,
        calls=set(calls),
        help_requests=list(help_requests),
    )


def _is_finished(facts: CandidateFacts, step: CampaignStep) -> bool:
    attempt = facts.attempts.get(step.id)
    return (
        attempt is not None
        and attempt.state == AttemptState.SUBMITTED
        and step.id not in facts.second_tries
    )


def _is_unfinished(facts: CandidateFacts, step: CampaignStep) -> bool:
    """Started and not finished, so another time to start would not help."""
    attempt = facts.attempts.get(step.id)
    return attempt is not None and attempt.state != AttemptState.SUBMITTED


def _find_running(
    facts: CandidateFacts, now: datetime
) -> tuple[CampaignStep, Attempt] | None:
    """A started attempt that the candidate has not finished."""
    for step in facts.steps:
        attempt = facts.attempts.get(step.id)
        if attempt is None or attempt.state == AttemptState.SUBMITTED:
            continue
        # The worker submits it within a minute, so there is nothing left to do
        if (
            step.kind not in CALL_KINDS
            and now > attempt.deadline_at + LATE_ANSWER_ALLOWANCE
        ):
            continue
        return step, attempt
    return None


def _find_open_step(
    application: Application, facts: CandidateFacts
) -> CampaignStep | None:
    """The step this candidate still has to start, whatever its time says."""
    for step in facts.steps:
        attempt = facts.attempts.get(step.id)
        if step.id in facts.second_tries and (
            attempt is None or attempt.state == AttemptState.SUBMITTED
        ):
            return step
    for step in facts.steps:
        if step.id == application.current_step_id and step.id not in facts.attempts:
            return step
    return None


def _find_running_mode(facts: CandidateFacts, attempt: Attempt) -> AttemptMode:
    """An interview goes on where it began. `mode` can also mean dictated answers."""
    return AttemptMode.VOICE if attempt.id in facts.calls else AttemptMode.TEXT


def _build_next_step(
    code: NextStepCode,
    *,
    step: CampaignStep | None = None,
    attempt: Attempt | None = None,
    window: InterviewWindow | None = None,
    interview_mode: AttemptMode | None = None,
    meeting_url: str | None = None,
) -> NextStep:
    heading, text, button = NEXT_STEPS[code]
    if window is not None:
        heading = heading.format(date=format_day(window.starts_at, window.time_zone))
    return NextStep(
        code=code,
        heading=heading,
        text=text,
        button=button,
        step_id=step.id if step else None,
        attempt_id=attempt.id if attempt else None,
        opens_at=window.starts_at if window else None,
        closes_at=window.ends_at if window else None,
        time_zone=window.time_zone if window else None,
        interview_mode=interview_mode,
        meeting_url=meeting_url,
        can_ask_for_time=window is not None,
        time_requested=window is not None and window.new_time_request is not None,
    )


def _find_next_step(
    application: Application,
    campaign: Campaign,
    facts: CandidateFacts,
    now: datetime,
) -> NextStep:
    """The one thing to do now. The first match decides, so the order matters."""
    if application.stage == Stage.SELECTED:
        return _build_next_step(NextStepCode.SELECTED)
    if application.stage == Stage.REJECTED:
        return _build_next_step(NextStepCode.REJECTED)

    # A started step can be finished, also when the campaign is paused or closed
    running = _find_running(facts, now)
    if running is not None:
        step, attempt = running
        if step.kind in CALL_KINDS and (
            attempt.state == AttemptState.NEEDS_TEAM
            or now - attempt.last_seen_at > RECONNECT_LIMIT
        ):
            return _build_next_step(STOPPED_CODES[StepKind(step.kind)], step=step)
        return _build_next_step(
            RUNNING_CODES[StepKind(step.kind)],
            step=step,
            attempt=attempt,
            interview_mode=(
                _find_running_mode(facts, attempt) if step.kind in CALL_KINDS else None
            ),
        )

    open_step = None if application.on_hold else _find_open_step(application, facts)
    arranged = next(
        (
            request
            for request in facts.help_requests
            if request.status == HelpStatus.ARRANGED
        ),
        None,
    )
    # A test that is still open comes before the meeting
    if arranged is not None and open_step is None:
        return _build_next_step(
            NextStepCode.HUMAN_INTERVIEW, meeting_url=arranged.meeting_url
        )
    if application.on_hold:
        return _build_next_step(NextStepCode.NOTHING_TO_DO)
    if open_step is None:
        return _build_next_step(
            NextStepCode.APPLICATION_RECEIVED
            if application.stage == Stage.APPLIED
            else NextStepCode.NOTHING_TO_DO
        )
    if campaign.status == CampaignStatus.PAUSED:
        return _build_next_step(NextStepCode.CAMPAIGN_PAUSED)
    if campaign.status == CampaignStatus.CLOSED:
        return _build_next_step(NextStepCode.CAMPAIGN_CLOSED)
    if open_step.kind not in CALL_KINDS:
        return _build_next_step(OPEN_CODES[StepKind(open_step.kind)], step=open_step)
    if facts.window is None or facts.window.step_id not in (None, open_step.id):
        # The team has not chosen a time yet
        return _build_next_step(NextStepCode.NOTHING_TO_DO)
    if open_step.kind == StepKind.GROUP_DISCUSSION and application.text_only:
        # It has no written form, so the team has to leave it out
        return _build_next_step(NextStepCode.NOTHING_TO_DO)
    return _build_next_step(
        CALL_CODES[StepKind(open_step.kind)][window_state(facts.window, now)],
        step=open_step,
        window=facts.window,
        interview_mode=(
            AttemptMode.TEXT if application.text_only else AttemptMode.VOICE
        ),
    )


def _find_progress(
    facts: CandidateFacts, step: CampaignStep, next_step: NextStep
) -> ProgressState:
    attempt = facts.attempts.get(step.id)
    if _is_finished(facts, step):
        return ProgressState.DONE
    if attempt is not None and attempt.state != AttemptState.SUBMITTED:
        return ProgressState.IN_PROGRESS
    if next_step.step_id == step.id and next_step.code in CAN_START_CODES:
        return ProgressState.OPEN
    return ProgressState.WAITING


async def get_page(session: AsyncSession, candidate: CandidateContext) -> CandidatePage:
    application = candidate.application
    facts = await _load_facts(session, application)
    next_step = _find_next_step(
        application, candidate.campaign, facts, datetime.now(UTC)
    )
    must_accept = application.data_notice_accepted_at is None
    data_notice = None
    if must_accept:
        settings = await session.scalar(
            select(OrganisationSettings).where(
                OrganisationSettings.organisation_id == candidate.organisation.id,
                OrganisationSettings.deleted_at.is_(None),
            )
        )
        data_notice = _build_notice(candidate.organisation, settings, facts.steps)
    waiting = next(
        (
            request
            for request in facts.help_requests
            if request.status == HelpStatus.WAITING
        ),
        None,
    )
    factor = EXTRA_TIME_FACTOR if application.extra_time else 1
    job = await session.get_one(Job, application.job_id)
    return CandidatePage(
        organisation_name=candidate.organisation.name,
        job_name=job.title,
        campaign_name=candidate.campaign.name,
        first_name=first_name(application.name),
        must_accept_data_notice=must_accept,
        data_notice=data_notice,
        next_step=next_step,
        progress=[
            ProgressStep(
                step_id=step.id,
                kind=StepKind(step.kind),
                name=step.name,
                minutes=math.ceil(step.minutes * factor),
                state=_find_progress(facts, step, next_step),
            )
            for step in facts.steps
        ],
        help_request=OwnHelpRequest.model_validate(waiting) if waiting else None,
        deletion_requested=await _find_open_deletion(session, application.id)
        is not None,
    )


async def _lock_own_application(
    session: AsyncSession, candidate: CandidateContext
) -> Application:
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
    if application is None:
        raise UnauthorizedError
    return application


def _record_candidate_event(
    session: AsyncSession, application: Application, action: AuditAction
) -> None:
    audit_service.record_event(
        session,
        action=action,
        entity_type=Application.__tablename__,
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_label=CANDIDATE_ACTOR,
    )


async def accept_data_notice(
    session: AsyncSession, candidate: CandidateContext
) -> None:
    application = await _lock_own_application(session, candidate)
    if application.data_notice_accepted_at is not None:
        return
    application.data_notice_accepted_at = datetime.now(UTC)
    application.mark_updated(None)
    _record_candidate_event(session, application, AuditAction.DATA_NOTICE_ACCEPTED)
    await session.commit()


async def ask_for_help(
    session: AsyncSession, candidate: CandidateContext, data: HelpRequestCreate
) -> HelpRequest:
    # Locked, so requests sent at the same moment are counted one by one
    application = await _lock_own_application(session, candidate)
    waiting = await session.scalar(
        select(func.count(HelpRequest.id)).where(
            HelpRequest.application_id == application.id,
            HelpRequest.status == HelpStatus.WAITING,
            HelpRequest.deleted_at.is_(None),
        )
    )
    if (waiting or 0) >= MAX_WAITING_HELP_REQUESTS:
        raise TooManyHelpRequestsError
    request = HelpRequest(
        application_id=application.id,
        type=data.type,
        note=data.note,
        status=HelpStatus.WAITING,
    )
    request.mark_created(None)
    session.add(request)
    # Without the kind of help, which can say something about a person's health
    _record_candidate_event(session, application, AuditAction.HELP_REQUESTED)
    await session.commit()
    return request


async def ask_for_new_time(
    session: AsyncSession, candidate: CandidateContext, text: str
) -> None:
    application = await _lock_own_application(session, candidate)
    facts = await _load_facts(session, application)
    step = _find_open_step(application, facts)
    if (
        step is None
        or step.kind not in CALL_KINDS
        or facts.window is None
        or facts.window.step_id not in (None, step.id)
        or _is_finished(facts, step)
        or _is_unfinished(facts, step)
    ):
        raise NewTimeNotPossibleError
    facts.window.new_time_request = text
    facts.window.mark_updated(None)
    _record_candidate_event(session, application, AuditAction.NEW_TIME_REQUESTED)
    await session.commit()


async def _find_open_deletion(
    session: AsyncSession, application_id: str
) -> DeletionRequest | None:
    return await session.scalar(
        select(DeletionRequest).where(
            DeletionRequest.application_id == application_id,
            DeletionRequest.status == DeletionStatus.ASKED,
            DeletionRequest.deleted_at.is_(None),
        )
    )


async def ask_for_deletion(session: AsyncSession, candidate: CandidateContext) -> None:
    """Ask the owner to delete the data. Asking again changes nothing."""
    application = await _lock_own_application(session, candidate)
    if await _find_open_deletion(session, application.id) is not None:
        return
    request = DeletionRequest(
        application_id=application.id, status=DeletionStatus.ASKED
    )
    request.mark_created(None)
    session.add(request)
    _record_candidate_event(session, application, AuditAction.DELETION_REQUESTED)
    await session.commit()


# The team: help requests


def _check_reply(data: HelpReply, help_type: str) -> None:
    problems: dict[str, str] = {}
    if data.action == HelpAction.TALK and not data.reply:
        problems["reply"] = PortalMessage.FIELD_REQUIRED
    if data.action == HelpAction.ARRANGE and not data.meeting_url:
        problems["meeting_url"] = PortalMessage.FIELD_REQUIRED
    if data.action == HelpAction.APPROVE and help_type == HelpType.HUMAN_INTERVIEW:
        problems["action"] = PortalMessage.ARRANGE_INSTEAD
    if problems:
        raise InvalidFieldsError(problems)


async def _leave_out_interview(
    session: AsyncSession, application: Application, user_id: str
) -> None:
    """The person takes the place of the interview that is next, or open now."""
    steps = await campaign_service.list_job_steps(session, application.campaign_job_id)
    step = choose_interview_step(steps, application.current_step_id)
    if step is None:
        return
    # The application is locked, so nobody adds the same row in between
    already = await session.scalar(
        select(StepLeftOut.id).where(
            StepLeftOut.application_id == application.id,
            StepLeftOut.step_id == step.id,
            StepLeftOut.deleted_at.is_(None),
        )
    )
    if already is None:
        left_out = StepLeftOut(
            application_id=application.id,
            step_id=step.id,
            user_id=user_id,
            reason=LEFT_OUT_REASON,
        )
        left_out.mark_created(user_id)
        session.add(left_out)
    # Answered: there is no AI interview to find a time for
    await _overwrite(
        session,
        InterviewWindow,
        and_(
            InterviewWindow.application_id == application.id,
            InterviewWindow.new_time_request.is_not(None),
        ),
        actor_id=user_id,
        new_time_request=None,
    )


async def reply_to_help(
    session: AsyncSession, context: AuthContext, request_id: str, data: HelpReply
) -> HelpRequest:
    """Answer a request, change what it allows, and email the candidate."""
    application_id = await session.scalar(
        select(HelpRequest.application_id).where(
            HelpRequest.id == request_id, HelpRequest.deleted_at.is_(None)
        )
    )
    if application_id is None:
        raise NotFoundError
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    if application.withdrawn_at is not None:
        raise DataDeletedError
    request = await session.get_one(HelpRequest, request_id, with_for_update=True)
    is_open = request.status == HelpStatus.WAITING or (
        request.status == HelpStatus.TALKING and data.action != HelpAction.TALK
    )
    if not is_open:
        raise HelpAlreadyAnsweredError
    _check_reply(data, request.type)

    user = context.user
    if data.action == HelpAction.APPROVE:
        setting = APPROVED_SETTINGS.get(HelpType(request.type))
        if setting is not None:
            setattr(application, setting, True)
            application.mark_updated(user.id)
        if request.type == HelpType.TEXT_ONLY:
            # Only a written interview has questions that are prepared
            await interview_service.queue_resume_questions(
                session, application, user.id
            )
    if data.action == HelpAction.ARRANGE:
        await _leave_out_interview(session, application, user.id)
    reply = data.reply or DEFAULT_REPLIES[data.action]
    meeting_url = data.meeting_url if data.action == HelpAction.ARRANGE else ""
    request.status = HELP_STATUS_AFTER[data.action]
    request.reply = reply
    request.meeting_url = meeting_url or None
    request.handled_by = user.id
    request.mark_updated(user.id)
    await message_service.queue_message(
        session,
        application=application,
        template=MessageTemplate.HELP_REPLY,
        dedupe_key=f"help_reply:{request.id}:{data.action}",
        values={"reply": reply, "meeting_url": meeting_url},
        actor_id=user.id,
    )
    audit_service.record_event(
        session,
        action=AuditAction.HELP_ANSWERED,
        entity_type=Application.__tablename__,
        entity_id=application.id,
        organisation_id=context.organisation_id,
        actor_id=user.id,
        actor_label=user.name,
        after={"action": data.action},
    )
    await session.commit()
    return request


# The team: deletion requests


async def list_deletion_requests(
    session: AsyncSession,
    context: AuthContext,
    page: PaginationParams,
    *,
    status: DeletionStatus | None,
) -> PaginatedData[DeletionRequestRead]:
    filters: list[ColumnElement[bool]] = [
        Application.organisation_id == context.organisation_id,
        Application.deleted_at.is_(None),
        DeletionRequest.deleted_at.is_(None),
    ]
    if status is not None:
        filters.append(DeletionRequest.status == status)
    total = await session.scalar(
        select(func.count(DeletionRequest.id))
        .join(Application, Application.id == DeletionRequest.application_id)
        .where(*filters)
    )
    rows = await session.execute(
        select(DeletionRequest, Application, Candidate.email, Campaign.name, Job.title)
        .join(Application, Application.id == DeletionRequest.application_id)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(Campaign, Campaign.id == Application.campaign_id)
        .join(Job, Job.id == Application.job_id)
        .where(*filters)
        .order_by(DeletionRequest.created_at.desc(), DeletionRequest.id)
        .offset((page.page - 1) * page.page_size)
        .limit(page.page_size)
    )
    items = []
    for request, application, email, campaign_name, job_title in rows:
        is_done = application.withdrawn_at is not None
        items.append(
            DeletionRequestRead(
                id=request.id,
                application_id=application.id,
                campaign_id=application.campaign_id,
                campaign_name=campaign_name,
                job_title=job_title,
                name=None if is_done else application.name,
                email=None if is_done else email,
                status=DeletionStatus(request.status),
                created_at=request.created_at,
                done_at=request.done_at,
            )
        )
    return PaginatedData(
        items=items, total=total or 0, page=page.page, page_size=page.page_size
    )


async def complete_deletion(
    session: AsyncSession, context: AuthContext, request_id: str
) -> DeletionResult:
    """Remove a person's data from one application. It keeps its stage and counts.

    Sending it again after a storage problem only tries to remove the file again.
    """
    found = (
        await session.execute(
            select(Application.id, Application.campaign_id)
            .join(DeletionRequest, DeletionRequest.application_id == Application.id)
            .where(
                DeletionRequest.id == request_id,
                DeletionRequest.deleted_at.is_(None),
                Application.organisation_id == context.organisation_id,
                Application.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if found is None:
        raise NotFoundError
    application_id, campaign_id = found
    open_rooms: list[str] = []
    # Always in this order: campaign, application, attempts
    await session.execute(
        select(Campaign.id).where(Campaign.id == campaign_id).with_for_update()
    )
    application = await session.get_one(
        Application, application_id, with_for_update=True
    )
    request = await session.get_one(DeletionRequest, request_id, with_for_update=True)
    if request.status == DeletionStatus.ASKED:
        now = datetime.now(UTC)
        actor_id = context.user.id
        # First, because nobody can be written to after the data is gone
        message = await message_service.queue_message(
            session,
            application=application,
            template=MessageTemplate.DATA_DELETED,
            dedupe_key=f"data_deleted:{application_id}",
            actor_id=actor_id,
        )
        open_rooms = await _stop_voice_interviews(session, application_id)
        await _remove_related_data(
            session,
            application_id,
            now=now,
            actor_id=actor_id,
            kept_message_id=message.id if message else None,
        )
        await _remove_candidate(session, application, actor_id)
        _clear_application(application, now=now, actor_id=actor_id)
        request.status = DeletionStatus.DONE
        request.done_at = now
        request.handled_by = actor_id
        request.mark_updated(actor_id)
        audit_service.record_event(
            session,
            action=AuditAction.DATA_DELETED,
            entity_type=Application.__tablename__,
            entity_id=application_id,
            organisation_id=context.organisation_id,
            actor_id=actor_id,
            actor_label=context.user.name,
        )
    storage_key = await session.scalar(
        select(FileAsset.storage_key)
        .join(Resume, Resume.file_id == FileAsset.id)
        .where(Resume.application_id == application_id)
    )
    work_keys = list(
        await session.scalars(
            select(FileAsset.storage_key)
            .join(WorkFile, WorkFile.file_id == FileAsset.id)
            .join(Attempt, Attempt.id == WorkFile.attempt_id)
            .where(Attempt.application_id == application_id)
        )
    )
    # Ends the transaction, so none is open while LiveKit and storage are called
    await session.commit()
    for room in open_rooms:
        try:
            await livekit_client.close_room(room)
        except AppError as exc:
            # The agent leaves by itself, because the session is gone
            logger.warning("Room not closed: %s", type(exc).__name__)
    for work_key in work_keys:
        await work_task_service.remove_stored(work_key)
    return DeletionResult(
        id=request_id,
        application_id=application_id,
        status=DeletionStatus.DONE,
        resume_deleted=await _delete_stored(storage_key) if storage_key else None,
    )


async def _delete_stored(storage_key: str) -> bool:
    try:
        await storage_client.delete(storage_key)
    except StorageError:
        # The key holds only IDs
        logger.warning("A deleted resume is still stored: %s", storage_key)
        return False
    return True


async def _overwrite(
    session: AsyncSession,
    model: type[AuditedBase],
    where: ColumnElement[bool],
    *,
    actor_id: str,
    **values: object,
) -> None:
    """Replace values in every row, soft-deleted rows too: they hold personal data."""
    await session.execute(
        update(model)
        .where(where)
        .values(updated_by=actor_id, **values)
        .execution_options(synchronize_session=False)
    )


async def _stop_voice_interviews(
    session: AsyncSession, application_id: str
) -> list[str]:
    """Lock the calls before the attempts, like the agent does. Returns open rooms."""
    rows = await session.scalars(
        select(VoiceSession)
        .where(VoiceSession.application_id == application_id)
        .order_by(VoiceSession.id)
        .with_for_update()
    )
    running = [voice for voice in rows if voice.status in RUNNING_STATUSES]
    for voice in running:
        await recording_service.request_stop(session, voice.id)
    return [voice.room for voice in running]


async def _remove_voice_interviews(
    session: AsyncSession, application_id: str, *, now: datetime, actor_id: str
) -> None:
    """Remove every word of the voice interviews. The worker deletes the recordings."""
    await _overwrite(
        session,
        InterviewInvitation,
        InterviewInvitation.application_id == application_id,
        actor_id=actor_id,
        questions=[],
        revoked_at=now,
    )
    session_ids = select(VoiceSession.id).where(
        VoiceSession.application_id == application_id
    )
    for model, values in (
        (TranscriptLine, {"body": ""}),
        (ChatMessage, {"body": ""}),
        (InterviewEvent, {"detail": "", "review_note": None}),
        (InterviewError, {"message": "", "stack": ""}),
        (ProctoringSession, {"scan_result": None}),
        # The worker deletes a picture as soon as its time is over
        (ProctoringEvent, {"details": {}, "review_note": None, "expires_at": now}),
        (
            InterviewEvaluation,
            {"summary": "", "questions": [], "skills": [], "limitations": []},
        ),
        (
            DiscussionEvaluation,
            {
                "passes": [],
                "strengths": [],
                "improvements": [],
                "notable_moments": [],
                "counting_reason": "",
            },
        ),
    ):
        await _overwrite(
            session,
            model,
            model.session_id.in_(session_ids),
            actor_id=actor_id,
            deleted_at=now,
            deleted_by=actor_id,
            **values,
        )
    evaluation_ids = select(DiscussionEvaluation.id).where(
        DiscussionEvaluation.session_id.in_(session_ids)
    )
    details: tuple[
        tuple[type[CompetencyScore | DiscussionMetric], dict[str, Any]], ...
    ] = (
        (
            CompetencyScore,
            {
                "evidence": [],
                "rationale": "",
                "override_score": None,
                "override_reason": "",
            },
        ),
        (DiscussionMetric, {"value": None}),
    )
    for detail, cleared in details:
        await _overwrite(
            session,
            detail,
            detail.evaluation_id.in_(evaluation_ids),
            actor_id=actor_id,
            deleted_at=now,
            deleted_by=actor_id,
            **cleared,
        )
    # The worker deletes a file as soon as its time is over
    await _overwrite(
        session,
        InterviewRecording,
        InterviewRecording.session_id.in_(session_ids),
        actor_id=actor_id,
        expires_at=now,
    )
    await _overwrite(
        session,
        VoiceSession,
        and_(
            VoiceSession.application_id == application_id,
            VoiceSession.status.in_(RUNNING_STATUSES),
        ),
        actor_id=actor_id,
        status=SessionStatus.FAILED,
        end_reason=REMOVED_REASON,
        ended_at=now,
        lease_expires_at=None,
    )
    # The plan holds their first name and lines of their resume
    await _overwrite(
        session,
        VoiceSession,
        VoiceSession.application_id == application_id,
        actor_id=actor_id,
        plan={"agents": []},
        checkpoint=None,
        discussion_summary=None,
        discussion_ledger=None,
        evaluation_status=EvaluationStatus.NONE,
        deleted_at=now,
        deleted_by=actor_id,
    )


async def _remove_results(
    session: AsyncSession, application_id: str, *, now: datetime, actor_id: str
) -> None:
    """Remove all code that was run, and all of work tasks."""
    attempt_ids = select(Attempt.id).where(Attempt.application_id == application_id)
    await _overwrite(
        session,
        FileAsset,
        FileAsset.id.in_(
            select(WorkFile.file_id).where(WorkFile.attempt_id.in_(attempt_ids))
        ),
        actor_id=actor_id,
        filename=REMOVED,
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        WorkFile,
        WorkFile.attempt_id.in_(attempt_ids),
        actor_id=actor_id,
        text_content="",
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        WorkSubmission,
        WorkSubmission.attempt_id.in_(attempt_ids),
        actor_id=actor_id,
        body="",
        link="",
        code="",
        code_answers=None,
        project_files=None,
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        CodeRun,
        CodeRun.attempt_id.in_(attempt_ids),
        actor_id=actor_id,
        code="",
        custom_input=None,
        results=None,
        compile_error="",
        note="",
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        ProjectRun,
        ProjectRun.attempt_id.in_(attempt_ids),
        actor_id=actor_id,
        results=None,
        output="",
        url=None,
        paths=None,
        deleted_at=now,
        deleted_by=actor_id,
    )


async def _remove_related_data(
    session: AsyncSession,
    application_id: str,
    *,
    now: datetime,
    actor_id: str,
    kept_message_id: str | None,
) -> None:
    attempt_ids = list(
        await session.scalars(
            select(Attempt.id)
            .where(Attempt.application_id == application_id)
            .order_by(Attempt.id)
            .with_for_update()
        )
    )
    if attempt_ids:
        await _overwrite(
            session,
            Attempt,
            and_(Attempt.id.in_(attempt_ids), Attempt.state != AttemptState.SUBMITTED),
            actor_id=actor_id,
            state=AttemptState.SUBMITTED,
            submitted_at=now,
            submitted_by=SubmittedBy.TEAM,
        )
        await _overwrite(
            session,
            TestAnswer,
            TestAnswer.attempt_id.in_(attempt_ids),
            actor_id=actor_id,
            value={},
        )
        await _overwrite(
            session,
            InterviewTurn,
            InterviewTurn.attempt_id.in_(attempt_ids),
            actor_id=actor_id,
            answer="",
        )
        # These questions can quote the candidate
        await _overwrite(
            session,
            InterviewTurn,
            and_(
                InterviewTurn.attempt_id.in_(attempt_ids),
                or_(
                    InterviewTurn.kind.in_([TurnKind.OWN_ANSWER, TurnKind.FOLLOW_UP]),
                    InterviewTurn.candidate_question_id.is_not(None),
                    # Made up by AI during the call
                    InterviewTurn.question_id.is_(None),
                ),
            ),
            actor_id=actor_id,
            body=REMOVED,
        )
        await _overwrite(
            session,
            Mark,
            Mark.attempt_id.in_(attempt_ids),
            actor_id=actor_id,
            score=None,
            first_score=None,
            reason="",
            quote="",
            covered_points=None,
            missed_points=None,
        )
        await _overwrite(
            session,
            AttemptWarning,
            AttemptWarning.attempt_id.in_(attempt_ids),
            actor_id=actor_id,
            explanation=None,
            review_note=None,
            deleted_at=now,
            deleted_by=actor_id,
        )

    await _remove_voice_interviews(session, application_id, now=now, actor_id=actor_id)
    await _remove_results(session, application_id, now=now, actor_id=actor_id)

    await _overwrite(
        session,
        CandidateQuestion,
        CandidateQuestion.application_id == application_id,
        actor_id=actor_id,
        body=REMOVED,
        follow_up=REMOVED,
        expected_points=[],
        resume_quote="",
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        Recommendation,
        Recommendation.application_id == application_id,
        actor_id=actor_id,
        headline="",
        summary="",
        reasons=[],
        next_questions=[],
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        Rating,
        Rating.application_id == application_id,
        actor_id=actor_id,
        note="",
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        TeamNote,
        TeamNote.application_id == application_id,
        actor_id=actor_id,
        body=REMOVED,
    )
    await _overwrite(
        session,
        Decision,
        and_(Decision.application_id == application_id, Decision.reason != ""),
        actor_id=actor_id,
        reason=REMOVED,
    )
    await _overwrite(
        session,
        StepLeftOut,
        StepLeftOut.application_id == application_id,
        actor_id=actor_id,
        reason=REMOVED,
    )
    # The kind of help can say something about a person's health, so it goes too
    await _overwrite(
        session,
        HelpRequest,
        HelpRequest.application_id == application_id,
        actor_id=actor_id,
        type=HelpType.OTHER,
        note="",
        reply="",
        meeting_url=None,
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        InterviewWindow,
        InterviewWindow.application_id == application_id,
        actor_id=actor_id,
        new_time_request=None,
    )
    await _overwrite(
        session,
        CandidateLink,
        and_(
            CandidateLink.application_id == application_id,
            CandidateLink.revoked_at.is_(None),
        ),
        actor_id=actor_id,
        revoked_at=now,
    )

    earlier_messages = Message.application_id == application_id
    if kept_message_id is not None:
        earlier_messages = and_(earlier_messages, Message.id != kept_message_id)
    # A message that still waits cannot be sent any more
    await _overwrite(
        session,
        Message,
        and_(earlier_messages, Message.status == MessageStatus.QUEUED),
        actor_id=actor_id,
        status=MessageStatus.FAILED,
    )
    await _overwrite(
        session,
        Message,
        earlier_messages,
        actor_id=actor_id,
        to_email="",
        subject="",
        body="",
    )

    await _overwrite(
        session,
        FileAsset,
        or_(
            FileAsset.id.in_(
                select(Resume.file_id).where(Resume.application_id == application_id)
            ),
            FileAsset.id.in_(
                select(ResumeReading.file_id).where(
                    ResumeReading.application_id == application_id
                )
            ),
            # Files that a newer resume replaced: only the audit log still knows them
            FileAsset.id.in_(
                select(AuditEvent.after["file_id"].astext).where(
                    AuditEvent.entity_id == application_id,
                    AuditEvent.action == candidate_constants.AuditAction.RESUME_ADDED,
                )
            ),
        ),
        actor_id=actor_id,
        filename=REMOVED,
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        Resume,
        Resume.application_id == application_id,
        actor_id=actor_id,
        text_content="",
        match_items=[],
        match_score=None,
        deleted_at=now,
        deleted_by=actor_id,
    )
    await _overwrite(
        session,
        ResumeReading,
        ResumeReading.application_id == application_id,
        actor_id=actor_id,
        text_content="",
        fields={},
        deleted_at=now,
        deleted_by=actor_id,
    )
    # When HR confirmed the consent stays, as proof
    await _overwrite(
        session,
        ApplicationProfile,
        ApplicationProfile.application_id == application_id,
        actor_id=actor_id,
        current_job_title="",
        current_company="",
        experience_band=None,
        notice_period=None,
        found_via=None,
        linkedin_url="",
        portfolio_url="",
        skills=[],
        team_note="",
    )


async def _remove_candidate(
    session: AsyncSession, application: Application, actor_id: str
) -> None:
    """Separate the application from the person.

    A person with another active application keeps their name and email there, so this
    application gets a nameless candidate of its own.
    """
    # Locked, so two deletions for the same person do not both see the other one
    candidate = await session.get_one(
        Candidate, application.candidate_id, with_for_update=True
    )
    other = await session.scalar(
        select(Application.id)
        .where(
            Application.candidate_id == candidate.id,
            Application.id != application.id,
            Application.withdrawn_at.is_(None),
            Application.deleted_at.is_(None),
        )
        .limit(1)
    )
    email = REMOVED_EMAIL.format(id=generate_id())
    if other is None:
        candidate.name = REMOVED
        candidate.email = email
        candidate.mark_updated(actor_id)
        return
    nameless = Candidate(
        id=generate_id(),
        organisation_id=application.organisation_id,
        email=email,
        name=REMOVED,
        type=candidate.type,
        source=candidate.source,
    )
    nameless.mark_created(actor_id)
    session.add(nameless)
    await session.flush()
    application.candidate_id = nameless.id


def _clear_application(
    application: Application, *, now: datetime, actor_id: str
) -> None:
    """Remove the form details. The stage, the rule result and the dates stay."""
    application.name = REMOVED
    application.phone = ""
    application.degree = ""
    application.graduation_year = None
    application.marks_percent = None
    application.experience_years = None
    application.location = ""
    # The reasons repeat the values of the form
    application.rule_reasons = []
    if application.rule_override_reason is not None:
        application.rule_override_reason = REMOVED
    application.extra_time = False
    application.text_only = False
    application.camera_off = False
    application.withdrawn_at = now
    application.mark_updated(actor_id)
