from datetime import datetime

from sqlalchemy import (
    BigInteger,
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


class InterviewRecording(AuditedBase):
    """One part of a recording. A new part starts when an earlier one broke off."""

    __tablename__ = "interview_recording"
    __table_args__ = (
        CheckConstraint(
            "mode IN ('audio', 'video', 'off')",
            name="ck_interview_recording_mode_allowed",
        ),
        CheckConstraint(
            "status IN "
            "('starting', 'active', 'ending', 'complete', 'failed', 'skipped')",
            name="ck_interview_recording_status_allowed",
        ),
        CheckConstraint(
            "processing_status IN "
            "('waiting', 'ready', 'original', 'failed', 'deleted', 'skipped')",
            name="ck_interview_recording_processing_status_allowed",
        ),
        CheckConstraint(
            "speaker_analysis IN ('unavailable', 'waiting', 'ready', 'failed')",
            name="ck_interview_recording_speaker_analysis_allowed",
        ),
        # Two requests at the same moment cannot start two recordings
        Index(
            "uq_interview_recording_session_id_running",
            "session_id",
            unique=True,
            postgresql_where=text(
                "status IN ('starting', 'active', 'ending') AND deleted_at IS NULL"
            ),
        ),
        Index("ix_interview_recording_status_updated_at", "status", "updated_at"),
        Index("ix_interview_recording_expires_at", "expires_at"),
        {"comment": "Recordings; the files are in private storage"},
    )

    session_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("voice_session.id"),
        index=True,
        comment="Interview",
    )
    part: Mapped[int] = mapped_column(Integer, comment="1 for the first part")
    mode: Mapped[str] = mapped_column(String(10), comment="audio / video / off")
    provider_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, comment="LiveKit egress ID"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'starting'"),
        comment="starting / active / ending / complete / failed / skipped",
    )
    processing_status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'waiting'"),
        comment="waiting / ready / original / failed / deleted / skipped",
    )
    speaker_analysis: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'unavailable'"),
        comment="unavailable / waiting / ready / failed",
    )
    original_key: Mapped[str] = mapped_column(
        String(500), unique=True, comment="File the provider wrote"
    )
    storage_key: Mapped[str | None] = mapped_column(
        String(500), comment="File to play. Empty until it is ready"
    )
    file_format: Mapped[str] = mapped_column(String(10), comment="ogg / mp4")
    duration_ms: Mapped[int | None] = mapped_column(BigInteger, comment="Length")
    original_size: Mapped[int | None] = mapped_column(
        BigInteger, comment="Bytes before it was made smaller"
    )
    size: Mapped[int | None] = mapped_column(BigInteger, comment="Bytes of the file")
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="As reported by the provider"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="As reported by the provider"
    )
    error_code: Mapped[str | None] = mapped_column(
        String(60), comment="Safe code of the last problem"
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="The file is deleted after this"
    )
