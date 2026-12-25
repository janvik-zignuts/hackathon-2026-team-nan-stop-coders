from datetime import datetime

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


class InterviewTurn(AuditedBase):
    """One question of an interview and its answer."""

    __tablename__ = "interview_turn"
    __table_args__ = (
        CheckConstraint(
            "asked_by IN ('hr', 'domain', 'manager', 'technical', 'culture')",
            name="ck_interview_turn_asked_by_allowed",
        ),
        CheckConstraint(
            "kind IN ('question', 'follow_up', 'own_answer')",
            name="ck_interview_turn_kind_allowed",
        ),
        CheckConstraint(
            "origin IN ('predefined', 'dynamic', 'follow_up', 'clarification', "
            "'verification')",
            name="ck_interview_turn_origin_allowed",
        ),
        CheckConstraint(
            "status IN ('asked', 'answered', 'unanswered')",
            name="ck_interview_turn_status_allowed",
        ),
        Index(
            "uq_interview_turn_attempt_id_position",
            "attempt_id",
            "position",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "uq_interview_turn_attempt_id_request_id",
            "attempt_id",
            "request_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Questions and answers of an interview, written or by voice"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("attempt.id"), comment="Try"
    )
    position: Mapped[int] = mapped_column(Integer, comment="Order, from 0")
    question_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_question.id"),
        index=True,
        comment="Must-ask question. Empty for one about the resume or own test answer",
    )
    test_question_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("test_question.id"),
        index=True,
        comment="own_answer: the test question it is about",
    )
    candidate_question_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("candidate_question.id"),
        index=True,
        comment="The question about the candidate's resume, or empty",
    )
    asked_by: Mapped[str] = mapped_column(
        String(20), comment="hr / domain / manager / technical / culture"
    )
    kind: Mapped[str] = mapped_column(
        String(20), comment="question / follow_up / own_answer"
    )
    parent_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_turn.id"),
        index=True,
        comment="follow_up: the question it belongs to",
    )
    # Typed as always set, like `attempt.step_id`: only empty without a campaign
    skill_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_skill.id"),
        nullable=True,
        index=True,
        comment="Skill. Empty for an interview without a campaign",
    )
    skill_name: Mapped[str] = mapped_column(
        String(200),
        server_default=text("''"),
        comment="Skill as the voice interview used it",
    )
    origin: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'predefined'"),
        comment="predefined / dynamic / follow_up / clarification / verification",
    )
    agent_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), comment="Interviewer in the plan of the voice interview"
    )
    context_ref: Mapped[str] = mapped_column(
        String(200),
        server_default=text("''"),
        comment="What the question is based on",
    )
    status: Mapped[str | None] = mapped_column(
        String(20),
        comment="asked / answered / unanswered. Empty for a written interview",
    )
    body: Mapped[str] = mapped_column(Text, comment="The question as asked")
    answer: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="The answer; empty when skipped"
    )
    asked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), comment="When asked"
    )
    answered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When answered or skipped"
    )
    request_id: Mapped[str | None] = mapped_column(
        String(64), comment="A repeated send does not add a second answer"
    )


class CandidateQuestion(AuditedBase):
    """An interview question for one person, about their resume."""

    __tablename__ = "candidate_question"
    __table_args__ = (
        CheckConstraint(
            "asked_by IN ('hr', 'domain', 'manager', 'technical', 'culture')",
            name="ck_candidate_question_asked_by_allowed",
        ),
        Index(
            "ix_candidate_question_application_id_step_id_position",
            "application_id",
            "step_id",
            "position",
        ),
        {"comment": "Interview questions about the resume of one candidate"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), comment="Candidate and job"
    )
    step_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_step.id"),
        index=True,
        comment="Interview round",
    )
    skill_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_skill.id"),
        index=True,
        comment="An approved skill of the job",
    )
    file_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("file_asset.id"),
        index=True,
        comment="The resume it was made from",
    )
    asked_by: Mapped[str] = mapped_column(
        String(20), comment="hr / domain / manager / technical / culture"
    )
    body: Mapped[str] = mapped_column(Text, comment="The question")
    follow_up: Mapped[str] = mapped_column(
        Text, comment="Asked at most once after the answer"
    )
    expected_points: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="What a good answer covers"
    )
    resume_quote: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="The resume line it is about"
    )
    edited_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="A person last changed it. Empty: all from AI"
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order in the interview"
    )


class InterviewWindow(AuditedBase):
    """When a candidate can join the interview."""

    __tablename__ = "interview_window"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ck_interview_window_order"),
        {"comment": "When a candidate can join the interview"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        unique=True,
        comment="One window for each application",
    )
    step_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_step.id"),
        index=True,
        comment="Interview round it is for. A later interview replaces it",
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), comment="From")
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), comment="Until")
    time_zone: Mapped[str] = mapped_column(
        String(64),
        server_default=text("'Asia/Kolkata'"),
        comment="IANA timezone shown to the candidate",
    )
    new_time_request: Mapped[str | None] = mapped_column(
        Text, comment="The candidate's words; empty again when answered"
    )
