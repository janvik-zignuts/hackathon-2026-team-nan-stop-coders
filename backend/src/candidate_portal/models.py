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


class CandidateLink(AuditedBase):
    """A personal link that opens the candidate's page."""

    __tablename__ = "candidate_link"
    __table_args__ = ({"comment": "Personal links; only the hash is saved"},)

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), index=True, comment="Whose"
    )
    token_hash: Mapped[str] = mapped_column(
        String(200), unique=True, comment="Hash of the link's token"
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Link stops working after this"
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Set when the link must stop working"
    )


class HelpRequest(AuditedBase):
    """A private request for help. Never scored and never sent to AI."""

    __tablename__ = "help_request"
    __table_args__ = (
        CheckConstraint(
            "type IN ('extra_time', 'text_only', 'fewer_checks', 'human_interview', "
            "'no_agreement', 'other')",
            name="ck_help_request_type_allowed",
        ),
        CheckConstraint(
            "status IN ('waiting', 'approved', 'talking', 'arranged')",
            name="ck_help_request_status_allowed",
        ),
        {"comment": "Requests for help from candidates"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), index=True, comment="Whose"
    )
    type: Mapped[str] = mapped_column(String(20), comment="Kind of help")
    note: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="The candidate's words"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'waiting'"),
        comment="waiting / approved / talking / arranged",
    )
    reply: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="The team's answer to the candidate"
    )
    meeting_url: Mapped[str | None] = mapped_column(
        String(500), comment="Link of the human interview"
    )
    handled_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who answered"
    )


class DeletionRequest(AuditedBase):
    """A candidate asked to have their data deleted."""

    __tablename__ = "deletion_request"
    __table_args__ = (
        CheckConstraint(
            "status IN ('asked', 'done')", name="ck_deletion_request_status_allowed"
        ),
        Index(
            "uq_deletion_request_application_id_open",
            "application_id",
            unique=True,
            postgresql_where=text("status = 'asked' AND deleted_at IS NULL"),
        ),
        {"comment": "Requests to delete personal data"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), index=True, comment="Whose"
    )
    status: Mapped[str] = mapped_column(
        String(20), server_default=text("'asked'"), comment="asked / done"
    )
    handled_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who did it"
    )
    done_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the data was removed"
    )
