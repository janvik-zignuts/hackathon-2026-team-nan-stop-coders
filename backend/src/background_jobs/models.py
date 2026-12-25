from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class BackgroundJob(AuditedBase):
    __tablename__ = "background_job"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'done', 'failed')",
            name="ck_background_job_status_allowed",
        ),
        Index("ix_background_job_status_run_after", "status", "run_after"),
        # Only for unfinished jobs, so the same work can be asked for again later
        Index(
            "uq_background_job_idempotency_key_unfinished",
            "idempotency_key",
            unique=True,
            postgresql_where=text(
                "status IN ('queued', 'running') AND deleted_at IS NULL"
            ),
        ),
        {"comment": "Slow work waiting for the worker"},
    )

    organisation_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    kind: Mapped[str] = mapped_column(
        String(40), comment="Type of work, such as resume_match"
    )
    subject_type: Mapped[str] = mapped_column(
        String(40), comment="Table that subject_id belongs to"
    )
    subject_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="Record the work is about"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'queued'"),
        comment="queued / running / done / failed",
    )
    attempts: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Tries so far"
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer, server_default=text("3"), comment="Stops after this many tries"
    )
    run_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        comment="Do not start before this",
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the latest try started"
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it ended"
    )
    error_code: Mapped[str] = mapped_column(
        String(200),
        server_default=text("''"),
        comment="Short error code; no personal data",
    )
    idempotency_key: Mapped[str | None] = mapped_column(
        String(200), comment="Stops the same task being created twice while unfinished"
    )
    locked_by: Mapped[str | None] = mapped_column(
        String(120), comment="Which worker is running the task"
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="After this time another worker may take over"
    )
    payload: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="Small extra input; no personal data",
    )
