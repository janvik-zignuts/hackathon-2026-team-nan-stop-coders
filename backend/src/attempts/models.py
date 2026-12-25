from datetime import datetime
from typing import Any

from sqlalchemy import (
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


class NoticeAcceptance(AuditedBase):
    """A candidate accepted the monitoring notice of one step."""

    __tablename__ = "notice_acceptance"
    __table_args__ = (
        Index(
            "uq_notice_acceptance_application_id_step_id_version",
            "application_id",
            "step_id",
            "version",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Which version of the monitoring notice was accepted"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), comment="Whose"
    )
    step_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign_step.id"), index=True, comment="Step"
    )
    version: Mapped[int] = mapped_column(
        Integer, comment="campaign_step.notice_version at that moment"
    )


class Attempt(AuditedBase):
    """One try at one step. A second try adds a row."""

    __tablename__ = "attempt"
    __table_args__ = (
        CheckConstraint(
            "state IN ('open', 'dropped', 'needs_team', 'submitted')",
            name="ck_attempt_state_allowed",
        ),
        CheckConstraint("mode IN ('voice', 'text')", name="ck_attempt_mode_allowed"),
        CheckConstraint(
            "submitted_by IN ('candidate', 'time', 'team')",
            name="ck_attempt_submitted_by_allowed",
        ),
        Index(
            "uq_attempt_application_id_step_id_number",
            "application_id",
            "step_id",
            "number",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_attempt_application_id_step_id_unfinished",
            "application_id",
            "step_id",
            unique=True,
            postgresql_where=text("state <> 'submitted' AND deleted_at IS NULL"),
        ),
        # The two indexes above do not cover rows without a step
        Index(
            "uq_attempt_application_id_direct_number",
            "application_id",
            "number",
            unique=True,
            postgresql_where=text("step_id IS NULL AND deleted_at IS NULL"),
        ),
        Index(
            "uq_attempt_application_id_direct_unfinished",
            "application_id",
            unique=True,
            postgresql_where=text(
                "step_id IS NULL AND state <> 'submitted' AND deleted_at IS NULL"
            ),
        ),
        Index("ix_attempt_state_deadline_at", "state", "deadline_at"),
        {"comment": "One try at one step"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), comment="Whose"
    )
    # Typed as always set, because everything about campaigns joins the step. Only the
    # voice interview of a person without a campaign has none
    step_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_step.id"),
        nullable=True,
        index=True,
        comment="Step. Empty for an interview without a campaign",
    )
    number: Mapped[int] = mapped_column(
        Integer, server_default=text("1"), comment="1 for the first try"
    )
    state: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'open'"),
        comment="open / dropped / needs_team / submitted",
    )
    mode: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'text'"),
        comment="voice / text. Never affects the score",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), comment="Start"
    )
    deadline_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="End of the time limit, on the server's clock"
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        comment="Latest contact during an interview",
    )
    dropped_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the connection was lost"
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it ended"
    )
    submitted_by: Mapped[str | None] = mapped_column(
        String(20), comment="candidate / time / team"
    )
    is_shuffled: Mapped[bool] = mapped_column(
        server_default=text("false"),
        comment="test: this person has the questions and options in their own order",
    )
    warnings_explained: Mapped[bool] = mapped_column(
        server_default=text("false"),
        comment="The candidate finished or skipped the explanations",
    )


class TestAnswer(AuditedBase):
    """The saved answer to one test question."""

    __test__ = False
    __tablename__ = "test_answer"
    __table_args__ = (
        Index(
            "uq_test_answer_attempt_id_question_id",
            "attempt_id",
            "question_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Answers of the online test"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), comment="Try"
    )
    question_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("test_question.id"),
        index=True,
        comment="Question",
    )
    value: Mapped[Any] = mapped_column(
        JSONB,
        comment='{"option": 1}, {"text": ""} or {"language": "", "code": ""}',
    )
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), comment="Last saved"
    )


class Mark(AuditedBase):
    """0 to 100 for one answer."""

    __tablename__ = "mark"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_mark_score"),
        CheckConstraint(
            "marked_by IN ('key', 'tests', 'ai', 'person')",
            name="ck_mark_marked_by_allowed",
        ),
        CheckConstraint(
            "num_nonnulls(question_id, turn_id, criterion) = 1",
            name="ck_mark_one_answer",
        ),
        CheckConstraint("criterion >= 0", name="ck_mark_criterion"),
        Index(
            "uq_mark_attempt_id_criterion",
            "attempt_id",
            "criterion",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND criterion IS NOT NULL"),
        ),
        Index(
            "uq_mark_attempt_id_question_id",
            "attempt_id",
            "question_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND question_id IS NOT NULL"),
        ),
        Index(
            "uq_mark_attempt_id_turn_id",
            "attempt_id",
            "turn_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND turn_id IS NOT NULL"),
        ),
        {"comment": "Marks for single answers"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), comment="Try"
    )
    question_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("test_question.id"),
        index=True,
        comment="Test question, or empty",
    )
    turn_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_turn.id"),
        index=True,
        comment="Interview question, or empty",
    )
    # The scoring guide cannot change after the first application, so its order is safe
    criterion: Mapped[int | None] = mapped_column(
        Integer, comment="Line of the round's scoring guide, from 0, or empty"
    )
    score: Mapped[int | None] = mapped_column(
        Integer, comment="0 to 100; empty when a person must mark it"
    )
    marked_by: Mapped[str] = mapped_column(
        String(20), comment="key / tests / ai / person"
    )
    reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why this mark"
    )
    quote: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Exact words from the answer"
    )
    covered_points: Mapped[list[str] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="Expected points the answer covers, from AI. Empty: not checked",
    )
    missed_points: Mapped[list[str] | None] = mapped_column(
        JSONB(none_as_null=True), comment="Expected points that are missing, from AI"
    )
    first_score: Mapped[int | None] = mapped_column(
        Integer, comment="The first value, kept when a person changes the mark"
    )
    first_marked_by: Mapped[str | None] = mapped_column(
        String(20), comment="Who gave the first value"
    )
    changed_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who changed"
    )
    changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When a person changed it"
    )


class AttemptWarning(AuditedBase):
    """Something the browser noticed. It is not proof of cheating."""

    __tablename__ = "attempt_warning"
    __table_args__ = (
        CheckConstraint(
            "type IN ('left_screen', 'other_window', 'closed_full_screen', 'copied', "
            "'pasted', 'no_face', 'many_faces')",
            name="ck_attempt_warning_type_allowed",
        ),
        CheckConstraint(
            "review IN ('concern', 'no_problem', 'not_sure')",
            name="ck_attempt_warning_review_allowed",
        ),
        Index(
            "uq_attempt_warning_attempt_id_client_id",
            "attempt_id",
            "client_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "What the browser noticed during a step"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), comment="Try"
    )
    client_id: Mapped[str] = mapped_column(
        String(64), comment="Created in the browser, stops duplicates"
    )
    type: Mapped[str] = mapped_column(String(20), comment="What was noticed")
    happened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When, kept inside the attempt's time"
    )
    seconds: Mapped[int | None] = mapped_column(Integer, comment="How long")
    characters: Mapped[int | None] = mapped_column(
        Integer, comment="How many were copied or pasted; never the text"
    )
    place: Mapped[str] = mapped_column(
        String(120), server_default=text("''"), comment="Such as Question 3"
    )
    explanation: Mapped[str | None] = mapped_column(
        String(300), comment="The candidate's words"
    )
    review: Mapped[str | None] = mapped_column(
        String(20), comment="concern / no_problem / not_sure; empty until checked"
    )
    review_note: Mapped[str | None] = mapped_column(Text, comment="The team's note")
    reviewed_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who checked"
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it was checked"
    )


class SecondTry(AuditedBase):
    """A person lets a candidate take one step again."""

    __tablename__ = "second_try"
    __table_args__ = (
        Index(
            "uq_second_try_application_id_step_id_open",
            "application_id",
            "step_id",
            unique=True,
            postgresql_where=text("used_at IS NULL AND deleted_at IS NULL"),
        ),
        {"comment": "Offers to take a step again"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), index=True, comment="Whose"
    )
    step_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign_step.id"), index=True, comment="Step"
    )
    offered_by: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who offered"
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the new attempt started"
    )
