from datetime import UTC, datetime

from sqlalchemy import select

from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns.models import Campaign
from src.candidates.models import Application
from src.database import async_session_factory
from src.email import service as email_service
from src.email.config import email_settings
from src.messages.constants import (
    LINK_PLACEHOLDER,
    MessageErrorCode,
    MessageStatus,
    MessageTemplate,
)
from src.messages.models import Message
from src.messages.service import create_personal_link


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
                .join(Campaign, Campaign.id == Application.campaign_id)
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
        if not (
            email_settings.EMAIL_API_KEY.get_secret_value()
            and email_settings.EMAIL_SENDER_ADDRESS
        ):
            _finish(message, MessageStatus.SIMULATED)
            await session.commit()
            return
        to, subject, body, link = message.to_email, message.subject, message.body, None
        if LINK_PLACEHOLDER in body:
            link, _ = await create_personal_link(
                session,
                application_id=message.application_id,
                campaign=campaign,
                actor_id=None,
            )
            body = body.replace(LINK_PLACEHOLDER, link)
        # The link must work before the email arrives
        await session.commit()

    sent = await email_service.send_candidate_message(
        to=to, subject=subject, body=body, link=link
    )

    async with async_session_factory() as session:
        message = await session.get_one(Message, job.subject_id, with_for_update=True)
        _finish(message, MessageStatus.SENT if sent else MessageStatus.FAILED)
        await session.commit()
    if not sent:
        # Without a retry: the email service may have accepted it before the error
        raise JobFailedError(MessageErrorCode.NOT_SENT)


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
