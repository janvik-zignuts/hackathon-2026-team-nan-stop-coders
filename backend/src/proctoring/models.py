from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class ProctoringSession(AuditedBase):
    """The camera checks of one interview. Without a row, they were not asked for."""

    __tablename__ = "proctoring_session"
    __table_args__ = (
        CheckConstraint(
            "status IN ('waiting', 'scanning', 'live', 'finished', 'not_agreed', "
            "'excused', 'unavailable')",
            name="ck_proctoring_session_status_allowed",
        ),
        {"comment": "Camera checks of voice interviews"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    session_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("voice_session.id"),
        unique=True,
        comment="Interview",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'waiting'"),
        comment="waiting / scanning / live / finished / not_agreed / excused / "
        "unavailable",
    )
    settings: Mapped[dict[str, Any]] = mapped_column(
        JSONB, comment="What is checked, copied when the interview started"
    )
    modes: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="Which ones ran: scan, live"
    )
    worker_id: Mapped[str | None] = mapped_column(
        String(120), comment="Latest process that watched"
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When a proctor first joined"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the checks ended"
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Latest news of the proctor"
    )
    frames: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Pictures it looked at"
    )
    average_ms: Mapped[int | None] = mapped_column(
        Integer, comment="Time for one picture"
    )
    camera_off_ms: Mapped[int] = mapped_column(
        BigInteger, server_default=text("0"), comment="How long the camera was off"
    )
    scan_result: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="{status, issues}. Status: passed / issues_found / skipped",
    )
    scan_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="The interviewer comes at this time, even when the scan is not finished",
    )
    agent_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="When the interviewer was sent after the scan. Whoever sets it, sends",
    )


class ProctoringEvent(AuditedBase):
    """Something the camera showed. For a person to look at; never proof of anything."""

    __tablename__ = "proctoring_event"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('info', 'warning', 'critical')",
            name="ck_proctoring_event_severity_allowed",
        ),
        CheckConstraint(
            "mode IN ('scan', 'live')", name="ck_proctoring_event_mode_allowed"
        ),
        CheckConstraint(
            "evidence_status IN ('none', 'pending', 'uploaded', 'lost', 'deleted')",
            name="ck_proctoring_event_evidence_status_allowed",
        ),
        CheckConstraint(
            "review_status IN ('unreviewed', 'confirmed', 'dismissed')",
            name="ck_proctoring_event_review_status_allowed",
        ),
        Index(
            "ix_proctoring_event_session_id_occurred_at", "session_id", "occurred_at"
        ),
        Index(
            "ix_proctoring_event_evidence_status_expires_at",
            "evidence_status",
            "expires_at",
        ),
        {"comment": "What the camera checks noticed"},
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
    proctoring_session_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("proctoring_session.id"),
        index=True,
        comment="Camera checks it belongs to",
    )
    type: Mapped[str] = mapped_column(
        String(40), comment="What was noticed, such as no_face_detected"
    )
    severity: Mapped[str] = mapped_column(
        String(10), comment="info / warning / critical"
    )
    mode: Mapped[str] = mapped_column(String(10), comment="scan / live")
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When it was noticed"
    )
    episode_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        comment="Same for the warning and the critical note of one go",
    )
    duration_ms: Mapped[int | None] = mapped_column(
        Integer, comment="How long it had lasted at that moment"
    )
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="Counts, labels, scores, direction, confidence",
    )
    evidence_key: Mapped[str | None] = mapped_column(
        String(500), unique=True, comment="Picture in private storage"
    )
    evidence_status: Mapped[str] = mapped_column(
        String(10),
        server_default=text("'none'"),
        comment="none / pending / uploaded / lost / deleted",
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="The picture is deleted after this"
    )
    review_status: Mapped[str] = mapped_column(
        String(12),
        server_default=text("'unreviewed'"),
        comment="unreviewed / confirmed / dismissed, set by a person",
    )
    review_note: Mapped[str | None] = mapped_column(Text, comment="Words of the person")
    reviewed_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who looked"
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When they looked"
    )
