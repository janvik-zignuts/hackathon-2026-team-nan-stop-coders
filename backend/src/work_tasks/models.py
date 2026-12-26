from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class WorkSubmission(AuditedBase):
    """What a candidate wrote in one try of a work task. Files are in `work_file`."""

    __tablename__ = "work_submission"
    __table_args__ = (
        Index(
            "uq_work_submission_attempt_id",
            "attempt_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Text, link and code of a work task"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), comment="Try"
    )
    body: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="The written result"
    )
    link: Mapped[str] = mapped_column(
        String(2000), server_default=text("''"), comment="Web address of the result"
    )
    language: Mapped[str] = mapped_column(
        String(20),
        server_default=text("''"),
        comment="Only older rows: language of `code`",
    )
    code: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Only older rows: code of problem 1"
    )
    code_answers: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="[{problem, language, code}]. Empty: no code, or an older row",
    )
    project_files: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB(none_as_null=True), comment="[{path, content}], every file of a project"
    )
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), comment="Last saved"
    )


class WorkFile(AuditedBase):
    """A file that a candidate handed in for a work task."""

    __tablename__ = "work_file"
    __table_args__ = ({"comment": "Files of a work task"},)

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), index=True, comment="Try"
    )
    file_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("file_asset.id"), index=True, comment="File"
    )
    text_content: Mapped[str] = mapped_column(
        Text,
        server_default=text("''"),
        comment="Text for the AI. Empty for an image, or when it could not be read",
    )
