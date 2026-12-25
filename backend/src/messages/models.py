from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Message(AuditedBase):
    """An email to a candidate, saved with the change that caused it."""

    __tablename__ = "message"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'sent', 'failed', 'simulated')",
            name="ck_message_status_allowed",
        ),
        Index("ix_message_organisation_id_created_at", "organisation_id", "created_at"),
        {"comment": "Emails to candidates"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), index=True, comment="About"
    )
    invitation_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_invitation.id"),
        index=True,
        comment="Voice interview it is about. Not sent after that is withdrawn",
    )
    template: Mapped[str] = mapped_column(String(40), comment="Kind of message")
    to_email: Mapped[str] = mapped_column(String(200), comment="Recipient")
    subject: Mapped[str] = mapped_column(String(300), comment="Subject")
    body: Mapped[str] = mapped_column(
        Text, comment="Plain text with a placeholder instead of the personal link"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'queued'"),
        comment="queued / sent / failed / simulated",
    )
    dedupe_key: Mapped[str] = mapped_column(
        String(200), unique=True, comment="Stops a repeated click sending twice"
    )
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the email service accepted it"
    )
