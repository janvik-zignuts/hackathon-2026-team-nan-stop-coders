"""add campaigns, candidates, attempts, interviews and reviews

Revision ID: d41b7f9e2a60
Revises: c3f8a1d7e042
Create Date: 2026-12-25 18:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "d41b7f9e2a60"
down_revision = "c3f8a1d7e042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "campaign",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "template",
            sa.String(length=20),
            server_default=sa.text("'blank'"),
            nullable=False,
            comment="campus / lateral / sales / blank",
        ),
        sa.Column(
            "name",
            sa.String(length=120),
            server_default=sa.text("''"),
            nullable=False,
            comment="Empty only while a draft",
        ),
        sa.Column(
            "job_description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Plain text, never shown as HTML",
        ),
        sa.Column(
            "openings",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="How many people to hire",
        ),
        sa.Column(
            "opens_on",
            sa.Date(),
            nullable=True,
            comment="First day people can apply, in the organisation's timezone",
        ),
        sa.Column(
            "closes_on",
            sa.Date(),
            nullable=True,
            comment="Last day people can apply, in the organisation's timezone",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'draft'"),
            nullable=False,
            comment="draft / published / paused / closed",
        ),
        sa.Column(
            "setup_step",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Setup screen to reopen, 0 to 3",
        ),
        sa.Column(
            "first_step_access",
            sa.String(length=20),
            server_default=sa.text("'open'"),
            nullable=False,
            comment="open: start at once / approval: wait for a person",
        ),
        sa.Column(
            "public_slug",
            sa.String(length=64),
            nullable=True,
            comment="Random address, created on publish",
        ),
        sa.Column(
            "copied_from_id",
            sa.String(length=36),
            nullable=True,
            comment="Campaign this one was copied from",
        ),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="First time it was published",
        ),
        sa.Column(
            "closed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it was closed; cannot open again",
        ),
        sa.Column(
            "scoring_locked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="First candidate started: skills, steps and questions are read only",
        ),
        sa.Column(
            "suggestions_simulated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="True when the last suggestions came from a prepared template",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "first_step_access IN ('open', 'approval')",
            name="ck_campaign_first_step_access_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'published', 'paused', 'closed')",
            name="ck_campaign_status_allowed",
        ),
        sa.CheckConstraint(
            "template IN ('campus', 'lateral', 'sales', 'blank')",
            name="ck_campaign_template_allowed",
        ),
        sa.CheckConstraint("openings >= 1", name="ck_campaign_openings_positive"),
        sa.CheckConstraint("setup_step BETWEEN 0 AND 3", name="ck_campaign_setup_step"),
        sa.ForeignKeyConstraint(
            ["copied_from_id"], ["campaign.id"], name=op.f("fk_campaign_copied_from_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_campaign_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaign")),
        sa.UniqueConstraint("public_slug", name=op.f("uq_campaign_public_slug")),
        comment="One hiring campaign, from draft to closed",
    )
    op.create_index(
        op.f("ix_campaign_copied_from_id"), "campaign", ["copied_from_id"], unique=False
    )
    op.create_index(
        "ix_campaign_organisation_id_status_created_at",
        "campaign",
        ["organisation_id", "status", "created_at"],
        unique=False,
    )
    op.create_table(
        "candidate",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "email",
            sa.String(length=200),
            nullable=False,
            comment="Saved in small letters",
        ),
        sa.Column(
            "name",
            sa.String(length=200),
            nullable=False,
            comment="Name when first added",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_candidate_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate")),
        comment="People who applied. They have no account",
    )
    op.create_index(
        "uq_candidate_organisation_id_email",
        "candidate",
        ["organisation_id", sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "saved_question",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "type",
            sa.String(length=20),
            nullable=False,
            comment="choice / written / case / code",
        ),
        sa.Column("skill", sa.String(length=120), nullable=False, comment="Skill name"),
        sa.Column("body", sa.Text(), nullable=False, comment="The question"),
        sa.Column(
            "data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="marks, options, correct_option, expected_points, code",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "type IN ('choice', 'written', 'case', 'code')",
            name="ck_saved_question_type_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_saved_question_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_saved_question")),
        comment="Questions an organisation can reuse",
    )
    op.create_index(
        "ix_saved_question_organisation_id_type",
        "saved_question",
        ["organisation_id", "type"],
        unique=False,
    )
    op.create_table(
        "application",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="Campaign"
        ),
        sa.Column(
            "candidate_id", sa.String(length=36), nullable=False, comment="Person"
        ),
        sa.Column(
            "name",
            sa.String(length=200),
            nullable=False,
            comment="Name given for this job",
        ),
        sa.Column(
            "phone",
            sa.String(length=40),
            server_default=sa.text("''"),
            nullable=False,
            comment="Phone number",
        ),
        sa.Column(
            "degree",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Degree",
        ),
        sa.Column("graduation_year", sa.Integer(), nullable=True, comment="Year"),
        sa.Column(
            "marks_percent",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Marks in percent",
        ),
        sa.Column(
            "experience_years",
            sa.Numeric(precision=4, scale=1),
            nullable=True,
            comment="Years of experience",
        ),
        sa.Column(
            "location",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="City",
        ),
        sa.Column(
            "stage",
            sa.String(length=20),
            server_default=sa.text("'applied'"),
            nullable=False,
            comment="applied / test / interview / selected / rejected. Only a person changes it, except when the application is created",
        ),
        sa.Column(
            "on_hold",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="A flag, so the stage is not lost",
        ),
        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Goes up on every decision",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("'link'"),
            nullable=False,
            comment="link / upload",
        ),
        sa.Column(
            "rule_result",
            sa.String(length=20),
            server_default=sa.text("'unknown'"),
            nullable=False,
            comment="met / not_met / unknown",
        ),
        sa.Column(
            "rule_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="[{rule, result, expected, actual}] for rules not met or unknown",
        ),
        sa.Column(
            "rule_override_reason",
            sa.Text(),
            nullable=True,
            comment="Why a person accepted someone who does not meet a rule",
        ),
        sa.Column(
            "rule_override_by",
            sa.String(length=36),
            nullable=True,
            comment="Who accepted",
        ),
        sa.Column(
            "extra_time",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Approved: minutes x 1.5",
        ),
        sa.Column(
            "text_only",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Approved: no voice",
        ),
        sa.Column(
            "camera_off",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Approved: no camera checks",
        ),
        sa.Column(
            "data_notice_accepted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Empty for uploaded people until they accept",
        ),
        sa.Column(
            "withdrawn_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Personal data was removed on request",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "rule_result IN ('met', 'not_met', 'unknown')",
            name="ck_application_rule_result_allowed",
        ),
        sa.CheckConstraint(
            "source IN ('link', 'upload')", name="ck_application_source_allowed"
        ),
        sa.CheckConstraint(
            "stage IN ('applied', 'test', 'interview', 'selected', 'rejected')",
            name="ck_application_stage_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_application_campaign_id")
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"], ["candidate.id"], name=op.f("fk_application_candidate_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_application_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["rule_override_by"],
            ["app_user.id"],
            name=op.f("fk_application_rule_override_by"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_application")),
        comment="One person in one campaign",
    )
    op.create_index(
        "ix_application_campaign_id_stage",
        "application",
        ["campaign_id", "stage"],
        unique=False,
    )
    op.create_index(
        op.f("ix_application_candidate_id"),
        "application",
        ["candidate_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_application_organisation_id"),
        "application",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_application_rule_override_by"),
        "application",
        ["rule_override_by"],
        unique=False,
    )
    op.create_index(
        "uq_application_campaign_id_candidate_id",
        "application",
        ["campaign_id", "candidate_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "campaign_approval",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="Campaign"
        ),
        sa.Column(
            "part",
            sa.String(length=20),
            nullable=False,
            comment="skills / rules / steps",
        ),
        sa.Column(
            "approved_by", sa.String(length=36), nullable=False, comment="Who approved"
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="When",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "part IN ('skills', 'rules', 'steps')",
            name="ck_campaign_approval_part_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["app_user.id"],
            name=op.f("fk_campaign_approval_approved_by"),
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaign.id"],
            name=op.f("fk_campaign_approval_campaign_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaign_approval")),
        comment="Who approved which part of the setup",
    )
    op.create_index(
        op.f("ix_campaign_approval_approved_by"),
        "campaign_approval",
        ["approved_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_campaign_approval_campaign_id"),
        "campaign_approval",
        ["campaign_id"],
        unique=False,
    )
    op.create_index(
        "uq_campaign_approval_campaign_id_part",
        "campaign_approval",
        ["campaign_id", "part"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "campaign_reviewer",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="Campaign"
        ),
        sa.Column("user_id", sa.String(length=36), nullable=False, comment="Teammate"),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaign.id"],
            name=op.f("fk_campaign_reviewer_campaign_id"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_campaign_reviewer_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaign_reviewer")),
        comment="Teammates assigned to a campaign",
    )
    op.create_index(
        op.f("ix_campaign_reviewer_campaign_id"),
        "campaign_reviewer",
        ["campaign_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_campaign_reviewer_user_id"),
        "campaign_reviewer",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "uq_campaign_reviewer_campaign_id_user_id",
        "campaign_reviewer",
        ["campaign_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "campaign_rule",
        sa.Column(
            "campaign_id",
            sa.String(length=36),
            nullable=False,
            comment="One row for each campaign",
        ),
        sa.Column(
            "degrees",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Any one is enough",
        ),
        sa.Column("year_from", sa.Integer(), nullable=True, comment="Graduates from"),
        sa.Column("year_to", sa.Integer(), nullable=True, comment="Graduates until"),
        sa.Column(
            "min_marks",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Lowest marks in percent",
        ),
        sa.Column(
            "min_experience",
            sa.Numeric(precision=4, scale=1),
            nullable=True,
            comment="Fewest years of experience",
        ),
        sa.Column(
            "locations",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Any one is enough",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint("min_experience >= 0", name="ck_campaign_rule_experience"),
        sa.CheckConstraint(
            "min_marks BETWEEN 0 AND 100", name="ck_campaign_rule_marks"
        ),
        sa.CheckConstraint("year_from <= year_to", name="ck_campaign_rule_years"),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_campaign_rule_campaign_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaign_rule")),
        sa.UniqueConstraint("campaign_id", name=op.f("uq_campaign_rule_campaign_id")),
        comment="Who can apply; empty values do not matter",
    )
    op.create_table(
        "campaign_skill",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="Campaign"
        ),
        sa.Column("name", sa.String(length=120), nullable=False, comment="Skill name"),
        sa.Column(
            "need", sa.String(length=20), nullable=False, comment="required / preferred"
        ),
        sa.Column(
            "weight",
            sa.Integer(),
            nullable=False,
            comment="Share in percent; all skills together make 100",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why AI suggested it",
        ),
        sa.Column(
            "score_guide",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="What a low, middle and high score means",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order on screen",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "need IN ('required', 'preferred')", name="ck_campaign_skill_need_allowed"
        ),
        sa.CheckConstraint("weight BETWEEN 0 AND 100", name="ck_campaign_skill_weight"),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_campaign_skill_campaign_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaign_skill")),
        comment="Skills of a campaign",
    )
    op.create_index(
        op.f("ix_campaign_skill_campaign_id"),
        "campaign_skill",
        ["campaign_id"],
        unique=False,
    )
    op.create_index(
        "uq_campaign_skill_campaign_id_name",
        "campaign_skill",
        ["campaign_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "campaign_step",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="Campaign"
        ),
        sa.Column(
            "kind", sa.String(length=20), nullable=False, comment="test / interview"
        ),
        sa.Column(
            "position", sa.Integer(), nullable=False, comment="0 for the first step"
        ),
        sa.Column(
            "minutes", sa.Integer(), nullable=False, comment="Time limit, 5 to 90"
        ),
        sa.Column(
            "weight",
            sa.Integer(),
            nullable=False,
            comment="Share of the overall score; all steps together make 100",
        ),
        sa.Column(
            "pass_mark",
            sa.Integer(),
            nullable=False,
            comment="Only adds a label; never moves anyone",
        ),
        sa.Column(
            "monitoring",
            sa.String(length=20),
            server_default=sa.text("'screen'"),
            nullable=False,
            comment="screen / screen_camera",
        ),
        sa.Column(
            "notice_version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Goes up when monitoring changes, so the notice is accepted again",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "kind IN ('test', 'interview')", name="ck_campaign_step_kind_allowed"
        ),
        sa.CheckConstraint(
            "monitoring IN ('screen', 'screen_camera')",
            name="ck_campaign_step_monitoring_allowed",
        ),
        sa.CheckConstraint("minutes BETWEEN 5 AND 90", name="ck_campaign_step_minutes"),
        sa.CheckConstraint(
            "pass_mark BETWEEN 0 AND 100", name="ck_campaign_step_pass_mark"
        ),
        sa.CheckConstraint("weight BETWEEN 0 AND 100", name="ck_campaign_step_weight"),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_campaign_step_campaign_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaign_step")),
        comment="Hiring steps of a campaign",
    )
    op.create_index(
        op.f("ix_campaign_step_campaign_id"),
        "campaign_step",
        ["campaign_id"],
        unique=False,
    )
    op.create_index(
        "uq_campaign_step_campaign_id_kind",
        "campaign_step",
        ["campaign_id", "kind"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "attempt",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column("step_id", sa.String(length=36), nullable=False, comment="Step"),
        sa.Column(
            "number",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="1 for the first try",
        ),
        sa.Column(
            "state",
            sa.String(length=20),
            server_default=sa.text("'open'"),
            nullable=False,
            comment="open / dropped / needs_team / submitted",
        ),
        sa.Column(
            "mode",
            sa.String(length=20),
            server_default=sa.text("'text'"),
            nullable=False,
            comment="voice / text. Never affects the score",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Start",
        ),
        sa.Column(
            "deadline_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="End of the time limit, on the server's clock",
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Latest contact during an interview",
        ),
        sa.Column(
            "dropped_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the connection was lost",
        ),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it ended",
        ),
        sa.Column(
            "submitted_by",
            sa.String(length=20),
            nullable=True,
            comment="candidate / time / team",
        ),
        sa.Column(
            "warnings_explained",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="The candidate finished or skipped the explanations",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint("mode IN ('voice', 'text')", name="ck_attempt_mode_allowed"),
        sa.CheckConstraint(
            "state IN ('open', 'dropped', 'needs_team', 'submitted')",
            name="ck_attempt_state_allowed",
        ),
        sa.CheckConstraint(
            "submitted_by IN ('candidate', 'time', 'team')",
            name="ck_attempt_submitted_by_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_attempt_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["step_id"], ["campaign_step.id"], name=op.f("fk_attempt_step_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attempt")),
        comment="One try at one step",
    )
    op.create_index(
        "ix_attempt_state_deadline_at",
        "attempt",
        ["state", "deadline_at"],
        unique=False,
    )
    op.create_index(op.f("ix_attempt_step_id"), "attempt", ["step_id"], unique=False)
    op.create_index(
        "uq_attempt_application_id_step_id_number",
        "attempt",
        ["application_id", "step_id", "number"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_attempt_application_id_step_id_unfinished",
        "attempt",
        ["application_id", "step_id"],
        unique=True,
        postgresql_where=sa.text("state <> 'submitted' AND deleted_at IS NULL"),
    )
    op.create_table(
        "candidate_link",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column(
            "token_hash",
            sa.String(length=200),
            nullable=False,
            comment="Hash of the link's token",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Link stops working after this",
        ),
        sa.Column(
            "revoked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Set when the link must stop working",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_candidate_link_application_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate_link")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_candidate_link_token_hash")),
        comment="Personal links; only the hash is saved",
    )
    op.create_index(
        op.f("ix_candidate_link_application_id"),
        "candidate_link",
        ["application_id"],
        unique=False,
    )
    op.create_table(
        "decision",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="About"
        ),
        sa.Column(
            "user_id", sa.String(length=36), nullable=False, comment="Who decided"
        ),
        sa.Column(
            "outcome",
            sa.String(length=20),
            nullable=False,
            comment="move_forward / hold / end_hold / select / reject",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Never shown to the candidate",
        ),
        sa.Column(
            "from_stage", sa.String(length=20), nullable=False, comment="Stage before"
        ),
        sa.Column(
            "to_stage", sa.String(length=20), nullable=False, comment="Stage after"
        ),
        sa.Column(
            "unchecked_warnings",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Open warnings at that moment",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "outcome = 'end_hold' OR length(reason) >= 5", name="ck_decision_reason"
        ),
        sa.CheckConstraint(
            "outcome IN ('move_forward', 'hold', 'end_hold', 'select', 'reject')",
            name="ck_decision_outcome_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_decision_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_decision_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_decision")),
        comment="Every decision about an application",
    )
    op.create_index(
        op.f("ix_decision_application_id"), "decision", ["application_id"], unique=False
    )
    op.create_index(op.f("ix_decision_user_id"), "decision", ["user_id"], unique=False)
    op.create_table(
        "deletion_request",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'asked'"),
            nullable=False,
            comment="asked / done",
        ),
        sa.Column(
            "handled_by", sa.String(length=36), nullable=True, comment="Who did it"
        ),
        sa.Column(
            "done_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the data was removed",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "status IN ('asked', 'done')", name="ck_deletion_request_status_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_deletion_request_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["handled_by"], ["app_user.id"], name=op.f("fk_deletion_request_handled_by")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deletion_request")),
        comment="Requests to delete personal data",
    )
    op.create_index(
        op.f("ix_deletion_request_application_id"),
        "deletion_request",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_deletion_request_handled_by"),
        "deletion_request",
        ["handled_by"],
        unique=False,
    )
    op.create_index(
        "uq_deletion_request_application_id_open",
        "deletion_request",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text("status = 'asked' AND deleted_at IS NULL"),
    )
    op.create_table(
        "help_request",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column("type", sa.String(length=20), nullable=False, comment="Kind of help"),
        sa.Column(
            "note",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="The candidate's words",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'waiting'"),
            nullable=False,
            comment="waiting / approved / talking / arranged",
        ),
        sa.Column(
            "reply",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="The team's answer to the candidate",
        ),
        sa.Column(
            "meeting_url",
            sa.String(length=500),
            nullable=True,
            comment="Link of the human interview",
        ),
        sa.Column(
            "handled_by", sa.String(length=36), nullable=True, comment="Who answered"
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "status IN ('waiting', 'approved', 'talking', 'arranged')",
            name="ck_help_request_status_allowed",
        ),
        sa.CheckConstraint(
            "type IN ('extra_time', 'text_only', 'fewer_checks', 'human_interview', 'no_agreement', 'other')",
            name="ck_help_request_type_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_help_request_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["handled_by"], ["app_user.id"], name=op.f("fk_help_request_handled_by")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_help_request")),
        comment="Requests for help from candidates",
    )
    op.create_index(
        op.f("ix_help_request_application_id"),
        "help_request",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_help_request_handled_by"), "help_request", ["handled_by"], unique=False
    )
    op.create_table(
        "interview_question",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="Campaign"
        ),
        sa.Column("skill_id", sa.String(length=36), nullable=False, comment="Skill"),
        sa.Column(
            "asked_by",
            sa.String(length=20),
            nullable=False,
            comment="hr / domain / manager",
        ),
        sa.Column("body", sa.Text(), nullable=False, comment="The question"),
        sa.Column(
            "follow_up",
            sa.Text(),
            server_default=sa.text("'Can you give one example?'"),
            nullable=False,
            comment="Asked at most once after the answer",
        ),
        sa.Column(
            "expected_points",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="What a good answer covers",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("'person'"),
            nullable=False,
            comment="ai / person",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order on screen",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "asked_by IN ('hr', 'domain', 'manager')",
            name="ck_interview_question_asked_by_allowed",
        ),
        sa.CheckConstraint(
            "source IN ('ai', 'person')", name="ck_interview_question_source_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaign.id"],
            name=op.f("fk_interview_question_campaign_id"),
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"],
            ["campaign_skill.id"],
            name=op.f("fk_interview_question_skill_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_question")),
        comment="Questions of the AI interview",
    )
    op.create_index(
        "ix_interview_question_campaign_id_position",
        "interview_question",
        ["campaign_id", "position"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_question_skill_id"),
        "interview_question",
        ["skill_id"],
        unique=False,
    )
    op.create_table(
        "interview_window",
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="One window for each application",
        ),
        sa.Column(
            "starts_at", sa.DateTime(timezone=True), nullable=False, comment="From"
        ),
        sa.Column(
            "ends_at", sa.DateTime(timezone=True), nullable=False, comment="Until"
        ),
        sa.Column(
            "time_zone",
            sa.String(length=64),
            server_default=sa.text("'Asia/Kolkata'"),
            nullable=False,
            comment="IANA timezone shown to the candidate",
        ),
        sa.Column(
            "new_time_request",
            sa.Text(),
            nullable=True,
            comment="The candidate's words; empty again when answered",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint("ends_at > starts_at", name="ck_interview_window_order"),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_interview_window_application_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_window")),
        sa.UniqueConstraint(
            "application_id", name=op.f("uq_interview_window_application_id")
        ),
        comment="When a candidate can join the interview",
    )
    op.create_table(
        "message",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="About"
        ),
        sa.Column(
            "template", sa.String(length=40), nullable=False, comment="Kind of message"
        ),
        sa.Column(
            "to_email", sa.String(length=200), nullable=False, comment="Recipient"
        ),
        sa.Column("subject", sa.String(length=300), nullable=False, comment="Subject"),
        sa.Column(
            "body",
            sa.Text(),
            nullable=False,
            comment="Plain text with a placeholder instead of the personal link",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'queued'"),
            nullable=False,
            comment="queued / sent / failed / simulated",
        ),
        sa.Column(
            "dedupe_key",
            sa.String(length=200),
            nullable=False,
            comment="Stops a repeated click sending twice",
        ),
        sa.Column(
            "sent_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the email service accepted it",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'sent', 'failed', 'simulated')",
            name="ck_message_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_message_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_message_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_message")),
        sa.UniqueConstraint("dedupe_key", name=op.f("uq_message_dedupe_key")),
        comment="Emails to candidates",
    )
    op.create_index(
        op.f("ix_message_application_id"), "message", ["application_id"], unique=False
    )
    op.create_index(
        "ix_message_organisation_id_created_at",
        "message",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "notice_acceptance",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column("step_id", sa.String(length=36), nullable=False, comment="Step"),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            comment="campaign_step.notice_version at that moment",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_notice_acceptance_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["step_id"], ["campaign_step.id"], name=op.f("fk_notice_acceptance_step_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notice_acceptance")),
        comment="Which version of the monitoring notice was accepted",
    )
    op.create_index(
        op.f("ix_notice_acceptance_step_id"),
        "notice_acceptance",
        ["step_id"],
        unique=False,
    )
    op.create_index(
        "uq_notice_acceptance_application_id_step_id_version",
        "notice_acceptance",
        ["application_id", "step_id", "version"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "rating",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column("user_id", sa.String(length=36), nullable=False, comment="Who rated"),
        sa.Column("skill_id", sa.String(length=36), nullable=False, comment="Skill"),
        sa.Column("value", sa.Integer(), nullable=False, comment="1 to 5"),
        sa.Column(
            "note",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why this rating",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint("value BETWEEN 1 AND 5", name="ck_rating_value"),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_rating_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"], ["campaign_skill.id"], name=op.f("fk_rating_skill_id")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_rating_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rating")),
        comment="Ratings by teammates. Final once submitted",
    )
    op.create_index(op.f("ix_rating_skill_id"), "rating", ["skill_id"], unique=False)
    op.create_index(op.f("ix_rating_user_id"), "rating", ["user_id"], unique=False)
    op.create_index(
        "uq_rating_application_id_user_id_skill_id",
        "rating",
        ["application_id", "user_id", "skill_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "resume",
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="One resume for each application",
        ),
        sa.Column("file_id", sa.String(length=36), nullable=False, comment="The file"),
        sa.Column(
            "text_content",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Text read from the file",
        ),
        sa.Column(
            "match_status",
            sa.String(length=20),
            server_default=sa.text("'waiting'"),
            nullable=False,
            comment="waiting / ready / unreadable / failed",
        ),
        sa.Column(
            "match_score",
            sa.Integer(),
            nullable=True,
            comment="0 to 100. Not part of any other score",
        ),
        sa.Column(
            "match_items",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="[{skill_id, result, quote}]; the quote is an exact line",
        ),
        sa.Column(
            "is_simulated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Matched by words, without AI",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "match_status IN ('waiting', 'ready', 'unreadable', 'failed')",
            name="ck_resume_match_status_allowed",
        ),
        sa.CheckConstraint(
            "match_score BETWEEN 0 AND 100", name="ck_resume_match_score"
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_resume_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["file_id"], ["file_asset.id"], name=op.f("fk_resume_file_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resume")),
        sa.UniqueConstraint("application_id", name=op.f("uq_resume_application_id")),
        comment="Resume and its match with the skills",
    )
    op.create_index(op.f("ix_resume_file_id"), "resume", ["file_id"], unique=False)
    op.create_table(
        "second_try",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column("step_id", sa.String(length=36), nullable=False, comment="Step"),
        sa.Column(
            "offered_by", sa.String(length=36), nullable=False, comment="Who offered"
        ),
        sa.Column(
            "used_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the new attempt started",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_second_try_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["offered_by"], ["app_user.id"], name=op.f("fk_second_try_offered_by")
        ),
        sa.ForeignKeyConstraint(
            ["step_id"], ["campaign_step.id"], name=op.f("fk_second_try_step_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_second_try")),
        comment="Offers to take a step again",
    )
    op.create_index(
        op.f("ix_second_try_application_id"),
        "second_try",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_second_try_offered_by"), "second_try", ["offered_by"], unique=False
    )
    op.create_index(
        op.f("ix_second_try_step_id"), "second_try", ["step_id"], unique=False
    )
    op.create_index(
        "uq_second_try_application_id_step_id_open",
        "second_try",
        ["application_id", "step_id"],
        unique=True,
        postgresql_where=sa.text("used_at IS NULL AND deleted_at IS NULL"),
    )
    op.create_table(
        "step_left_out",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="Whose"
        ),
        sa.Column("step_id", sa.String(length=36), nullable=False, comment="Step"),
        sa.Column(
            "user_id", sa.String(length=36), nullable=False, comment="Who did it"
        ),
        sa.Column("reason", sa.Text(), nullable=False, comment="Why"),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_step_left_out_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["step_id"], ["campaign_step.id"], name=op.f("fk_step_left_out_step_id")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_step_left_out_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_step_left_out")),
        comment="Steps that do not count for one candidate",
    )
    op.create_index(
        op.f("ix_step_left_out_step_id"), "step_left_out", ["step_id"], unique=False
    )
    op.create_index(
        op.f("ix_step_left_out_user_id"), "step_left_out", ["user_id"], unique=False
    )
    op.create_index(
        "uq_step_left_out_application_id_step_id",
        "step_left_out",
        ["application_id", "step_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "team_note",
        sa.Column(
            "application_id", sa.String(length=36), nullable=False, comment="About"
        ),
        sa.Column("user_id", sa.String(length=36), nullable=False, comment="Author"),
        sa.Column("body", sa.Text(), nullable=False, comment="The note"),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_team_note_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_team_note_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_team_note")),
        comment="Team notes about an application",
    )
    op.create_index(
        op.f("ix_team_note_application_id"),
        "team_note",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_team_note_user_id"), "team_note", ["user_id"], unique=False
    )
    op.create_table(
        "test_question",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="Campaign"
        ),
        sa.Column("skill_id", sa.String(length=36), nullable=False, comment="Skill"),
        sa.Column(
            "type",
            sa.String(length=20),
            nullable=False,
            comment="choice / written / case / code",
        ),
        sa.Column("body", sa.Text(), nullable=False, comment="The question"),
        sa.Column(
            "marks", sa.Integer(), nullable=False, comment="Weight inside the test"
        ),
        sa.Column(
            "options",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="choice: the options",
        ),
        sa.Column(
            "correct_option",
            sa.Integer(),
            nullable=True,
            comment="choice: index of the answer. Never sent to a candidate",
        ),
        sa.Column(
            "expected_points",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="What a good answer covers. Never sent to a candidate",
        ),
        sa.Column(
            "code",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="code: {starter: {language: code}, sample_tests: [{input, output}], hidden_tests: [{input, output}]}. Hidden tests never go to a candidate",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("'person'"),
            nullable=False,
            comment="ai / person / bank",
        ),
        sa.Column(
            "approved_by", sa.String(length=36), nullable=True, comment="Who approved"
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Empty while a draft",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order in the test",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "source IN ('ai', 'person', 'bank')", name="ck_test_question_source_allowed"
        ),
        sa.CheckConstraint(
            "type IN ('choice', 'written', 'case', 'code')",
            name="ck_test_question_type_allowed",
        ),
        sa.CheckConstraint("marks BETWEEN 1 AND 100", name="ck_test_question_marks"),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["app_user.id"], name=op.f("fk_test_question_approved_by")
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_test_question_campaign_id")
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"], ["campaign_skill.id"], name=op.f("fk_test_question_skill_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_test_question")),
        comment="Questions of the online test",
    )
    op.create_index(
        op.f("ix_test_question_approved_by"),
        "test_question",
        ["approved_by"],
        unique=False,
    )
    op.create_index(
        "ix_test_question_campaign_id_position",
        "test_question",
        ["campaign_id", "position"],
        unique=False,
    )
    op.create_index(
        op.f("ix_test_question_skill_id"), "test_question", ["skill_id"], unique=False
    )
    op.create_table(
        "attempt_warning",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column(
            "client_id",
            sa.String(length=64),
            nullable=False,
            comment="Created in the browser, stops duplicates",
        ),
        sa.Column(
            "type", sa.String(length=20), nullable=False, comment="What was noticed"
        ),
        sa.Column(
            "happened_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When, kept inside the attempt's time",
        ),
        sa.Column("seconds", sa.Integer(), nullable=True, comment="How long"),
        sa.Column(
            "characters",
            sa.Integer(),
            nullable=True,
            comment="How many were copied or pasted; never the text",
        ),
        sa.Column(
            "place",
            sa.String(length=120),
            server_default=sa.text("''"),
            nullable=False,
            comment="Such as Question 3",
        ),
        sa.Column(
            "explanation",
            sa.String(length=300),
            nullable=True,
            comment="The candidate's words",
        ),
        sa.Column(
            "review",
            sa.String(length=20),
            nullable=True,
            comment="concern / no_problem / not_sure; empty until checked",
        ),
        sa.Column("review_note", sa.Text(), nullable=True, comment="The team's note"),
        sa.Column(
            "reviewed_by", sa.String(length=36), nullable=True, comment="Who checked"
        ),
        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it was checked",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "review IN ('concern', 'no_problem', 'not_sure')",
            name="ck_attempt_warning_review_allowed",
        ),
        sa.CheckConstraint(
            "type IN ('left_screen', 'other_window', 'closed_full_screen', 'copied', 'pasted', 'no_face', 'many_faces')",
            name="ck_attempt_warning_type_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["attempt.id"], name=op.f("fk_attempt_warning_attempt_id")
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["app_user.id"],
            name=op.f("fk_attempt_warning_reviewed_by"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attempt_warning")),
        comment="What the browser noticed during a step",
    )
    op.create_index(
        op.f("ix_attempt_warning_reviewed_by"),
        "attempt_warning",
        ["reviewed_by"],
        unique=False,
    )
    op.create_index(
        "uq_attempt_warning_attempt_id_client_id",
        "attempt_warning",
        ["attempt_id", "client_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "interview_turn",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column("position", sa.Integer(), nullable=False, comment="Order, from 0"),
        sa.Column(
            "question_id",
            sa.String(length=36),
            nullable=True,
            comment="Empty for the question about the candidate's own test answer",
        ),
        sa.Column(
            "test_question_id",
            sa.String(length=36),
            nullable=True,
            comment="own_answer: the test question it is about",
        ),
        sa.Column(
            "asked_by",
            sa.String(length=20),
            nullable=False,
            comment="hr / domain / manager",
        ),
        sa.Column(
            "kind",
            sa.String(length=20),
            nullable=False,
            comment="question / follow_up / own_answer",
        ),
        sa.Column(
            "parent_id",
            sa.String(length=36),
            nullable=True,
            comment="follow_up: the question it belongs to",
        ),
        sa.Column("skill_id", sa.String(length=36), nullable=False, comment="Skill"),
        sa.Column("body", sa.Text(), nullable=False, comment="The question as asked"),
        sa.Column(
            "answer",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="The answer; empty when skipped",
        ),
        sa.Column(
            "asked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="When asked",
        ),
        sa.Column(
            "answered_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When answered or skipped",
        ),
        sa.Column(
            "request_id",
            sa.String(length=64),
            nullable=True,
            comment="A repeated send does not add a second answer",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "asked_by IN ('hr', 'domain', 'manager')",
            name="ck_interview_turn_asked_by_allowed",
        ),
        sa.CheckConstraint(
            "kind IN ('question', 'follow_up', 'own_answer')",
            name="ck_interview_turn_kind_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["attempt.id"], name=op.f("fk_interview_turn_attempt_id")
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["interview_turn.id"],
            name=op.f("fk_interview_turn_parent_id"),
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["interview_question.id"],
            name=op.f("fk_interview_turn_question_id"),
        ),
        sa.ForeignKeyConstraint(
            ["skill_id"], ["campaign_skill.id"], name=op.f("fk_interview_turn_skill_id")
        ),
        sa.ForeignKeyConstraint(
            ["test_question_id"],
            ["test_question.id"],
            name=op.f("fk_interview_turn_test_question_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_turn")),
        comment="Questions and answers of an interview. No recording is kept",
    )
    op.create_index(
        op.f("ix_interview_turn_parent_id"),
        "interview_turn",
        ["parent_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_turn_question_id"),
        "interview_turn",
        ["question_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_turn_skill_id"), "interview_turn", ["skill_id"], unique=False
    )
    op.create_index(
        op.f("ix_interview_turn_test_question_id"),
        "interview_turn",
        ["test_question_id"],
        unique=False,
    )
    op.create_index(
        "uq_interview_turn_attempt_id_position",
        "interview_turn",
        ["attempt_id", "position"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_interview_turn_attempt_id_request_id",
        "interview_turn",
        ["attempt_id", "request_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "test_answer",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column(
            "question_id", sa.String(length=36), nullable=False, comment="Question"
        ),
        sa.Column(
            "value",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment='{"option": 1}, {"text": ""} or {"language": "", "code": ""}',
        ),
        sa.Column(
            "saved_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Last saved",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["attempt.id"], name=op.f("fk_test_answer_attempt_id")
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["test_question.id"],
            name=op.f("fk_test_answer_question_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_test_answer")),
        comment="Answers of the online test",
    )
    op.create_index(
        op.f("ix_test_answer_question_id"), "test_answer", ["question_id"], unique=False
    )
    op.create_index(
        "uq_test_answer_attempt_id_question_id",
        "test_answer",
        ["attempt_id", "question_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "mark",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column(
            "question_id",
            sa.String(length=36),
            nullable=True,
            comment="Test question, or empty",
        ),
        sa.Column(
            "turn_id",
            sa.String(length=36),
            nullable=True,
            comment="Interview question, or empty",
        ),
        sa.Column(
            "score",
            sa.Integer(),
            nullable=True,
            comment="0 to 100; empty when a person must mark it",
        ),
        sa.Column(
            "marked_by",
            sa.String(length=20),
            nullable=False,
            comment="key / tests / ai / person",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why this mark",
        ),
        sa.Column(
            "quote",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Exact words from the answer",
        ),
        sa.Column(
            "first_score",
            sa.Integer(),
            nullable=True,
            comment="The first value, kept when a person changes the mark",
        ),
        sa.Column(
            "first_marked_by",
            sa.String(length=20),
            nullable=True,
            comment="Who gave the first value",
        ),
        sa.Column(
            "changed_by", sa.String(length=36), nullable=True, comment="Who changed"
        ),
        sa.Column(
            "changed_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When a person changed it",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "marked_by IN ('key', 'tests', 'ai', 'person')",
            name="ck_mark_marked_by_allowed",
        ),
        sa.CheckConstraint(
            "num_nonnulls(question_id, turn_id) = 1", name="ck_mark_one_answer"
        ),
        sa.CheckConstraint("score BETWEEN 0 AND 100", name="ck_mark_score"),
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["attempt.id"], name=op.f("fk_mark_attempt_id")
        ),
        sa.ForeignKeyConstraint(
            ["changed_by"], ["app_user.id"], name=op.f("fk_mark_changed_by")
        ),
        sa.ForeignKeyConstraint(
            ["question_id"], ["test_question.id"], name=op.f("fk_mark_question_id")
        ),
        sa.ForeignKeyConstraint(
            ["turn_id"], ["interview_turn.id"], name=op.f("fk_mark_turn_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mark")),
        comment="Marks for single answers",
    )
    op.create_index(op.f("ix_mark_changed_by"), "mark", ["changed_by"], unique=False)
    op.create_index(op.f("ix_mark_question_id"), "mark", ["question_id"], unique=False)
    op.create_index(op.f("ix_mark_turn_id"), "mark", ["turn_id"], unique=False)
    op.create_index(
        "uq_mark_attempt_id_question_id",
        "mark",
        ["attempt_id", "question_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND question_id IS NOT NULL"),
    )
    op.create_index(
        "uq_mark_attempt_id_turn_id",
        "mark",
        ["attempt_id", "turn_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND turn_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_table("mark")
    op.drop_table("test_answer")
    op.drop_table("interview_turn")
    op.drop_table("attempt_warning")
    op.drop_table("test_question")
    op.drop_table("team_note")
    op.drop_table("step_left_out")
    op.drop_table("second_try")
    op.drop_table("resume")
    op.drop_table("rating")
    op.drop_table("notice_acceptance")
    op.drop_table("message")
    op.drop_table("interview_window")
    op.drop_table("interview_question")
    op.drop_table("help_request")
    op.drop_table("deletion_request")
    op.drop_table("decision")
    op.drop_table("candidate_link")
    op.drop_table("attempt")
    op.drop_table("campaign_step")
    op.drop_table("campaign_skill")
    op.drop_table("campaign_rule")
    op.drop_table("campaign_reviewer")
    op.drop_table("campaign_approval")
    op.drop_table("application")
    op.drop_table("saved_question")
    op.drop_table("candidate")
    op.drop_table("campaign")
