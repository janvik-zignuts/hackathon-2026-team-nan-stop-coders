import math
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts.constants import EXTRA_TIME_FACTOR
from src.audit import service as audit_service
from src.auth import utils as auth_utils
from src.auth.service import AuthContext
from src.background_jobs import service as job_service
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.campaigns.models import Campaign, CampaignStep
from src.candidate_portal.constants import LINK_LIFETIME, PERSONAL_LINK_PATH
from src.candidate_portal.models import CandidateLink
from src.candidates import service as candidate_service
from src.candidates.models import Application, Candidate
from src.exceptions import NotFoundError
from src.interviews.models import InterviewWindow
from src.jobs.models import Job
from src.messages.constants import (
    ADDRESS_NOT_SET,
    APPOINTMENT_PARAGRAPH,
    INTERVIEW_PARAGRAPH,
    INVITATION_TEMPLATES,
    LINK_MIN_LIFETIME,
    LINK_PARAGRAPH,
    LINK_PLACEHOLDER,
    LINK_TEMPLATES,
    MEETING_PARAGRAPH,
    MINUTES_NOT_SET,
    RESENDABLE_STATUSES,
    ROOM_LINE,
    SEND_MESSAGE_JOB,
    SUBJECT_MAX_LENGTH,
    TEMPLATES,
    TIME_NOT_SET,
    TIME_TEMPLATES,
    TIMES_PARAGRAPH,
    AuditAction,
    MessageStatus,
    MessageTemplate,
)
from src.messages.exceptions import (
    CandidateWithdrawnError,
    MessageBeingSentError,
    MessageNotResendableError,
    NoCampaignError,
)
from src.messages.models import Message
from src.messages.schemas import (
    MessagePreview,
    MessagePreviewRequest,
    MessageRead,
    PersonalLink,
)
from src.messages.utils import (
    first_name,
    format_time_value,
    hide_placeholders,
    restore_placeholders,
)
from src.models import generate_id
from src.organisations.models import Organisation
from src.pagination import PaginatedData, PaginationParams
from src.rounds.utils import choose_interview_step
from src.voice_interviews.constants import InterviewPlace
from src.voice_interviews.models import InterviewInvitation

# For other modules. The caller commits


async def queue_message(
    session: AsyncSession,
    *,
    application: Application,
    template: MessageTemplate,
    dedupe_key: str,
    values: dict[str, str] | None = None,
    body: str | None = None,
    actor_id: str | None,
) -> Message | None:
    """Add an email to the caller's transaction. The worker sends it after the commit.

    `body` replaces the text when a person edited it. Returns None when the same
    message was added before, or when the person's data was deleted. Someone who is
    invited to come in person is never asked to join online: they get time and place.
    """
    if application.withdrawn_at is not None:
        return None
    template, invitation = await _choose_template(session, application, template)
    subject, text = await _render(
        session, application, template, values or {}, invitation
    )
    if body and body.strip():
        text = restore_placeholders(body.strip())
        if template in LINK_TEMPLATES and LINK_PLACEHOLDER not in text:
            text += LINK_PARAGRAPH.format(link=LINK_PLACEHOLDER)
        if application.campaign_id is None and LINK_PLACEHOLDER in text:
            raise NoCampaignError
    to_email = await session.scalar(
        select(Candidate.email).where(Candidate.id == application.candidate_id)
    )
    if to_email is None:
        raise NotFoundError
    message = Message(
        id=generate_id(),
        organisation_id=application.organisation_id,
        application_id=application.id,
        invitation_id=invitation.id if invitation else None,
        template=template,
        to_email=to_email,
        subject=subject,
        body=text,
        status=MessageStatus.QUEUED,
        dedupe_key=dedupe_key,
    )
    message.mark_created(actor_id)
    try:
        async with session.begin_nested():
            session.add(message)
    except IntegrityError:
        existing = await session.scalar(
            select(Message.id).where(Message.dedupe_key == dedupe_key)
        )
        if existing is None:
            raise
        return None
    await _add_send_job(session, message, actor_id)
    return message


async def preview_message(
    session: AsyncSession,
    *,
    application: Application,
    template: MessageTemplate,
    values: dict[str, str] | None = None,
) -> tuple[str, str]:
    """Return the subject and body that the candidate would read. Saves nothing."""
    template, invitation = await _choose_template(session, application, template)
    subject, body = await _render(
        session, application, template, values or {}, invitation
    )
    return subject, hide_placeholders(body)


async def create_personal_link(
    session: AsyncSession,
    *,
    application_id: str,
    campaign: Campaign,
    actor_id: str | None,
) -> tuple[str, datetime]:
    """Add a new personal link and return its address. Older links keep working."""
    now = datetime.now(UTC)
    expires_at = now + LINK_MIN_LIFETIME
    if campaign.closes_on is not None:
        # The exact hour does not matter for a link that lasts weeks, so this uses UTC
        closes_at = datetime.combine(campaign.closes_on, time.min, UTC)
        expires_at = max(expires_at, closes_at + timedelta(days=1) + LINK_LIFETIME)
    token = auth_utils.create_link_token()
    link = CandidateLink(
        application_id=application_id,
        token_hash=auth_utils.hash_token(token),
        expires_at=expires_at,
    )
    link.mark_created(actor_id)
    session.add(link)
    return auth_utils.build_link(PERSONAL_LINK_PATH, token), expires_at


async def _add_send_job(
    session: AsyncSession, message: Message, actor_id: str | None
) -> BackgroundJob:
    return await job_service.add_job(
        session,
        kind=SEND_MESSAGE_JOB,
        subject_type=Message.__tablename__,
        subject_id=message.id,
        organisation_id=message.organisation_id,
        actor_id=actor_id,
    )


async def _choose_template(
    session: AsyncSession, application: Application, template: MessageTemplate
) -> tuple[MessageTemplate, InterviewInvitation | None]:
    """The message to use, with the voice interview it is about, if there is one."""
    if template not in TIME_TEMPLATES:
        return template, None
    invitation = await session.scalar(
        select(InterviewInvitation).where(
            InterviewInvitation.application_id == application.id,
            InterviewInvitation.revoked_at.is_(None),
            InterviewInvitation.deleted_at.is_(None),
        )
    )
    if invitation is None or template in INVITATION_TEMPLATES:
        return template, invitation
    if invitation.place == InterviewPlace.IN_PERSON:
        step = await _find_interview_step(session, application)
        # Not the invitation of an earlier interview round
        if step is None or invitation.step_id == step.id:
            return MessageTemplate.VOICE_INTERVIEW_IN_PERSON, invitation
    return template, None


async def _render(
    session: AsyncSession,
    application: Application,
    template: MessageTemplate,
    values: dict[str, str],
    invitation: InterviewInvitation | None = None,
) -> tuple[str, str]:
    if application.campaign_id is None and template in LINK_TEMPLATES:
        raise NoCampaignError
    campaign_name, organisation_name, job_title = (
        await session.execute(
            select(Campaign.name, Organisation.name, Job.title)
            .select_from(Job)
            .join(Organisation, Organisation.id == Job.organisation_id)
            .outerjoin(Campaign, Campaign.id == application.campaign_id)
            .where(Job.id == application.job_id)
        )
    ).one()
    if template in TIME_TEMPLATES:
        values = await _add_interview_values(session, application, values, invitation)
    times = meeting = appointment = ""
    if template in TIME_TEMPLATES or "starts_at" in values:
        time_zone = values.get("time_zone", "UTC")
        times = TIMES_PARAGRAPH.format(
            starts_at=format_time_value(
                values.get("starts_at", TIME_NOT_SET), time_zone
            ),
            ends_at=format_time_value(values.get("ends_at", TIME_NOT_SET), time_zone),
        )
        appointment = APPOINTMENT_PARAGRAPH.format(
            starts_at=format_time_value(
                values.get("starts_at", TIME_NOT_SET), time_zone
            ),
            address=values.get("address", ADDRESS_NOT_SET),
        )
        if values.get("room_name"):
            appointment += ROOM_LINE.format(room_name=values["room_name"])
    if values.get("meeting_url"):
        meeting = MEETING_PARAGRAPH.format(meeting_url=values["meeting_url"])
    parts = {
        "first_name": first_name(application.name),
        # The job title tells the person which position of the campaign they applied for
        "campaign": _describe_position(job_title, campaign_name),
        "organisation": organisation_name,
        "link": LINK_PARAGRAPH.format(link=LINK_PLACEHOLDER),
        "times": times,
        "minutes": values.get("minutes", MINUTES_NOT_SET),
        "reply": values.get("reply", ""),
        "meeting": meeting,
        "appointment": appointment,
        "interview": INTERVIEW_PARAGRAPH,
    }
    subject, body = TEMPLATES[template]
    # format() inserts the parts as they are, so braces in a name change nothing
    return subject.format(**parts)[:SUBJECT_MAX_LENGTH], body.format(**parts)


def _describe_position(job_title: str, campaign_name: str | None) -> str:
    if campaign_name is None:
        return job_title or "our open position"
    if job_title in ("", campaign_name):
        return campaign_name
    return f"{job_title} ({campaign_name})"


async def _find_interview_step(
    session: AsyncSession, application: Application
) -> CampaignStep | None:
    if application.campaign_job_id is None:
        return None
    steps = list(
        await session.scalars(
            select(CampaignStep)
            .where(
                CampaignStep.campaign_job_id == application.campaign_job_id,
                CampaignStep.deleted_at.is_(None),
            )
            .order_by(CampaignStep.position)
        )
    )
    return choose_interview_step(steps, application.current_step_id)


async def _add_interview_values(
    session: AsyncSession,
    application: Application,
    values: dict[str, str],
    invitation: InterviewInvitation | None = None,
) -> dict[str, str]:
    """Fill in the saved interview time, place and minutes that the caller left out."""
    found: dict[str, str] = {}
    has_own_time = not values.keys().isdisjoint({"starts_at", "ends_at"})
    if invitation is not None:
        factor = EXTRA_TIME_FACTOR if application.extra_time else 1
        found["minutes"] = str(math.ceil(invitation.minutes * factor))
        found["address"] = invitation.address or ADDRESS_NOT_SET
        found["room_name"] = invitation.room_name
        found["time_zone"] = invitation.time_zone
        if not has_own_time:
            found["starts_at"] = invitation.starts_at.isoformat()
            found["ends_at"] = invitation.ends_at.isoformat()
    step = await _find_interview_step(session, application)
    if step is not None:
        factor = EXTRA_TIME_FACTOR if application.extra_time else 1
        found["minutes"] = str(math.ceil(step.minutes * factor))
    window = await session.scalar(
        select(InterviewWindow).where(
            InterviewWindow.application_id == application.id,
            InterviewWindow.deleted_at.is_(None),
        )
    )
    if window is not None and (step is None or window.step_id in (None, step.id)):
        found["time_zone"] = window.time_zone
        # A new start is never mixed with the end of the old time
        if not has_own_time:
            found["starts_at"] = window.starts_at.isoformat()
            found["ends_at"] = window.ends_at.isoformat()
    return found | values


# For the APIs


async def list_messages(
    session: AsyncSession,
    context: AuthContext,
    page: PaginationParams,
    *,
    status: MessageStatus | None,
    application_id: str | None,
    campaign_id: str | None,
) -> PaginatedData[MessageRead]:
    filters = [
        Message.organisation_id == context.organisation_id,
        Message.deleted_at.is_(None),
        Application.deleted_at.is_(None),
    ]
    if status is not None:
        filters.append(Message.status == status)
    if application_id is not None:
        filters.append(Message.application_id == application_id)
    if campaign_id is not None:
        filters.append(Application.campaign_id == campaign_id)
    total = await session.scalar(
        select(func.count(Message.id))
        .join(Application, Application.id == Message.application_id)
        .where(*filters)
    )
    rows = await session.execute(
        select(Message, Application)
        .join(Application, Application.id == Message.application_id)
        .where(*filters)
        .order_by(Message.created_at.desc(), Message.id)
        .offset((page.page - 1) * page.page_size)
        .limit(page.page_size)
    )
    return PaginatedData(
        items=[
            MessageRead(
                id=message.id,
                application_id=message.application_id,
                campaign_id=application.campaign_id,
                candidate_name=application.name,
                template=MessageTemplate(message.template),
                to_email=message.to_email,
                subject=message.subject,
                body=hide_placeholders(message.body),
                status=MessageStatus(message.status),
                created_at=message.created_at,
                sent_at=message.sent_at,
            )
            for message, application in rows
        ],
        total=total or 0,
        page=page.page,
        page_size=page.page_size,
    )


async def resend_message(
    session: AsyncSession, context: AuthContext, message_id: str
) -> BackgroundJob:
    message = await session.scalar(
        select(Message)
        .join(Application, Application.id == Message.application_id)
        .where(
            Message.id == message_id,
            Message.organisation_id == context.organisation_id,
            Message.deleted_at.is_(None),
            Application.deleted_at.is_(None),
        )
        .with_for_update(of=Message)
    )
    if message is None:
        raise NotFoundError
    if message.status not in RESENDABLE_STATUSES:
        raise MessageNotResendableError
    # The address is removed with the person's data
    if not message.to_email:
        raise CandidateWithdrawnError
    message.status = MessageStatus.QUEUED
    message.mark_updated(context.user.id)
    job = await _add_send_job(session, message, context.user.id)
    if job.status != JobStatus.QUEUED:
        # The failed job has not ended yet, and it would not send the message again
        raise MessageBeingSentError
    audit_service.record_event(
        session,
        action=AuditAction.MESSAGE_RESENT,
        entity_type=Application.__tablename__,
        entity_id=message.application_id,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"template": message.template},
    )
    await session.commit()
    return job


async def create_link(
    session: AsyncSession, context: AuthContext, application_id: str
) -> PersonalLink:
    # Locked, so a link cannot be added while the person's data is being deleted
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    if application.withdrawn_at is not None:
        raise CandidateWithdrawnError
    if application.campaign_id is None:
        raise NoCampaignError
    campaign = await session.get_one(Campaign, application.campaign_id)
    url, expires_at = await create_personal_link(
        session,
        application_id=application.id,
        campaign=campaign,
        actor_id=context.user.id,
    )
    audit_service.record_event(
        session,
        action=AuditAction.PERSONAL_LINK_CREATED,
        entity_type=Application.__tablename__,
        entity_id=application.id,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
    )
    await session.commit()
    return PersonalLink(url=url, expires_at=expires_at)


async def preview(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    data: MessagePreviewRequest,
) -> MessagePreview:
    application = await candidate_service.get_application(
        session, context, application_id
    )
    if application.withdrawn_at is not None:
        raise CandidateWithdrawnError
    values: dict[str, str] = {}
    if data.starts_at is not None:
        values["starts_at"] = data.starts_at.isoformat()
    if data.ends_at is not None:
        values["ends_at"] = data.ends_at.isoformat()
    if data.time_zone is not None:
        values["time_zone"] = data.time_zone
    subject, body = await preview_message(
        session, application=application, template=data.template, values=values
    )
    return MessagePreview(subject=subject, body=body)
