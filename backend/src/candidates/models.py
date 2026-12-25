from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Candidate(AuditedBase):
    __tablename__ = "candidate"
    __table_args__ = (
        UniqueConstraint("id", "organisation_id", name="uq_candidate_id_organisation"),
        CheckConstraint(
            "marks_percent BETWEEN 0 AND 100", name="ck_candidate_marks_percent_range"
        ),
        Index(
            "uq_candidate_organisation_id_email",
            "organisation_id",
            sql_text("lower(email)"),
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        Index(
            "ix_candidate_organisation_id_created_at", "organisation_id", "created_at"
        ),
        {"comment": "People being assessed"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    name: Mapped[str] = mapped_column(String(200), comment="Full name")
    email: Mapped[str] = mapped_column(String(200), comment="Saved in small letters")
    phone: Mapped[str] = mapped_column(
        String(40), server_default=sql_text("''"), comment="Phone number"
    )
    location: Mapped[str] = mapped_column(
        String(200), server_default=sql_text("''"), comment="City"
    )
    degree: Mapped[str] = mapped_column(
        String(200), server_default=sql_text("''"), comment="Highest degree"
    )
    graduation_year: Mapped[int | None] = mapped_column(
        Integer, comment="Year of graduation"
    )
    marks_percent: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), comment="Marks, 0 to 100"
    )
    experience_years: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 1), comment="Years of experience"
    )
    reuse_allowed: Mapped[bool] = mapped_column(
        Boolean,
        server_default=sql_text("false"),
        comment="Candidate agreed to be considered for other jobs",
    )
    is_sample: Mapped[bool] = mapped_column(
        Boolean, server_default=sql_text("false"), comment="Marks sample data"
    )


class Application(AuditedBase):
    __tablename__ = "application"
    __table_args__ = (
        UniqueConstraint(
            "id", "organisation_id", name="uq_application_id_organisation"
        ),
        ForeignKeyConstraint(
            ["campaign_id", "organisation_id"],
            ["campaign.id", "campaign.organisation_id"],
            name="fk_application_campaign_same_organisation",
        ),
        ForeignKeyConstraint(
            ["candidate_id", "organisation_id"],
            ["candidate.id", "candidate.organisation_id"],
            name="fk_application_candidate_same_organisation",
        ),
        CheckConstraint(
            "stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_application_stage_allowed",
        ),
        CheckConstraint(
            "added_by IN ('recruiter', 'candidate')",
            name="ck_application_added_by_allowed",
        ),
        CheckConstraint(
            "eligibility IN ('not_checked', 'eligible', 'not_eligible')",
            name="ck_application_eligibility_allowed",
        ),
        Index(
            "uq_application_campaign_id_candidate_id",
            "campaign_id",
            "candidate_id",
            unique=True,
            postgresql_where=sql_text("deleted_at IS NULL"),
        ),
        Index("ix_application_organisation_id_stage", "organisation_id", "stage"),
        Index("ix_application_campaign_id_stage", "campaign_id", "stage"),
        {"comment": "One candidate for one job"},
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
    candidate_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("candidate.id"),
        index=True,
        comment="The candidate",
    )
    stage: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'added'"),
        comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
    )
    version: Mapped[int] = mapped_column(
        Integer,
        server_default=sql_text("1"),
        comment="Stops two people overwriting each other",
    )
    unlocked_position: Mapped[int] = mapped_column(
        Integer,
        server_default=sql_text("0"),
        comment="Highest round the candidate can open",
    )
    added_by: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'recruiter'"),
        comment="recruiter / candidate",
    )
    extra_minutes: Mapped[int] = mapped_column(
        Integer, server_default=sql_text("0"), comment="Extra time allowed"
    )
    text_only: Mapped[bool] = mapped_column(
        Boolean,
        server_default=sql_text("false"),
        comment="Candidate types instead of speaking",
    )
    disabled_checks: Mapped[Any] = mapped_column(
        JSONB,
        server_default=sql_text("'[]'::jsonb"),
        comment="Proctoring checks turned off (Phase 2)",
    )
    marked_for_review: Mapped[bool] = mapped_column(
        Boolean, server_default=sql_text("false"), comment="Needs a person to look"
    )
    eligibility: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'not_checked'"),
        comment="not_checked / eligible / not_eligible",
    )
    eligibility_note: Mapped[str] = mapped_column(
        Text,
        server_default=sql_text("''"),
        comment="Reason for the eligibility result (Phase 2)",
    )
    is_sample: Mapped[bool] = mapped_column(
        Boolean, server_default=sql_text("false"), comment="Marks sample data"
    )


class ResumeMatch(AuditedBase):
    __tablename__ = "resume_match"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 100", name="ck_resume_match_score_range"),
        CheckConstraint(
            "status IN ('waiting', 'running', 'ready', 'failed')",
            name="ck_resume_match_status_allowed",
        ),
        CheckConstraint(
            "source IN ('ai', 'manual', '')", name="ck_resume_match_source_allowed"
        ),
        {"comment": "AI result from the resume"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        unique=True,
        comment="The candidate's application",
    )
    file_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("file_asset.id"),
        index=True,
        comment="Resume file",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'waiting'"),
        comment="waiting / running / ready / failed",
    )
    text: Mapped[str] = mapped_column(
        Text, server_default=sql_text("''"), comment="Text read from the resume"
    )
    score: Mapped[int | None] = mapped_column(
        Integer, comment="Match, 0 to 100; advice only"
    )
    items: Mapped[Any] = mapped_column(
        JSONB,
        server_default=sql_text("'[]'::jsonb"),
        comment="Each job skill with its result and reason",
    )
    source: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("''"),
        comment="ai / manual (blank while waiting)",
    )
    model: Mapped[str] = mapped_column(
        String(200), server_default=sql_text("''"), comment="AI model used"
    )
    prompt_version: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("''"),
        comment="Version of the AI instructions",
    )
    summary: Mapped[str] = mapped_column(
        Text, server_default=sql_text("''"), comment="Short summary of the match"
    )
    skills: Mapped[Any] = mapped_column(
        JSONB,
        server_default=sql_text("'[]'::jsonb"),
        comment="Skills found in the resume",
    )
    gaps: Mapped[Any] = mapped_column(
        JSONB,
        server_default=sql_text("'[]'::jsonb"),
        comment="Required skills that are missing or weak",
    )


class ApplicationStageEvent(AuditedBase):
    __tablename__ = "application_stage_event"
    __table_args__ = (
        CheckConstraint(
            "from_stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_application_stage_event_from_stage_allowed",
        ),
        CheckConstraint(
            "to_stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_application_stage_event_to_stage_allowed",
        ),
        CheckConstraint(
            "actor_type IN ('person', 'system', 'candidate')",
            name="ck_application_stage_event_actor_type_allowed",
        ),
        {"comment": "History of status changes"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="The candidate's application",
    )
    from_stage: Mapped[str | None] = mapped_column(
        String(20),
        comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
    )
    to_stage: Mapped[str] = mapped_column(
        String(20),
        comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
    )
    actor_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("app_user.id"),
        index=True,
        comment="Person who changed it",
    )
    actor_type: Mapped[str] = mapped_column(
        String(20),
        server_default=sql_text("'person'"),
        comment="person / system / candidate",
    )
    reason: Mapped[str] = mapped_column(
        Text, server_default=sql_text("''"), comment="Why it changed"
    )
