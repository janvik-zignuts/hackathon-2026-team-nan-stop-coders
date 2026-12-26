from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class CodeRun(AuditedBase):
    """One time that the code of a candidate was run."""

    __tablename__ = "code_run"
    __table_args__ = (
        Index("ix_code_run_attempt_id_created_at", "attempt_id", "created_at"),
        Index(
            "uq_code_run_attempt_id_question_id_final",
            "attempt_id",
            "question_id",
            unique=True,
            postgresql_where=text("is_final AND deleted_at IS NULL"),
        ),
        # The index above does not see an empty question as the same one
        Index(
            "uq_code_run_attempt_id_final_work_task",
            "attempt_id",
            "problem",
            unique=True,
            postgresql_where=text(
                "is_final AND question_id IS NULL AND deleted_at IS NULL"
            ),
        ),
        {"comment": "Runs of the code of candidates, in a sandbox at E2B"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), comment="Try"
    )
    question_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("test_question.id"),
        index=True,
        comment="Only for runs of a test, from before code was run in work tasks",
    )
    problem: Mapped[int] = mapped_column(
        Integer,
        server_default=text("1"),
        comment="Which coding problem of the work task, from 1",
    )
    is_final: Mapped[bool] = mapped_column(
        server_default=text("false"),
        comment="With the hidden tests after submitting. The candidate never sees it",
    )
    language: Mapped[str] = mapped_column(
        String(20), comment="python / javascript / java / cpp"
    )
    code: Mapped[str] = mapped_column(Text, comment="What was run")
    custom_input: Mapped[str | None] = mapped_column(
        Text, comment="The candidate's own input. Empty: the tests of the question"
    )
    results: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="[{status, output, error}], in the order of the tests",
    )
    compile_error: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why nothing could run"
    )
    note: Mapped[str] = mapped_column(
        Text,
        server_default=text("''"),
        comment="final: AI about the quality of the code. Not part of the mark",
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Empty: still running, or it failed"
    )
