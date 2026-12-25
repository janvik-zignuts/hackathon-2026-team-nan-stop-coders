from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Campaign(AuditedBase):
    __tablename__ = "campaign"
    __table_args__ = (
        UniqueConstraint("id", "organisation_id", name="uq_campaign_id_organisation"),
        CheckConstraint(
            "status IN ('draft', 'open', 'paused', 'closed')",
            name="ck_campaign_status_allowed",
        ),
        CheckConstraint(
            "first_round_access IN ('open', 'manual')",
            name="ck_campaign_first_round_access_allowed",
        ),
        Index("ix_campaign_organisation_id_status", "organisation_id", "status"),
        {"comment": 'One job. Shown as "Job" on screen'},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    name: Mapped[str] = mapped_column(String(200), comment="Job name in the list")
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'draft'"),
        comment="draft / open / paused / closed",
    )
    starts_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Opening date"
    )
    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Closing date"
    )
    public_slug: Mapped[str | None] = mapped_column(
        String(200), unique=True, comment="Public apply link (Phase 2)"
    )
    first_round_access: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'open'"),
        comment="Whether round 1 opens at once",
    )
    template_key: Mapped[str] = mapped_column(
        String(40),
        server_default=text("'blank'"),
        comment="Starting template (Phase 2)",
    )
    duplicated_from: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign.id"),
        index=True,
        comment="Job it was copied from",
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it was opened"
    )
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="Set at the first invite; criteria and weights cannot change after this",
    )
    page_content: Mapped[Any] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), comment="Public page text (Phase 2)"
    )
    is_sample: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), comment="Marks sample data"
    )
    assessment_template_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("assessment_template.id"),
        index=True,
        comment="Template assigned to this job",
    )


class JobRequirement(AuditedBase):
    __tablename__ = "job_requirement"
    __table_args__ = (
        CheckConstraint(
            "field IN ('it', 'management', 'law', 'commerce', 'marketing_sales', 'design', 'engineering', 'education', 'healthcare')",
            name="ck_job_requirement_field_allowed",
        ),
        CheckConstraint(
            "experience_level IN ('fresher', 'junior', 'mid', 'senior', '')",
            name="ck_job_requirement_experience_level_allowed",
        ),
        {"comment": "Details of the job"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), unique=True, comment="The job"
    )
    title: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="Job title"
    )
    field: Mapped[str] = mapped_column(
        String(40), comment="One of the nine fields in the allowed values sheet"
    )
    description: Mapped[str] = mapped_column(
        Text,
        server_default=text("''"),
        comment="Job description text, pasted or read from the file",
    )
    location: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="Job location"
    )
    min_experience: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Minimum years of experience"
    )
    experience_level: Mapped[str] = mapped_column(
        String(20),
        server_default=text("''"),
        comment="fresher / junior / mid / senior (blank if not set)",
    )
    openings: Mapped[int] = mapped_column(
        Integer, server_default=text("1"), comment="Number of positions"
    )
    file_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("file_asset.id"),
        index=True,
        comment="Uploaded job description; empty when the text was pasted",
    )


class JobSkill(AuditedBase):
    __tablename__ = "job_skill"
    __table_args__ = (
        CheckConstraint("kind IN ('skill', 'topic')", name="ck_job_skill_kind_allowed"),
        CheckConstraint(
            "source IN ('manual', 'ai')", name="ck_job_skill_source_allowed"
        ),
        Index(
            "uq_job_skill_campaign_id_kind_name",
            "campaign_id",
            "kind",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Skills and topics for the job"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="The job"
    )
    name: Mapped[str] = mapped_column(String(200), comment="Skill or topic name")
    kind: Mapped[str] = mapped_column(
        String(20), server_default=text("'skill'"), comment="skill / topic"
    )
    required: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), comment="Must have, or nice to have"
    )
    source: Mapped[str] = mapped_column(
        String(20), server_default=text("'manual'"), comment="manual / ai"
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order"
    )


class SetupDraft(AuditedBase):
    __tablename__ = "setup_draft"
    __table_args__ = (
        CheckConstraint(
            "part IN ('skills', 'rounds', 'questions', 'rubric')",
            name="ck_setup_draft_part_allowed",
        ),
        CheckConstraint(
            "source IN ('manual', 'ai')", name="ck_setup_draft_source_allowed"
        ),
        CheckConstraint(
            "status IN ('empty', 'creating', 'ready', 'approved', 'failed')",
            name="ck_setup_draft_status_allowed",
        ),
        Index(
            "uq_setup_draft_campaign_id_part",
            "campaign_id",
            "part",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "AI drafts waiting for approval"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="The job"
    )
    part: Mapped[str] = mapped_column(
        String(20), comment="skills / rounds / questions / rubric"
    )
    ai_output: Mapped[Any | None] = mapped_column(
        JSONB, comment="AI suggestion in a checked format"
    )
    source: Mapped[str] = mapped_column(
        String(20), server_default=text("'manual'"), comment="manual / ai"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'empty'"),
        comment="empty / creating / ready / approved / failed",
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
