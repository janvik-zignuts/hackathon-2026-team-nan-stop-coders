from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class ResumeReading(AuditedBase):
    """A resume read by AI before the person is added, to fill the form for HR."""

    __tablename__ = "resume_reading"
    __table_args__ = (
        CheckConstraint(
            "status IN ('waiting', 'ready', 'unreadable', 'failed')",
            name="ck_resume_reading_status_allowed",
        ),
        # A file belongs to one person, so a reading is used at most once
        Index(
            "uq_resume_reading_application_id",
            "application_id",
            unique=True,
            postgresql_where=text("application_id IS NOT NULL AND deleted_at IS NULL"),
        ),
        Index("ix_resume_reading_organisation_id", "organisation_id"),
        {"comment": "Resumes read by AI before the person is added"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    file_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("file_asset.id"), comment="The stored resume"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'waiting'"),
        comment="waiting / ready / unreadable / failed",
    )
    text_content: Mapped[str] = mapped_column(
        Text,
        server_default=text("''"),
        comment="Text of the file, reused for the skill match. Empty when scanned",
    )
    fields: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="What was read: name, email, phone, city, experience, role, company, "
        "links and skills",
    )
    is_simulated: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Read without AI, in demo mode"
    )
    application_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        comment="The person added with this resume. Empty until then",
    )


class ApplicationProfile(AuditedBase):
    """Details HR gives for a person added to a job without a campaign."""

    __tablename__ = "application_profile"
    __table_args__ = (
        Index(
            "uq_application_profile_application_id",
            "application_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        CheckConstraint(
            "experience_band IN ('under_1', '1_to_2', '2_to_4', '5_plus')",
            name="ck_application_profile_experience_band_allowed",
        ),
        CheckConstraint(
            "notice_period IN ('now', '15_days', '30_days', '60_days', '90_days')",
            name="ck_application_profile_notice_period_allowed",
        ),
        CheckConstraint(
            "found_via IN ('job_site', 'referral', 'campus', 'company_website', "
            "'agency')",
            name="ck_application_profile_found_via_allowed",
        ),
        {"comment": "Extra details of people added without a campaign"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("application.id"), comment="Application"
    )
    # Not `current_role`, which PostgreSQL reserves
    current_job_title: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="Latest job title"
    )
    current_company: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="Latest employer"
    )
    experience_band: Mapped[str | None] = mapped_column(
        String(20), comment="under_1 / 1_to_2 / 2_to_4 / 5_plus"
    )
    notice_period: Mapped[str | None] = mapped_column(
        String(20), comment="When they can start: now / 15_days / ... / 90_days"
    )
    found_via: Mapped[str | None] = mapped_column(
        String(30),
        comment="job_site / referral / campus / company_website / agency",
    )
    linkedin_url: Mapped[str] = mapped_column(
        String(500), server_default=text("''"), comment="LinkedIn profile"
    )
    portfolio_url: Mapped[str] = mapped_column(
        String(500), server_default=text("''"), comment="Portfolio or other link"
    )
    skills: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="[{name, from_resume}]. from_resume false: added by HR",
    )
    team_note: Mapped[str] = mapped_column(
        Text,
        server_default=text("''"),
        comment="Private to the team. Never shown to the candidate",
    )
    consent_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="When HR confirmed that the person agreed to share their details",
    )
    consent_confirmed_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), comment="Who confirmed it"
    )
