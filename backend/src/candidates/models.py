from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase

SOURCES = (
    "'HR_MANUAL', 'PUBLIC_LINK', 'CSV_IMPORT', 'REFERRAL', 'LINKEDIN', 'JOB_PORTAL', "
    "'ATS_IMPORT', 'OTHER'"
)
# Not selected, rejected, withdrawn or deleted. The same text as in migration c6a4e8d2f9b1
ACTIVE_APPLICATION = (
    "deleted_at IS NULL AND withdrawn_at IS NULL "
    "AND stage NOT IN ('selected', 'rejected')"
)


class Candidate(AuditedBase):
    """One person in one organisation. The public form never changes this row."""

    __tablename__ = "candidate"
    __table_args__ = (
        Index(
            "uq_candidate_organisation_id_email",
            "organisation_id",
            text("lower(email)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        CheckConstraint(
            "type IN ('NORMAL', 'CAMPAIGN')", name="ck_candidate_type_allowed"
        ),
        CheckConstraint(f"source IN ({SOURCES})", name="ck_candidate_source_allowed"),
        {"comment": "People who applied. They have no account"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    email: Mapped[str] = mapped_column(String(200), comment="Saved in small letters")
    name: Mapped[str] = mapped_column(String(200), comment="Name when first added")
    type: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'CAMPAIGN'"),
        comment="NORMAL / CAMPAIGN. How the person was first added. It never changes",
    )
    source: Mapped[str] = mapped_column(
        String(30),
        server_default=text("'OTHER'"),
        comment="Where the person first came from. The same values as in application",
    )


class Application(AuditedBase):
    """One person and one job, with the details given for it.

    `CAMPAIGN`: the person applied inside a campaign. `NORMAL`: without one. A person
    has one job in a campaign, and one application in progress in the organisation.
    """

    __tablename__ = "application"
    __table_args__ = (
        CheckConstraint(
            "stage IN ('applied', 'test', 'interview', 'work_task', "
            "'group_discussion', 'selected', 'rejected')",
            name="ck_application_stage_allowed",
        ),
        CheckConstraint(f"source IN ({SOURCES})", name="ck_application_source_allowed"),
        CheckConstraint(
            "(type = 'NORMAL' AND campaign_job_id IS NULL AND campaign_id IS NULL) OR "
            "(type IN ('NORMAL', 'CAMPAIGN') AND campaign_job_id IS NOT NULL "
            "AND campaign_id IS NOT NULL)",
            name="ck_application_type_matches_campaign",
        ),
        ForeignKeyConstraint(
            ["job_id", "organisation_id"],
            ["job.id", "job.organisation_id"],
            name="fk_application_job_id_organisation_id",
        ),
        # Not checked by the database while `campaign_job_id` is empty
        ForeignKeyConstraint(
            ["campaign_job_id", "campaign_id", "job_id", "organisation_id"],
            [
                "campaign_job.id",
                "campaign_job.campaign_id",
                "campaign_job.job_id",
                "campaign_job.organisation_id",
            ],
            name="fk_application_campaign_job",
        ),
        CheckConstraint(
            "rule_result IN ('met', 'not_met', 'unknown')",
            name="ck_application_rule_result_allowed",
        ),
        # One job for each person in a campaign
        Index(
            "uq_application_campaign_id_candidate_id",
            "campaign_id",
            "candidate_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        # One application in progress for each person, from any channel. A decision
        # is final, so a closed application never counts again
        Index(
            "uq_application_active_candidate",
            "organisation_id",
            "candidate_id",
            unique=True,
            postgresql_where=text(ACTIVE_APPLICATION),
        ),
        Index("ix_application_campaign_id_stage", "campaign_id", "stage"),
        {"comment": "One person and one job, inside a campaign or without one"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    type: Mapped[str] = mapped_column(
        String(30), server_default=text("'CAMPAIGN'"), comment="NORMAL / CAMPAIGN"
    )
    job_id: Mapped[str] = mapped_column(String(ID_LENGTH), index=True, comment="Job")
    # These two are typed as always set: most queries are about one campaign. A NORMAL
    # application has them only once an interview was prepared, so check them first
    campaign_job_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        nullable=True,
        comment="Job of the campaign. NORMAL: empty until an interview is prepared",
    )
    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign.id"),
        nullable=True,
        comment="Campaign of `campaign_job_id`, kept here for lists",
    )
    assigned_to: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("app_user.id"),
        index=True,
        comment="Recruiter who looks after it",
    )
    candidate_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("candidate.id"), index=True, comment="Person"
    )
    name: Mapped[str] = mapped_column(String(200), comment="Name given for this job")
    phone: Mapped[str] = mapped_column(
        String(40), server_default=text("''"), comment="Phone number"
    )
    degree: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="Degree"
    )
    graduation_year: Mapped[int | None] = mapped_column(Integer, comment="Year")
    marks_percent: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), comment="Marks in percent"
    )
    experience_years: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 1), comment="Years of experience"
    )
    location: Mapped[str] = mapped_column(
        String(200), server_default=text("''"), comment="City"
    )
    stage: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'applied'"),
        comment="applied / test / interview / work_task / group_discussion / "
        "selected / rejected. Only a person changes it, except when "
        "it is created",
    )
    current_step_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign_step.id"),
        index=True,
        comment="Round they are in, or were in when it was decided. Empty: in none yet",
    )
    on_hold: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="A flag, so the stage is not lost"
    )
    version: Mapped[int] = mapped_column(
        Integer, server_default=text("1"), comment="Goes up on every decision"
    )
    source: Mapped[str] = mapped_column(
        String(30),
        server_default=text("'PUBLIC_LINK'"),
        comment="HR_MANUAL / PUBLIC_LINK / CSV_IMPORT / REFERRAL / LINKEDIN / "
        "JOB_PORTAL / ATS_IMPORT / OTHER",
    )
    rule_result: Mapped[str] = mapped_column(
        String(20), server_default=text("'unknown'"), comment="met / not_met / unknown"
    )
    rule_reasons: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="[{rule, result, expected, actual}] for rules not met or unknown",
    )
    rule_override_reason: Mapped[str | None] = mapped_column(
        Text, comment="Why a person accepted someone who does not meet a rule"
    )
    rule_override_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who accepted"
    )
    extra_time: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Approved: minutes x 1.5"
    )
    text_only: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Approved: no voice"
    )
    camera_off: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Approved: no camera checks"
    )
    data_notice_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Empty for uploaded people until they accept"
    )
    withdrawn_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Personal data was removed on request"
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="A person read the report. Not a decision"
    )
    reviewed_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who read it"
    )


class Resume(AuditedBase):
    """The resume of one application, and how it matches the skills."""

    __tablename__ = "resume"
    __table_args__ = (
        CheckConstraint(
            "match_status IN ('waiting', 'ready', 'unreadable', 'failed')",
            name="ck_resume_match_status_allowed",
        ),
        CheckConstraint("match_score BETWEEN 0 AND 100", name="ck_resume_match_score"),
        {"comment": "Resume and its match with the skills"},
    )

    application_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        unique=True,
        comment="One resume for each application",
    )
    file_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("file_asset.id"), index=True, comment="The file"
    )
    text_content: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Text read from the file"
    )
    match_status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'waiting'"),
        comment="waiting / ready / unreadable / failed",
    )
    match_score: Mapped[int | None] = mapped_column(
        Integer, comment="0 to 100. Not part of any other score"
    )
    match_items: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="[{skill_id, result, quote}]; the quote is an exact line",
    )
    is_simulated: Mapped[bool] = mapped_column(
        server_default=text("false"), comment="Matched by words, without AI"
    )
