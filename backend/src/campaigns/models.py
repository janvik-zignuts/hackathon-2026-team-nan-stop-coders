from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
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


class Campaign(AuditedBase):
    """One public hiring campaign. `CampaignJob` lists its jobs."""

    __tablename__ = "campaign"
    __table_args__ = (
        CheckConstraint(
            "template IN ('campus', 'lateral', 'sales', 'blank')",
            name="ck_campaign_template_allowed",
        ),
        CheckConstraint(
            "status IN ('draft', 'published', 'paused', 'closed')",
            name="ck_campaign_status_allowed",
        ),
        CheckConstraint(
            "first_step_access IN ('open', 'approval')",
            name="ck_campaign_first_step_access_allowed",
        ),
        CheckConstraint("setup_step BETWEEN 0 AND 4", name="ck_campaign_setup_step"),
        UniqueConstraint(
            "id", "organisation_id", name="uq_campaign_id_organisation_id"
        ),
        Index(
            "ix_campaign_organisation_id_status_created_at",
            "organisation_id",
            "status",
            "created_at",
        ),
        {"comment": "One hiring campaign, from draft to closed"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    template: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'blank'"),
        comment="campus / lateral / sales / blank",
    )
    name: Mapped[str] = mapped_column(
        String(120), server_default=text("''"), comment="Empty only while a draft"
    )
    description: Mapped[str] = mapped_column(
        Text,
        server_default=text("''"),
        comment="About the campaign, for the apply page. Plain text",
    )
    registration_enabled: Mapped[bool] = mapped_column(
        server_default=text("true"),
        comment="False: the public link takes nobody new. The team can still add people",
    )
    opens_on: Mapped[date | None] = mapped_column(
        Date, comment="First day people can apply, in the organisation's timezone"
    )
    closes_on: Mapped[date | None] = mapped_column(
        Date, comment="Last day people can apply, in the organisation's timezone"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'draft'"),
        comment="draft / published / paused / closed",
    )
    setup_step: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Setup screen to reopen, 0 to 4"
    )
    first_step_access: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'open'"),
        comment="open: start at once / approval: wait for a person",
    )
    public_slug: Mapped[str | None] = mapped_column(
        String(64), unique=True, comment="Random address, created on publish"
    )
    is_direct: Mapped[bool] = mapped_column(
        server_default=text("false"),
        comment="True: only holds the interview of people added without a campaign. "
        "Not shown in lists",
    )
    copied_from_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign.id"),
        index=True,
        comment="Campaign this one was copied from",
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="First time it was published"
    )
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it was closed; cannot open again"
    )


class CampaignJob(AuditedBase):
    """One job in one campaign."""

    __tablename__ = "campaign_job"
    __table_args__ = (
        # Both sides must belong to the organisation of this row
        ForeignKeyConstraint(
            ["campaign_id", "organisation_id"],
            ["campaign.id", "campaign.organisation_id"],
            name="fk_campaign_job_campaign_id_organisation_id",
        ),
        ForeignKeyConstraint(
            ["job_id", "organisation_id"],
            ["job.id", "job.organisation_id"],
            name="fk_campaign_job_job_id_organisation_id",
        ),
        # An application links to all four, so its job and campaign always match
        UniqueConstraint(
            "id",
            "campaign_id",
            "job_id",
            "organisation_id",
            name="uq_campaign_job_id_campaign_id_job_id_organisation_id",
        ),
        # Skills, steps and questions link to both
        UniqueConstraint("id", "campaign_id", name="uq_campaign_job_id_campaign_id"),
        CheckConstraint("openings >= 1", name="ck_campaign_job_openings_positive"),
        CheckConstraint(
            "status IN ('active', 'inactive')", name="ck_campaign_job_status_allowed"
        ),
        Index(
            "uq_campaign_job_campaign_id_job_id",
            "campaign_id",
            "job_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Jobs of a campaign"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    campaign_id: Mapped[str] = mapped_column(String(ID_LENGTH), comment="Campaign")
    job_id: Mapped[str] = mapped_column(String(ID_LENGTH), index=True, comment="Job")
    openings: Mapped[int | None] = mapped_column(
        Integer, comment="People to hire here. Empty: the openings of the job"
    )
    status: Mapped[str] = mapped_column(
        String(30),
        server_default=text("'active'"),
        comment="active / inactive. Nobody new can apply for an inactive job",
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order on screen"
    )
    scoring_locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="First application or invite: the setup is read only from then on",
    )
    suggestions_simulated: Mapped[bool] = mapped_column(
        server_default=text("false"),
        comment="True when the last suggestions came from a prepared template",
    )
    finalised_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="A person confirmed the whole setup. Empty while it can change",
    )
    finalised_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who did it"
    )
    source_template_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("job_template.id"),
        index=True,
        comment="Saved template it was made from. The job has its own copy",
    )
    source_template_code: Mapped[str | None] = mapped_column(
        String(20), comment="Ready-made template it was made from"
    )


def link_to_campaign_job(table: str) -> ForeignKeyConstraint:
    """The job and the campaign of a row always belong together."""
    return ForeignKeyConstraint(
        ["campaign_job_id", "campaign_id"],
        ["campaign_job.id", "campaign_job.campaign_id"],
        name=f"fk_{table}_campaign_job_id_campaign_id",
    )


class CampaignSkill(AuditedBase):
    """A skill that answers are scored on."""

    __tablename__ = "campaign_skill"
    __table_args__ = (
        CheckConstraint(
            "need IN ('required', 'preferred')", name="ck_campaign_skill_need_allowed"
        ),
        CheckConstraint("weight BETWEEN 0 AND 100", name="ck_campaign_skill_weight"),
        CheckConstraint(
            "proof IN ('know', 'explain', 'make')",
            name="ck_campaign_skill_proof_allowed",
        ),
        link_to_campaign_job("campaign_skill"),
        Index(
            "uq_campaign_skill_campaign_job_id_name",
            "campaign_job_id",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Skills of each job of a campaign"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="Campaign"
    )
    campaign_job_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="Job of the campaign"
    )
    name: Mapped[str] = mapped_column(String(120), comment="Skill name")
    need: Mapped[str] = mapped_column(String(20), comment="required / preferred")
    weight: Mapped[int] = mapped_column(
        Integer, comment="Share in percent; all skills together make 100"
    )
    reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why AI suggested it"
    )
    topics: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="What the skill covers"
    )
    proof: Mapped[str | None] = mapped_column(
        String(20),
        comment="How to prove it: know / explain / make. Empty when nobody chose",
    )
    score_guide: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="What a low, middle and high score means",
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order on screen"
    )


class CampaignRule(AuditedBase):
    """Who can apply. A rule only flags people, it never removes them."""

    __tablename__ = "campaign_rule"
    __table_args__ = (
        CheckConstraint("min_marks BETWEEN 0 AND 100", name="ck_campaign_rule_marks"),
        CheckConstraint("min_experience >= 0", name="ck_campaign_rule_experience"),
        CheckConstraint("year_from <= year_to", name="ck_campaign_rule_years"),
        {"comment": "Who can apply; empty values do not matter"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("campaign.id"),
        unique=True,
        comment="One row for each campaign",
    )
    degrees: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="Any one is enough"
    )
    year_from: Mapped[int | None] = mapped_column(Integer, comment="Graduates from")
    year_to: Mapped[int | None] = mapped_column(Integer, comment="Graduates until")
    min_marks: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), comment="Lowest marks in percent"
    )
    min_experience: Mapped[Decimal | None] = mapped_column(
        Numeric(4, 1), comment="Fewest years of experience"
    )
    locations: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="Any one is enough"
    )


class CampaignStep(AuditedBase):
    """One round of a job. Several rounds can have the same kind."""

    __tablename__ = "campaign_step"
    __table_args__ = (
        CheckConstraint(
            # Older kinds stay readable in rounds that were removed
            "kind IN ('test', 'interview', 'work_task', 'group_discussion') "
            "OR deleted_at IS NOT NULL",
            name="ck_campaign_step_kind_allowed",
        ),
        CheckConstraint(
            "minutes BETWEEN 5 AND 90 OR deleted_at IS NOT NULL",
            name="ck_campaign_step_minutes",
        ),
        CheckConstraint("weight BETWEEN 0 AND 100", name="ck_campaign_step_weight"),
        CheckConstraint(
            "pass_mark BETWEEN 0 AND 100", name="ck_campaign_step_pass_mark"
        ),
        CheckConstraint(
            "monitoring IN ('screen', 'screen_camera')",
            name="ck_campaign_step_monitoring_allowed",
        ),
        link_to_campaign_job("campaign_step"),
        Index(
            "ix_campaign_step_campaign_job_id_position", "campaign_job_id", "position"
        ),
        {"comment": "Rounds of each job of a campaign"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="Campaign"
    )
    campaign_job_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), comment="Job of the campaign"
    )
    kind: Mapped[str] = mapped_column(
        String(20), comment="test / interview / work_task / group_discussion"
    )
    name: Mapped[str] = mapped_column(
        String(120), server_default=text("''"), comment="Name shown on screen"
    )
    reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why AI suggested it"
    )
    skill_ids: Mapped[list[str]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="Skills of the same job that this round checks",
    )
    topics: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), comment="What the round is about"
    )
    submit_as: Mapped[list[str]] = mapped_column(
        JSONB,
        server_default=text("'[]'::jsonb"),
        comment="work_task: text / file / link / code / project. Empty: not chosen "
        "yet, or an older round that has it only in its content",
    )
    content: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="work_task, group_discussion: the brief or topic, with the scoring "
        "guide. A test and an interview have questions instead",
    )
    interview_setup: Mapped[Any] = mapped_column(
        JSONB,
        server_default=text("'{}'::jsonb"),
        comment="interview: who asks, which part each one leads, and the share of "
        "questions about the resume. Empty: the three standard interviewers",
    )
    edited_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="A person last changed the round in the plan. Empty: all from AI",
    )
    content_edited_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="A person last changed its content. Empty: all from AI",
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When a person approved the content"
    )
    approved_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who approved"
    )
    position: Mapped[int] = mapped_column(Integer, comment="0 for the first round")
    minutes: Mapped[int] = mapped_column(Integer, comment="Time limit, 5 to 90")
    weight: Mapped[int] = mapped_column(
        Integer, comment="Share of the overall score; all steps together make 100"
    )
    pass_mark: Mapped[int] = mapped_column(
        Integer, comment="Only adds a label; never moves anyone"
    )
    monitoring: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'screen'"),
        comment="screen / screen_camera",
    )
    notice_version: Mapped[int] = mapped_column(
        Integer,
        server_default=text("1"),
        comment="Goes up when monitoring changes, so the notice is accepted again",
    )


class CampaignApproval(AuditedBase):
    """A person approved one part of the setup."""

    __tablename__ = "campaign_approval"
    __table_args__ = (
        CheckConstraint(
            "part IN ('skills', 'rules', 'steps')",
            name="ck_campaign_approval_part_allowed",
        ),
        CheckConstraint(
            "(part = 'rules') = (campaign_job_id IS NULL)",
            name="ck_campaign_approval_job_matches_part",
        ),
        link_to_campaign_job("campaign_approval"),
        Index(
            "uq_campaign_approval_campaign_id_campaign_job_id_part",
            "campaign_id",
            # Two empty values would not count as the same
            text("coalesce(campaign_job_id, '')"),
            "part",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Who approved which part of the setup"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="Campaign"
    )
    campaign_job_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        index=True,
        comment="Job of the campaign. Empty for rules, which all jobs share",
    )
    part: Mapped[str] = mapped_column(String(20), comment="skills / rules / steps")
    approved_by: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Who approved"
    )
    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), comment="When"
    )


class CampaignReviewer(AuditedBase):
    """A teammate who can rate the candidates of a campaign."""

    __tablename__ = "campaign_reviewer"
    __table_args__ = (
        Index(
            "uq_campaign_reviewer_campaign_id_user_id",
            "campaign_id",
            "user_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Teammates assigned to a campaign"},
    )

    campaign_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("campaign.id"), index=True, comment="Campaign"
    )
    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="Teammate"
    )
