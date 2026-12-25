from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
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
