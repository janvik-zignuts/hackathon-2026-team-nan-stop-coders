from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class CandidateAccessToken(AuditedBase):
    __tablename__ = "candidate_access_token"
    __table_args__ = (
        Index(
            "uq_candidate_access_token_application_id",
            "application_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND revoked_at IS NULL"),
        ),
        {"comment": "The private invite link for a candidate"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="The candidate's application",
    )
    token_hash: Mapped[str] = mapped_column(
        String(200),
        unique=True,
        comment="Hash of the private link; after opening, the same value is kept in a secure cookie",
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Link stops working after this"
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Set when a new link is made"
    )


class NoticeAcknowledgement(AuditedBase):
    __tablename__ = "notice_acknowledgement"
    __table_args__ = (
        CheckConstraint(
            "notice_type IN ('ai_interview', 'consent')",
            name="ck_notice_acknowledgement_notice_type_allowed",
        ),
        Index(
            "uq_notice_acknowledgement_once",
            "application_id",
            "notice_type",
            "version",
            text("coalesce(round_id, '')"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Proof the candidate accepted a notice"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="The candidate's application",
    )
    notice_type: Mapped[str] = mapped_column(
        String(20), comment="ai_interview / consent"
    )
    round_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_round.id"),
        index=True,
        comment="Round it applies to; empty for all rounds",
    )
    version: Mapped[int] = mapped_column(Integer, comment="Version of the notice text")
