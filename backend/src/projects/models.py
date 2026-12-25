from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class ProjectRun(AuditedBase):
    """One time that the project of a candidate was tested or opened."""

    __tablename__ = "project_run"
    __table_args__ = (
        Index("ix_project_run_attempt_id_created_at", "attempt_id", "created_at"),
        # To count the open previews
        Index("ix_project_run_expires_at", "expires_at"),
        Index(
            "uq_project_run_attempt_id_final",
            "attempt_id",
            unique=True,
            postgresql_where=text("kind = 'final' AND deleted_at IS NULL"),
        ),
        {"comment": "Tests and previews of projects, in a sandbox at E2B"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), comment="Try"
    )
    kind: Mapped[str] = mapped_column(
        String(20), comment="test / preview / final / team_preview"
    )
    results: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB(none_as_null=True), comment="[{name, passed, error}] of the tests"
    )
    output: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Printed text, when something failed"
    )
    sandbox_id: Mapped[str | None] = mapped_column(
        String(100), comment="preview: the computer at E2B"
    )
    url: Mapped[str | None] = mapped_column(
        String(500), comment="preview: where it can be seen"
    )
    paths: Mapped[list[str] | None] = mapped_column(
        JSONB(none_as_null=True), comment="preview: the files that are in it"
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="preview: E2B removes it then"
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Empty: still running, or it failed"
    )
