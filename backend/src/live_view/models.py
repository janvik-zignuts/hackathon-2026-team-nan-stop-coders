from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class InterviewViewing(AuditedBase):
    """One person of the hiring team watched one live interview."""

    __tablename__ = "interview_viewing"
    __table_args__ = (
        CheckConstraint(
            "end_reason IN ('left', 'timed_out', 'interview_ended', 'no_permission', "
            "'replaced')",
            name="ck_interview_viewing_end_reason_allowed",
        ),
        Index("ix_interview_viewing_session_id_ended_at", "session_id", "ended_at"),
        {"comment": "Who watched a live interview, from when to when"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    session_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("voice_session.id"), comment="Interview"
    )
    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who watched"
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When they opened it"
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Latest sign that they still watch"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Empty while they watch"
    )
    end_reason: Mapped[str | None] = mapped_column(
        String(20),
        comment="left / timed_out / interview_ended / no_permission / replaced",
    )
