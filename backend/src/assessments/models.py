from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class AssessmentTemplate(AuditedBase):
    __tablename__ = "assessment_template"
    __table_args__ = ({"comment": "Reusable set of rounds"},)

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    name: Mapped[str] = mapped_column(String(200), comment="Template name")
    data: Mapped[Any] = mapped_column(
        JSONB,
        comment="Rounds, skills, time limits and weights; copied to the job when assigned",
    )


class Rubric(AuditedBase):
    __tablename__ = "rubric"
    __table_args__ = (
        Index(
            "uq_rubric_campaign_id_version",
            "campaign_id",
            "version",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Scoring criteria for a job, by version"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="The job"
    )
    version: Mapped[int] = mapped_column(
        Integer, server_default=text("1"), comment="Goes up when the criteria change"
    )


class RubricCriterion(AuditedBase):
    __tablename__ = "rubric_criterion"
    __table_args__ = (
        CheckConstraint(
            "weight BETWEEN 0 AND 100", name="ck_rubric_criterion_weight_range"
        ),
        Index(
            "uq_rubric_criterion_rubric_id_skill",
            "rubric_id",
            text("lower(skill)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "One skill in the scoring criteria"},
    )

    rubric_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("rubric.id"), index=True, comment="The rubric"
    )
    skill: Mapped[str] = mapped_column(String(200), comment="Skill being scored")
    description: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="What good looks like"
    )
    weight: Mapped[int] = mapped_column(
        Integer, comment="All weights in one rubric total 100"
    )
    levels: Mapped[Any] = mapped_column(JSONB, comment="Meaning of each level, 1 to 5")
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order"
    )


class CampaignRound(AuditedBase):
    __tablename__ = "campaign_round"
    __table_args__ = (
        UniqueConstraint(
            "id", "organisation_id", name="uq_campaign_round_id_organisation"
        ),
        ForeignKeyConstraint(
            ["campaign_id", "organisation_id"],
            ["campaign.id", "campaign.organisation_id"],
            name="fk_campaign_round_campaign_same_organisation",
        ),
        CheckConstraint(
            "weight BETWEEN 0 AND 100", name="ck_campaign_round_weight_range"
        ),
        CheckConstraint(
            "duration_minutes > 0", name="ck_campaign_round_duration_minutes_range"
        ),
        CheckConstraint(
            "type IN ('interview', 'group_discussion', 'practical')",
            name="ck_campaign_round_type_allowed",
        ),
        Index(
            "uq_campaign_round_campaign_id_position",
            "campaign_id",
            "position",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "One round of a job"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="The job"
    )
    type: Mapped[str] = mapped_column(
        String(20), comment="interview / group_discussion / practical"
    )
    name: Mapped[str] = mapped_column(String(200), comment="Round name")
    position: Mapped[int] = mapped_column(Integer, comment="Order")
    weight: Mapped[int] = mapped_column(
        Integer, comment="All round weights in one job total 100"
    )
    duration_minutes: Mapped[int] = mapped_column(
        Integer, server_default=text("30"), comment="Time limit for this round"
    )
    pass_mark: Mapped[int | None] = mapped_column(
        Integer, comment="Guide only; never rejects anyone"
    )
    config: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="Extra settings for this round type",
    )


class Assessment(AuditedBase):
    __tablename__ = "assessment"
    __table_args__ = ({"comment": "Question set for one round"},)

    round_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_round.id"),
        unique=True,
        comment="The round",
    )
    title: Mapped[str] = mapped_column(
        String(200), comment="Title shown to the candidate"
    )
    instructions: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Instructions for the candidate"
    )
    random_choice_count: Mapped[int | None] = mapped_column(
        Integer, comment="How many random questions to give (Phase 2)"
    )


class Question(AuditedBase):
    __tablename__ = "question"
    __table_args__ = (
        CheckConstraint(
            "type IN ('interview', 'written', 'case_study', 'choice', 'coding')",
            name="ck_question_type_allowed",
        ),
        CheckConstraint(
            "difficulty IN ('easy', 'medium', 'hard')",
            name="ck_question_difficulty_allowed",
        ),
        CheckConstraint(
            "status IN ('draft', 'approved', 'removed')",
            name="ck_question_status_allowed",
        ),
        CheckConstraint(
            "source IN ('manual', 'ai')", name="ck_question_source_allowed"
        ),
        {"comment": "Questions and tasks"},
    )

    assessment_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("assessment.id"),
        index=True,
        comment="The question set",
    )
    type: Mapped[str] = mapped_column(
        String(20), comment="interview / written / case_study / choice / coding"
    )
    body: Mapped[str] = mapped_column(Text, comment="The question or task")
    passage: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Case study or background text"
    )
    options: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="Choices, for choice questions",
    )
    correct_option: Mapped[int | None] = mapped_column(
        Integer, comment="Correct choice; never sent to the candidate"
    )
    explanation: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Explanation for the reviewer"
    )
    expected_points: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="Scoring guide; never sent to the candidate",
    )
    coding: Mapped[Any] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), comment="Coding setup (Phase 2)"
    )
    skill: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="Skill it tests"
    )
    difficulty: Mapped[str] = mapped_column(
        String(20), server_default=text("'medium'"), comment="easy / medium / hard"
    )
    marks: Mapped[int] = mapped_column(
        Integer, server_default=text("5"), comment="Highest marks"
    )
    status: Mapped[str] = mapped_column(
        String(20), server_default=text("'draft'"), comment="draft / approved / removed"
    )
    source: Mapped[str] = mapped_column(
        String(20), server_default=text("'manual'"), comment="manual / ai"
    )
    approved_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("app_user.id"),
        index=True,
        comment="Who approved it",
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it was approved"
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order"
    )


class RoundAttempt(AuditedBase):
    __tablename__ = "round_attempt"
    __table_args__ = (
        ForeignKeyConstraint(
            ["application_id", "organisation_id"],
            ["application.id", "application.organisation_id"],
            name="fk_round_attempt_application_same_organisation",
        ),
        ForeignKeyConstraint(
            ["round_id", "organisation_id"],
            ["campaign_round.id", "campaign_round.organisation_id"],
            name="fk_round_attempt_round_same_organisation",
        ),
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_round_attempt_score_range"),
        CheckConstraint(
            "status IN ('in_progress', 'submitted', 'scoring', 'scored', 'failed')",
            name="ck_round_attempt_status_allowed",
        ),
        CheckConstraint(
            "submitted_by IN ('candidate', 'timer', '')",
            name="ck_round_attempt_submitted_by_allowed",
        ),
        Index(
            "uq_round_attempt_application_id_round_id_number",
            "application_id",
            "round_id",
            "number",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "One candidate doing one round"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="The candidate's application",
    )
    round_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_round.id"),
        index=True,
        comment="The round",
    )
    number: Mapped[int] = mapped_column(
        Integer, server_default=text("1"), comment="Attempt number"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'in_progress'"),
        comment="in_progress / submitted / scoring / scored / failed",
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        comment="Start time, set by the backend",
    )
    deadline_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Time limit, set by the backend"
    )
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it was submitted"
    )
    submitted_by: Mapped[str] = mapped_column(
        String(20),
        server_default=text("''"),
        comment="candidate / timer (blank before submitting)",
    )
    needs_manual: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("false"),
        comment="AI could not score it, so a person must",
    )
    score: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), comment="Round score, 0 to 100"
    )


class AttemptQuestion(AuditedBase):
    __tablename__ = "attempt_question"
    __table_args__ = (
        Index(
            "uq_attempt_question_attempt_id_question_id",
            "attempt_id",
            "question_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Questions given in one attempt"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("round_attempt.id"),
        index=True,
        comment="The attempt",
    )
    question_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("question.id"), index=True, comment="The question"
    )
    position: Mapped[int] = mapped_column(Integer, comment="Order")


class Answer(AuditedBase):
    __tablename__ = "answer"
    __table_args__ = (
        Index(
            "uq_answer_attempt_id_question_id",
            "attempt_id",
            "question_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Candidate answers"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("round_attempt.id"),
        index=True,
        comment="The attempt",
    )
    question_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("question.id"), index=True, comment="The question"
    )
    value: Mapped[Any] = mapped_column(JSONB, comment="The answer")
    version: Mapped[int] = mapped_column(
        Integer, server_default=text("1"), comment="Goes up on each save"
    )
    saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), comment="Last saved"
    )


class AnswerScore(AuditedBase):
    __tablename__ = "answer_score"
    __table_args__ = (
        CheckConstraint(
            "score BETWEEN 0 AND max_score", name="ck_answer_score_score_range"
        ),
        CheckConstraint("btrim(reason) <> ''", name="ck_answer_score_reason_not_blank"),
        CheckConstraint(
            "source IN ('ai', 'manual', 'system')",
            name="ck_answer_score_source_allowed",
        ),
        Index(
            "uq_answer_score_attempt_id_question_id",
            "attempt_id",
            "question_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Score for one answer"},
    )

    attempt_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("round_attempt.id"),
        index=True,
        comment="The attempt",
    )
    question_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("question.id"), index=True, comment="The question"
    )
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), comment="Score given")
    max_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), comment="Highest possible score"
    )
    source: Mapped[str] = mapped_column(String(20), comment="ai / manual / system")
    reason: Mapped[str] = mapped_column(
        Text, comment="Why this score was given; cannot be blank"
    )
    evidence: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Quote from the answer"
    )
    original_score: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), comment="AI score before a person changed it (Phase 2)"
    )
    original_source: Mapped[str | None] = mapped_column(
        String(20), comment="Source of the original score (Phase 2)"
    )
