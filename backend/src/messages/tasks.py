import logging
from datetime import UTC, datetime

from sqlalchemy import select

from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns.models import Campaign
from src.candidates.models import Application
from src.database import async_session_factory
from src.email import service as email_service
from src.email.config import email_settings
from src.email.exceptions import EmailNotSentError
from src.messages.constants import (
    GIVE_UP_SENDING_AFTER,
    HEADINGS,
    INTERVIEW_CODE_PLACEHOLDER,
    INTERVIEW_LINK_PLACEHOLDER,
    LINK_PLACEHOLDER,
    MessageErrorCode,
    MessageStatus,
    MessageTemplate,
)
from src.messages.models import Message
from src.messages.service import create_personal_link
from src.voice_interviews import service as voice_service
from src.voice_interviews.models import InterviewInvitation

logger = logging.getLogger(__name__)


async def send_message(job: BackgroundJob) -> None:
    """Send one saved message. The subject of the job is the message."""
    async with async_session_factory() as session:
        # First the application and then the message, in the same order as a deletion of
        # the person's data. Saving the new link needs this lock too
        await session.execute(
            select(Application.id)
            .join(Message, Message.application_id == Application.id)
            .where(Message.id == job.subject_id)
            .with_for_update(of=Application, read=True, key_share=True)
        )
        row = (
            await session.execute(
                select(Message, Campaign)
                .join(Application, Application.id == Message.application_id)
                .outerjoin(Campaign, Campaign.id == Application.campaign_id)
                .where(
                    Message.id == job.subject_id,
                    Message.organisation_id == job.organisation_id,
                    Message.deleted_at.is_(None),
                )
                .with_for_update(of=Message)
            )
        ).one_or_none()
        if row is None:
            raise JobFailedError(MessageErrorCode.NOT_FOUND)
        message, campaign = row
        # Already handled, or the person's data was deleted in the meantime
        if message.status != MessageStatus.QUEUED or not message.to_email:
            return
        invitation = None
        if message.invitation_id is not None:
            invitation = await session.get(InterviewInvitation, message.invitation_id)
            if (
                invitation is None
                or invitation.revoked_at is not None
                or invitation.deleted_at is not None
            ):
                # It would send them to an interview that does not take place
                _finish(message, MessageStatus.FAILED)
                await session.commit()
                raise JobFailedError(MessageErrorCode.INVITATION_WITHDRAWN)
        if not (
            email_settings.EMAIL_API_KEY.get_secret_value()
            and email_settings.EMAIL_SENDER_ADDRESS
        ):
            _finish(message, MessageStatus.SIMULATED)
            await session.commit()
            return
        to, subject, body, link = message.to_email, message.subject, message.body, None
        heading = HEADINGS[MessageTemplate(message.template)]
        if INTERVIEW_LINK_PLACEHOLDER in body or INTERVIEW_CODE_PLACEHOLDER in body:
            details = voice_service.recover_link(invitation) if invitation else None
            if details is None:
                _finish(message, MessageStatus.FAILED)
                await session.commit()
                raise JobFailedError(MessageErrorCode.INTERVIEW_LINK_MISSING)
            link = details.url
            body = body.replace(INTERVIEW_LINK_PLACEHOLDER, details.url).replace(
                INTERVIEW_CODE_PLACEHOLDER, details.code
            )
        if LINK_PLACEHOLDER in body and campaign is not None:
            link, _ = await create_personal_link(
                session,
                application_id=message.application_id,
                campaign=campaign,
                actor_id=None,
            )
            body = body.replace(LINK_PLACEHOLDER, link)
        # The link must work before the email arrives
        await session.commit()

    failure: EmailNotSentError | None = None
    try:
        await email_service.send_candidate_message(
            message_id=job.subject_id,
            to=to,
            subject=subject,
            heading=heading,
            body=body,
            link=link,
        )
    except EmailNotSentError as exc:
        # Only the reason: never the link or the recipient
        logger.warning("Email not sent: %s", exc)
        failure = exc
        if exc.retry_after is not None:
            if datetime.now(UTC) - job.created_at < GIVE_UP_SENDING_AFTER:
                # The message stays queued
                raise JobFailedError(
                    MessageErrorCode.WAITING, retry_after=exc.retry_after
                ) from exc
        elif exc.can_retry and job.attempts < job.max_attempts:
            raise JobFailedError(MessageErrorCode.NOT_SENT, can_retry=True) from exc

    async with async_session_factory() as session:
        message = await session.get_one(Message, job.subject_id, with_for_update=True)
        _finish(message, MessageStatus.FAILED if failure else MessageStatus.SENT)
        await session.commit()
    if failure is not None:
        raise JobFailedError(MessageErrorCode.NOT_SENT) from failure


def _finish(message: Message, status: MessageStatus) -> None:
    message.status = status
    if status == MessageStatus.SENT:
        message.sent_at = datetime.now(UTC)
    if (
        message.template == MessageTemplate.DATA_DELETED
        and status != MessageStatus.FAILED
    ):
        # The last thing the address was needed for
        message.to_email = ""
    message.mark_updated(None)
