from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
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


class Job(AuditedBase):
    """One position of a company. Several campaigns can hire for the same job."""

    __tablename__ = "job"
    __table_args__ = (
        CheckConstraint(
            "employment_type IN ('full_time', 'part_time', 'contract', 'internship')",
            name="ck_job_employment_type_allowed",
        ),
        CheckConstraint(
            "status IN ('draft', 'active', 'closed')", name="ck_job_status_allowed"
        ),
        CheckConstraint("openings >= 1", name="ck_job_openings_positive"),
        CheckConstraint("experience_min >= 0", name="ck_job_experience_min"),
        CheckConstraint(
            "experience_min <= experience_max", name="ck_job_experience_order"
        ),
        # Other tables link to both columns, so a job never crosses organisations
        UniqueConstraint("id", "organisation_id", name="uq_job_id_organisation_id"),
        Index("ix_job_organisation_id_status", "organisation_id", "status"),
        {"comment": "Positions a company hires for"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    title: Mapped[str] = mapped_column(
        String(255), server_default=text("''"), comment="Empty only while a draft"
    )
    description: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Plain text, never shown as HTML"
    )
    industry: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="Such as Healthcare or Retail"
    )
    requirements: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="What a person must have"
    )
    department: Mapped[str] = mapped_column(
        String(100), server_default=text("''"), comment="Department"
    )
    employment_type: Mapped[str | None] = mapped_column(
        String(30), comment="full_time / part_time / contract / internship"
    )
    experience_min: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 1), comment="Fewest years of experience"
    )
    experience_max: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 1), comment="Most years of experience"
    )
    openings: Mapped[int] = mapped_column(
        Integer, server_default=text("1"), comment="How many people to hire"
    )
    status: Mapped[str] = mapped_column(
        String(30), server_default=text("'draft'"), comment="draft / active / closed"
    )


class JobSkill(AuditedBase):
    """A skill a job needs. Resumes of people added without a campaign match these.

    A campaign has its own skills for each of its jobs, in `campaign_skill`.
    """

    __tablename__ = "job_skill"
    __table_args__ = (
        ForeignKeyConstraint(
            ["job_id", "organisation_id"],
            ["job.id", "job.organisation_id"],
            name="fk_job_skill_job_id_organisation_id",
        ),
        CheckConstraint(
            "need IN ('required', 'preferred')", name="ck_job_skill_need_allowed"
        ),
        # Also the index for finding the skills of a job
        Index(
            "uq_job_skill_job_id_name",
            "job_id",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Skills of a job, for people added without a campaign"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    job_id: Mapped[str] = mapped_column(String(ID_LENGTH), comment="Job")
    name: Mapped[str] = mapped_column(String(120), comment="Skill name")
    need: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'required'"),
        comment="required / preferred. A required skill counts twice in the match",
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order on screen"
    )
