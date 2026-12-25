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

from src.campaigns.models import link_to_campaign_job
from src.models import ID_LENGTH, AuditedBase


class TestQuestion(AuditedBase):
    """A question of the online test. A draft until a person approves it."""

    # Pytest would otherwise take this class for a test
    __test__ = False
    __tablename__ = "test_question"
    __table_args__ = (
        CheckConstraint(
            "type IN ('choice', 'written', 'case', 'code')",
            name="ck_test_question_type_allowed",
        ),
        CheckConstraint(
            "source IN ('ai', 'person', 'bank')", name="ck_test_question_source_allowed"
        ),
        CheckConstraint("marks BETWEEN 1 AND 100", name="ck_test_question_marks"),
        link_to_campaign_job("test_question"),
        Index(
            "ix_test_question_campaign_job_id_position", "campaign_job_id", "position"
        ),
        {"comment": "Questions of the online test"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="Campaign"
    )
    campaign_job_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="Job of the campaign"
    )
    step_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_step.id"),
        index=True,
        comment="Round it belongs to. Empty only for old questions without a round",
    )
    skill_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign_skill.id"), index=True, comment="Skill"
    )
    type: Mapped[str] = mapped_column(
        String(20), comment="choice / written / case / code"
    )
    body: Mapped[str] = mapped_column(Text, comment="The question")
    marks: Mapped[int] = mapped_column(Integer, comment="Weight inside the test")
    options: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="choice: the options"
    )
    correct_option: Mapped[int | None] = mapped_column(
        Integer, comment="choice: index of the answer. Never sent to a candidate"
    )
    expected_points: Mapped[list[str]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="What a good answer covers. Never sent to a candidate",
    )
    code: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="code: {starter: {language: code}, sample_tests: [{input, output}], "
        "hidden_tests: [{input, output}]}. Hidden tests never go to a candidate",
    )
    source: Mapped[str] = mapped_column(
        String(20), server_default=text("'person'"), comment="ai / person / bank"
    )
    approved_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who approved"
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Empty while a draft"
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order in the test"
    )


class InterviewQuestion(AuditedBase):
    """A question of an AI interview, approved together with its round."""

    __tablename__ = "interview_question"
    __table_args__ = (
        CheckConstraint(
            "asked_by IN ('hr', 'domain', 'manager', 'technical', 'culture')",
            name="ck_interview_question_asked_by_allowed",
        ),
        CheckConstraint(
            "source IN ('ai', 'person')", name="ck_interview_question_source_allowed"
        ),
        CheckConstraint(
            "difficulty IN ('easy', 'medium', 'hard')",
            name="ck_interview_question_difficulty_allowed",
        ),
        CheckConstraint(
            "answer_seconds BETWEEN 30 AND 300",
            name="ck_interview_question_answer_seconds",
        ),
        link_to_campaign_job("interview_question"),
        Index(
            "ix_interview_question_campaign_job_id_position",
            "campaign_job_id",
            "position",
        ),
        {"comment": "Questions of the AI interview"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="Campaign"
    )
    campaign_job_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="Job of the campaign"
    )
    step_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_step.id"),
        index=True,
        comment="Round it belongs to. Empty only for old questions without a round",
    )
    skill_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign_skill.id"), index=True, comment="Skill"
    )
    asked_by: Mapped[str] = mapped_column(
        String(20), comment="hr / domain / manager / technical / culture"
    )
    body: Mapped[str] = mapped_column(Text, comment="The question")
    follow_up: Mapped[str] = mapped_column(
        Text,
        server_default=text("'Can you give one example?'"),
        comment="Asked at most once after the answer",
    )
    expected_points: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="What a good answer covers"
    )
    difficulty: Mapped[str] = mapped_column(
        String(20), server_default=text("'medium'"), comment="easy / medium / hard"
    )
    answer_seconds: Mapped[int | None] = mapped_column(
        Integer, comment="After this time no follow-up is asked. Empty: standard"
    )
    source: Mapped[str] = mapped_column(
        String(20), server_default=text("'person'"), comment="ai / person"
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order on screen"
    )


class SavedQuestion(AuditedBase):
    """A test question kept for later campaigns of the organisation."""

    __tablename__ = "saved_question"
    __table_args__ = (
        CheckConstraint(
            "type IN ('choice', 'written', 'case', 'code')",
            name="ck_saved_question_type_allowed",
        ),
        Index("ix_saved_question_organisation_id_type", "organisation_id", "type"),
        {"comment": "Questions an organisation can reuse"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    type: Mapped[str] = mapped_column(
        String(20), comment="choice / written / case / code"
    )
    skill: Mapped[str] = mapped_column(String(120), comment="Skill name")
    body: Mapped[str] = mapped_column(Text, comment="The question")
    data: Mapped[Any] = mapped_column(
        JSONB, comment="marks, options, correct_option, expected_points, code"
    )
