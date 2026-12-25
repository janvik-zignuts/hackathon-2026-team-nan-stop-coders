"""create phase 1 tables

Revision ID: a5e96b0c2bfa
Revises:
Create Date: 2026-12-25 11:29:59.745153

"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "a5e96b0c2bfa"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "access_module",
        sa.Column(
            "code",
            sa.String(length=80),
            nullable=False,
            comment="Stable module key e.g. campaigns",
        ),
        sa.Column(
            "name", sa.String(length=120), nullable=False, comment="Display label"
        ),
        sa.Column("description", sa.Text(), nullable=True, comment="Module purpose"),
        sa.Column(
            "is_core",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Core modules are always on: dashboard, team, settings",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order in the menu",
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_access_module")),
        sa.UniqueConstraint("code", name=op.f("uq_access_module_code")),
        comment="Fixed list of modules",
    )
    op.create_table(
        "app_user",
        sa.Column("name", sa.String(length=200), nullable=False, comment="Full name"),
        sa.Column(
            "email",
            sa.String(length=200),
            nullable=False,
            comment="Saved in small letters",
        ),
        sa.Column(
            "password_hash",
            sa.Text(),
            nullable=False,
            comment="Hashed password, never the real one",
        ),
        sa.Column(
            "is_platform_admin",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Verviq team only; can never be set by sign-up",
        ),
        sa.Column(
            "is_demo",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Marks demo accounts",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="Off blocks login at once",
        ),
        sa.Column(
            "email_verified_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the email was confirmed",
        ),
        sa.Column(
            "failed_login_count",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Wrong passwords in a row; reset after a successful login",
        ),
        sa.Column(
            "locked_until",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Login is blocked until this time",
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_app_user")),
        comment="Everyone who logs in. Candidates are not here",
    )
    op.create_index(
        "uq_app_user_email",
        "app_user",
        [sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation",
        sa.Column(
            "name", sa.String(length=200), nullable=False, comment="Organisation name"
        ),
        sa.Column(
            "slug",
            sa.String(length=200),
            nullable=False,
            comment="Short name for web addresses",
        ),
        sa.Column(
            "industry",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Type of business",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
            comment="pending / invited / active / inactive / rejected",
        ),
        sa.Column(
            "join_method",
            sa.String(length=20),
            server_default=sa.text("'request'"),
            nullable=False,
            comment="request / platform_invite",
        ),
        sa.Column(
            "brand_colour",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="Colour used in their workspace",
        ),
        sa.Column(
            "logo_file_id", sa.String(length=36), nullable=True, comment="Logo file"
        ),
        sa.Column(
            "is_demo",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Marks demo organisations",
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
        sa.CheckConstraint(
            "join_method IN ('request', 'platform_invite')",
            name="ck_organisation_join_method_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
            name="ck_organisation_status_allowed",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation")),
        comment="Companies using Verviq",
    )
    op.create_index(
        op.f("ix_organisation_logo_file_id"),
        "organisation",
        ["logo_file_id"],
        unique=False,
    )
    op.create_index("ix_organisation_status", "organisation", ["status"], unique=False)
    op.create_index(
        "uq_organisation_slug",
        "organisation",
        [sa.text("lower(slug)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "plan",
        sa.Column(
            "code", sa.String(length=40), nullable=False, comment="Fixed short name"
        ),
        sa.Column(
            "name",
            sa.String(length=120),
            nullable=False,
            comment="Name shown on screen",
        ),
        sa.Column(
            "description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="What the plan includes",
        ),
        sa.Column(
            "price_minor",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Price in paise: 100 = 1 rupee",
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            server_default=sa.text("'INR'"),
            nullable=False,
            comment="Currency code",
        ),
        sa.Column(
            "included_credits",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Credits given with the plan",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="Can be assigned",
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
        sa.CheckConstraint(
            "price_minor >= 0 AND included_credits >= 0",
            name="ck_plan_price_minor_range",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plan")),
        sa.UniqueConstraint("code", name=op.f("uq_plan_code")),
        comment="Plans created by the platform admin",
    )
    op.create_table(
        "ai_interviewer",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=True,
            comment="Empty for platform interviewers",
        ),
        sa.Column(
            "role_type",
            sa.String(length=20),
            nullable=False,
            comment="hr / field / management",
        ),
        sa.Column(
            "field",
            sa.String(length=40),
            server_default=sa.text("''"),
            nullable=False,
            comment="For the field expert; blank fits any field",
        ),
        sa.Column(
            "name",
            sa.String(length=120),
            nullable=False,
            comment="Name shown to the candidate",
        ),
        sa.Column(
            "avatar_key",
            sa.String(length=80),
            nullable=False,
            comment="Which built-in avatar to show",
        ),
        sa.Column(
            "voice",
            sa.String(length=80),
            nullable=False,
            comment="Voice name from the voice service",
        ),
        sa.Column(
            "instructions",
            sa.Text(),
            nullable=False,
            comment="How the interviewer behaves",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="Can be used in new interviews",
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
        sa.CheckConstraint(
            "role_type IN ('hr', 'field', 'management')",
            name="ck_ai_interviewer_role_type_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_ai_interviewer_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_interviewer")),
        comment="The AI interviewers admins can edit",
    )
    op.create_index(
        op.f("ix_ai_interviewer_organisation_id"),
        "ai_interviewer",
        ["organisation_id"],
        unique=False,
    )
    op.create_table(
        "assessment_template",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "name", sa.String(length=200), nullable=False, comment="Template name"
        ),
        sa.Column(
            "data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="Rounds, skills, time limits and weights; copied to the job when assigned",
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
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_assessment_template_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assessment_template")),
        comment="Reusable set of rounds",
    )
    op.create_index(
        op.f("ix_assessment_template_organisation_id"),
        "assessment_template",
        ["organisation_id"],
        unique=False,
    )
    op.create_table(
        "audit_event",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=True,
            comment="Empty only for platform-level events",
        ),
        sa.Column(
            "actor_id",
            sa.String(length=36),
            nullable=True,
            comment="Empty for system actions and candidates; see actor_label",
        ),
        sa.Column(
            "actor_label",
            sa.String(length=200),
            nullable=False,
            comment="Name at the time, or system / candidate",
        ),
        sa.Column(
            "action",
            sa.String(length=200),
            nullable=False,
            comment="What happened, such as role.updated",
        ),
        sa.Column(
            "entity_type",
            sa.String(length=40),
            nullable=False,
            comment="Table that changed",
        ),
        sa.Column(
            "entity_id",
            sa.String(length=200),
            nullable=False,
            comment="Record that changed",
        ),
        sa.Column(
            "before",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="Old values; no secrets",
        ),
        sa.Column(
            "after",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="New values; no secrets",
        ),
        sa.Column(
            "request_id",
            sa.String(length=64),
            nullable=True,
            comment="Same ID as in the error log",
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
        sa.ForeignKeyConstraint(
            ["actor_id"], ["app_user.id"], name=op.f("fk_audit_event_actor_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_audit_event_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_event")),
        comment="Who changed what; rows are never edited",
    )
    op.create_index(
        op.f("ix_audit_event_actor_id"), "audit_event", ["actor_id"], unique=False
    )
    op.create_index(
        op.f("ix_audit_event_organisation_id"),
        "audit_event",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "ix_audit_event_organisation_id_created_at",
        "audit_event",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "background_job",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=True,
            comment="Owner organisation",
        ),
        sa.Column(
            "kind",
            sa.String(length=40),
            nullable=False,
            comment="Type of work, such as resume_match",
        ),
        sa.Column(
            "subject_type",
            sa.String(length=40),
            nullable=False,
            comment="Table that subject_id belongs to",
        ),
        sa.Column(
            "subject_id",
            sa.String(length=36),
            nullable=False,
            comment="Record the work is about",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'queued'"),
            nullable=False,
            comment="queued / running / done / failed",
        ),
        sa.Column(
            "attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Tries so far",
        ),
        sa.Column(
            "max_attempts",
            sa.Integer(),
            server_default=sa.text("3"),
            nullable=False,
            comment="Stops after this many tries",
        ),
        sa.Column(
            "run_after",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Do not start before this",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it started",
        ),
        sa.Column(
            "finished_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it ended",
        ),
        sa.Column(
            "error_code",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Short error code; no personal data",
        ),
        sa.Column(
            "idempotency_key",
            sa.String(length=200),
            nullable=True,
            comment="Stops the same task being created twice",
        ),
        sa.Column(
            "locked_by",
            sa.String(length=120),
            nullable=True,
            comment="Which worker is running the task",
        ),
        sa.Column(
            "lease_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="After this time another worker may take over",
        ),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="Small extra input; no personal data",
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
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'done', 'failed')",
            name="ck_background_job_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_background_job_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_background_job")),
        sa.UniqueConstraint(
            "idempotency_key", name=op.f("uq_background_job_idempotency_key")
        ),
        comment="Slow work waiting for the worker",
    )
    op.create_index(
        op.f("ix_background_job_organisation_id"),
        "background_job",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "ix_background_job_status_run_after",
        "background_job",
        ["status", "run_after"],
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
        sa.Column("name", sa.String(length=200), nullable=False, comment="Full name"),
        sa.Column(
            "email",
            sa.String(length=200),
            nullable=False,
            comment="Saved in small letters",
        ),
        sa.Column(
            "phone",
            sa.String(length=40),
            server_default=sa.text("''"),
            nullable=False,
            comment="Phone number",
        ),
        sa.Column(
            "location",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="City",
        ),
        sa.Column(
            "degree",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Highest degree",
        ),
        sa.Column(
            "graduation_year", sa.Integer(), nullable=True, comment="Year of graduation"
        ),
        sa.Column(
            "marks_percent",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Marks, 0 to 100",
        ),
        sa.Column(
            "experience_years",
            sa.Numeric(precision=4, scale=1),
            nullable=True,
            comment="Years of experience",
        ),
        sa.Column(
            "reuse_allowed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Candidate agreed to be considered for other jobs",
        ),
        sa.Column(
            "is_sample",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Marks sample data",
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
        sa.CheckConstraint(
            "marks_percent BETWEEN 0 AND 100", name="ck_candidate_marks_percent_range"
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_candidate_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate")),
        sa.UniqueConstraint(
            "id", "organisation_id", name="uq_candidate_id_organisation"
        ),
        comment="People being assessed",
    )
    op.create_index(
        op.f("ix_candidate_organisation_id"),
        "candidate",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "ix_candidate_organisation_id_created_at",
        "candidate",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "uq_candidate_organisation_id_email",
        "candidate",
        ["organisation_id", sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "credit_wallet",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "balance",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Never below 0; changes only together with a credit_transaction",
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
        sa.CheckConstraint("balance >= 0", name="ck_credit_wallet_balance_range"),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_credit_wallet_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_credit_wallet")),
        sa.UniqueConstraint(
            "organisation_id", name=op.f("uq_credit_wallet_organisation_id")
        ),
        comment="Current credit balance",
    )
    op.create_table(
        "gd_topic",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=True,
            comment="Empty for platform topics",
        ),
        sa.Column("title", sa.String(length=200), nullable=False, comment="The topic"),
        sa.Column(
            "description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Background for the moderator",
        ),
        sa.Column(
            "field",
            sa.String(length=40),
            server_default=sa.text("''"),
            nullable=False,
            comment="Blank fits any field",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="Can be used in new discussions",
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
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_gd_topic_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_topic")),
        comment="Group discussion topic library",
    )
    op.create_index(
        op.f("ix_gd_topic_organisation_id"),
        "gd_topic",
        ["organisation_id"],
        unique=False,
    )
    op.create_table(
        "membership",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "user_id", sa.String(length=36), nullable=False, comment="The person"
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
            comment="active / inactive",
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
        sa.CheckConstraint(
            "status IN ('active', 'inactive')", name="ck_membership_status_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_membership_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_membership_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membership")),
        sa.UniqueConstraint(
            "id", "organisation_id", name="uq_membership_id_organisation"
        ),
        comment="Links a person to an organisation",
    )
    op.create_index(
        op.f("ix_membership_organisation_id"),
        "membership",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_user_id"), "membership", ["user_id"], unique=False
    )
    op.create_index(
        "uq_membership_organisation_id_user_id",
        "membership",
        ["organisation_id", "user_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation_module",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "module_id", sa.String(length=36), nullable=False, comment="The module"
        ),
        sa.Column(
            "is_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="No row or false means off",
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
        sa.ForeignKeyConstraint(
            ["module_id"],
            ["access_module.id"],
            name=op.f("fk_organisation_module_module_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_module_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_module")),
        comment="Which modules an organisation has",
    )
    op.create_index(
        op.f("ix_organisation_module_module_id"),
        "organisation_module",
        ["module_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_organisation_module_organisation_id"),
        "organisation_module",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "uq_organisation_module_organisation_id_module_id",
        "organisation_module",
        ["organisation_id", "module_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation_plan",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column("plan_id", sa.String(length=36), nullable=False, comment="The plan"),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
            comment="active / expired / cancelled",
        ),
        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Start",
        ),
        sa.Column(
            "ends_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="End; empty means no end date",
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
        sa.CheckConstraint(
            "status IN ('active', 'expired', 'cancelled')",
            name="ck_organisation_plan_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_plan_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["plan.id"], name=op.f("fk_organisation_plan_plan_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_plan")),
        comment="Which plan an organisation is on",
    )
    op.create_index(
        op.f("ix_organisation_plan_organisation_id"),
        "organisation_plan",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_organisation_plan_plan_id"),
        "organisation_plan",
        ["plan_id"],
        unique=False,
    )
    op.create_index(
        "uq_organisation_plan_organisation_id",
        "organisation_plan",
        ["organisation_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND status = 'active'"),
    )
    op.create_table(
        "organisation_role",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Role owner",
        ),
        sa.Column(
            "code",
            sa.String(length=40),
            nullable=True,
            comment="organisation_admin / recruiter / member; empty for custom roles",
        ),
        sa.Column(
            "name",
            sa.String(length=120),
            nullable=False,
            comment="Unique name within organisation",
        ),
        sa.Column("description", sa.Text(), nullable=True, comment="Role purpose"),
        sa.Column(
            "is_system",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Protect built-in roles from deletion",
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
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_role_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_role")),
        sa.UniqueConstraint(
            "id", "organisation_id", name="uq_organisation_role_id_organisation"
        ),
        comment="Roles inside one organisation",
    )
    op.create_index(
        op.f("ix_organisation_role_organisation_id"),
        "organisation_role",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "uq_organisation_role_organisation_id_code",
        "organisation_role",
        ["organisation_id", "code"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_organisation_role_organisation_id_name",
        "organisation_role",
        ["organisation_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation_status_event",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "from_status",
            sa.String(length=20),
            nullable=True,
            comment="pending / invited / active / inactive / rejected",
        ),
        sa.Column(
            "to_status",
            sa.String(length=20),
            nullable=False,
            comment="pending / invited / active / inactive / rejected",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why it changed, such as the reason for rejection",
        ),
        sa.Column(
            "actor_id",
            sa.String(length=36),
            nullable=True,
            comment="Who changed it; empty for the first request",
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
        sa.CheckConstraint(
            "from_status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
            name="ck_organisation_status_event_from_status_allowed",
        ),
        sa.CheckConstraint(
            "to_status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
            name="ck_organisation_status_event_to_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["app_user.id"],
            name=op.f("fk_organisation_status_event_actor_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_status_event_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_status_event")),
        comment="History of approvals, rejections and deactivations",
    )
    op.create_index(
        op.f("ix_organisation_status_event_actor_id"),
        "organisation_status_event",
        ["actor_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_organisation_status_event_organisation_id"),
        "organisation_status_event",
        ["organisation_id"],
        unique=False,
    )
    op.create_table(
        "payment",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "plan_id", sa.String(length=36), nullable=True, comment="Plan paid for"
        ),
        sa.Column(
            "credits",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Credits bought",
        ),
        sa.Column(
            "amount_minor",
            sa.Integer(),
            nullable=False,
            comment="Amount in paise: 100 = 1 rupee",
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            server_default=sa.text("'INR'"),
            nullable=False,
            comment="Currency code",
        ),
        sa.Column(
            "method",
            sa.String(length=20),
            nullable=False,
            comment="bank_transfer / upi / cash / other",
        ),
        sa.Column(
            "reference",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Bank or receipt number; never card or bank account details",
        ),
        sa.Column(
            "note",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Extra details",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'paid'"),
            nullable=False,
            comment="pending / paid / failed / refunded",
        ),
        sa.Column(
            "paid_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it was paid",
        ),
        sa.Column(
            "provider",
            sa.String(length=20),
            server_default=sa.text("'manual'"),
            nullable=False,
            comment="manual now; razorpay later",
        ),
        sa.Column(
            "provider_order_id",
            sa.String(length=100),
            nullable=True,
            comment="For online checkout later",
        ),
        sa.Column(
            "provider_payment_id",
            sa.String(length=100),
            nullable=True,
            comment="For online checkout later",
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
        sa.CheckConstraint(
            "method IN ('bank_transfer', 'upi', 'cash', 'other')",
            name="ck_payment_method_allowed",
        ),
        sa.CheckConstraint(
            "provider IN ('manual', 'razorpay')", name="ck_payment_provider_allowed"
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'paid', 'failed', 'refunded')",
            name="ck_payment_status_allowed",
        ),
        sa.CheckConstraint("amount_minor >= 0", name="ck_payment_amount_minor_range"),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_payment_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["plan.id"], name=op.f("fk_payment_plan_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment")),
        sa.UniqueConstraint(
            "provider_order_id", name=op.f("uq_payment_provider_order_id")
        ),
        sa.UniqueConstraint(
            "provider_payment_id", name=op.f("uq_payment_provider_payment_id")
        ),
        comment="Payment records added by the platform admin",
    )
    op.create_index(
        op.f("ix_payment_organisation_id"), "payment", ["organisation_id"], unique=False
    )
    op.create_index(
        "ix_payment_organisation_id_created_at",
        "payment",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_index(op.f("ix_payment_plan_id"), "payment", ["plan_id"], unique=False)
    op.create_table(
        "permission",
        sa.Column(
            "module_id",
            sa.String(length=36),
            nullable=False,
            comment="Module owning permission",
        ),
        sa.Column(
            "code",
            sa.String(length=120),
            nullable=False,
            comment="Stable code e.g. campaigns.read",
        ),
        sa.Column(
            "description", sa.Text(), nullable=True, comment="Meaning of this action"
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
        sa.ForeignKeyConstraint(
            ["module_id"], ["access_module.id"], name=op.f("fk_permission_module_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permission")),
        sa.UniqueConstraint("code", name=op.f("uq_permission_code")),
        comment="Fixed list of actions in each module",
    )
    op.create_index(
        op.f("ix_permission_module_id"), "permission", ["module_id"], unique=False
    )
    op.create_table(
        "user_session",
        sa.Column(
            "user_id", sa.String(length=36), nullable=False, comment="The person"
        ),
        sa.Column(
            "token_hash",
            sa.String(length=200),
            nullable=False,
            comment="Hash of the cookie value",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Login ends at this time",
        ),
        sa.Column(
            "revoked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Set on logout or when access is removed",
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
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_user_session_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_session")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_session_token_hash")),
        comment="Logged-in sessions; can be cancelled at once",
    )
    op.create_index(
        op.f("ix_user_session_user_id"), "user_session", ["user_id"], unique=False
    )
    op.create_index(
        "ix_user_session_user_id_expires_at",
        "user_session",
        ["user_id", "expires_at"],
        unique=False,
    )
    op.create_table(
        "campaign",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "name",
            sa.String(length=200),
            nullable=False,
            comment="Job name in the list",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'draft'"),
            nullable=False,
            comment="draft / open / paused / closed",
        ),
        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Opening date",
        ),
        sa.Column(
            "ends_at", sa.DateTime(timezone=True), nullable=True, comment="Closing date"
        ),
        sa.Column(
            "public_slug",
            sa.String(length=200),
            nullable=True,
            comment="Public apply link (Phase 2)",
        ),
        sa.Column(
            "first_round_access",
            sa.String(length=20),
            server_default=sa.text("'open'"),
            nullable=False,
            comment="Whether round 1 opens at once",
        ),
        sa.Column(
            "template_key",
            sa.String(length=40),
            server_default=sa.text("'blank'"),
            nullable=False,
            comment="Starting template (Phase 2)",
        ),
        sa.Column(
            "duplicated_from",
            sa.String(length=36),
            nullable=True,
            comment="Job it was copied from",
        ),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it was opened",
        ),
        sa.Column(
            "locked_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Set at the first invite; criteria and weights cannot change after this",
        ),
        sa.Column(
            "page_content",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="Public page text (Phase 2)",
        ),
        sa.Column(
            "is_sample",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Marks sample data",
        ),
        sa.Column(
            "assessment_template_id",
            sa.String(length=36),
            nullable=True,
            comment="Template assigned to this job",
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
        sa.CheckConstraint(
            "first_round_access IN ('open', 'manual')",
            name="ck_campaign_first_round_access_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'open', 'paused', 'closed')",
            name="ck_campaign_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["assessment_template_id"],
            ["assessment_template.id"],
            name=op.f("fk_campaign_assessment_template_id"),
        ),
        sa.ForeignKeyConstraint(
            ["duplicated_from"],
            ["campaign.id"],
            name=op.f("fk_campaign_duplicated_from"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_campaign_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaign")),
        sa.UniqueConstraint(
            "id", "organisation_id", name="uq_campaign_id_organisation"
        ),
        sa.UniqueConstraint("public_slug", name=op.f("uq_campaign_public_slug")),
        comment='One job. Shown as "Job" on screen',
    )
    op.create_index(
        op.f("ix_campaign_assessment_template_id"),
        "campaign",
        ["assessment_template_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_campaign_duplicated_from"),
        "campaign",
        ["duplicated_from"],
        unique=False,
    )
    op.create_index(
        op.f("ix_campaign_organisation_id"),
        "campaign",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "ix_campaign_organisation_id_status",
        "campaign",
        ["organisation_id", "status"],
        unique=False,
    )
    op.create_table(
        "membership_module",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "membership_id", sa.String(length=36), nullable=False, comment="The member"
        ),
        sa.Column(
            "module_id", sa.String(length=36), nullable=False, comment="The module"
        ),
        sa.Column(
            "is_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="No row means follow the role; false means off. Can never add access",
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
        sa.ForeignKeyConstraint(
            ["membership_id", "organisation_id"],
            ["membership.id", "membership.organisation_id"],
            name="fk_membership_module_membership_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_membership_module_membership_id"),
        ),
        sa.ForeignKeyConstraint(
            ["module_id"],
            ["access_module.id"],
            name=op.f("fk_membership_module_module_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_membership_module_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membership_module")),
        comment="Switches a module off for one member",
    )
    op.create_index(
        op.f("ix_membership_module_membership_id"),
        "membership_module",
        ["membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_module_module_id"),
        "membership_module",
        ["module_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_module_organisation_id"),
        "membership_module",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "uq_membership_module_membership_id_module_id",
        "membership_module",
        ["membership_id", "module_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "membership_role",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Tenant scope for composite constraints",
        ),
        sa.Column(
            "membership_id",
            sa.String(length=36),
            nullable=False,
            comment="Active membership",
        ),
        sa.Column(
            "role_id",
            sa.String(length=36),
            nullable=False,
            comment="Role in the same organisation",
        ),
        sa.Column(
            "assigned_by_membership_id",
            sa.String(length=36),
            nullable=True,
            comment="Who assigned role",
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
        sa.ForeignKeyConstraint(
            ["assigned_by_membership_id"],
            ["membership.id"],
            name=op.f("fk_membership_role_assigned_by_membership_id"),
        ),
        sa.ForeignKeyConstraint(
            ["membership_id", "organisation_id"],
            ["membership.id", "membership.organisation_id"],
            name="fk_membership_role_membership_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["membership.id"],
            name=op.f("fk_membership_role_membership_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_membership_role_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_membership_role_role_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["organisation_role.id"],
            name=op.f("fk_membership_role_role_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_membership_role")),
        comment="Which roles a member has",
    )
    op.create_index(
        op.f("ix_membership_role_assigned_by_membership_id"),
        "membership_role",
        ["assigned_by_membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_role_membership_id"),
        "membership_role",
        ["membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_role_organisation_id"),
        "membership_role",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_membership_role_role_id"), "membership_role", ["role_id"], unique=False
    )
    op.create_index(
        "uq_membership_role_membership_id_role_id",
        "membership_role",
        ["membership_id", "role_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "organisation_settings",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="One settings record per organisation",
        ),
        sa.Column(
            "timezone",
            sa.String(length=64),
            server_default=sa.text("'Asia/Kolkata'"),
            nullable=False,
            comment="IANA timezone",
        ),
        sa.Column(
            "locale",
            sa.String(length=20),
            server_default=sa.text("'en-IN'"),
            nullable=False,
            comment="Language and format",
        ),
        sa.Column(
            "retention_days",
            sa.Integer(),
            nullable=True,
            comment="Retention policy after approval",
        ),
        sa.Column(
            "monitoring_defaults",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="Default proctoring settings (Phase 2)",
        ),
        sa.Column(
            "updated_by_membership_id",
            sa.String(length=36),
            nullable=True,
            comment="Who changed settings",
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
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_settings_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_membership_id"],
            ["membership.id"],
            name=op.f("fk_organisation_settings_updated_by_membership_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_settings")),
        sa.UniqueConstraint(
            "organisation_id", name=op.f("uq_organisation_settings_organisation_id")
        ),
        comment="Settings for one organisation",
    )
    op.create_index(
        op.f("ix_organisation_settings_updated_by_membership_id"),
        "organisation_settings",
        ["updated_by_membership_id"],
        unique=False,
    )
    op.create_table(
        "role_permission",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Tenant scope; enforce same tenant as role",
        ),
        sa.Column(
            "role_id",
            sa.String(length=36),
            nullable=False,
            comment="Organisation-specific role",
        ),
        sa.Column(
            "permission_id",
            sa.String(length=36),
            nullable=False,
            comment="Granted module action",
        ),
        sa.Column(
            "granted_by_membership_id",
            sa.String(length=36),
            nullable=True,
            comment="Who changed permission",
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
        sa.ForeignKeyConstraint(
            ["granted_by_membership_id"],
            ["membership.id"],
            name=op.f("fk_role_permission_granted_by_membership_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_role_permission_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permission.id"],
            name=op.f("fk_role_permission_permission_id"),
        ),
        sa.ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_role_permission_role_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["organisation_role.id"],
            name=op.f("fk_role_permission_role_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_role_permission")),
        comment="What each role can do",
    )
    op.create_index(
        op.f("ix_role_permission_granted_by_membership_id"),
        "role_permission",
        ["granted_by_membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_role_permission_organisation_id"),
        "role_permission",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_role_permission_permission_id"),
        "role_permission",
        ["permission_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_role_permission_role_id"), "role_permission", ["role_id"], unique=False
    )
    op.create_index(
        "uq_role_permission_role_id_permission_id",
        "role_permission",
        ["role_id", "permission_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "team_invite",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "email", sa.String(length=200), nullable=False, comment="Who is invited"
        ),
        sa.Column(
            "role_id",
            sa.String(length=36),
            nullable=False,
            comment="Role the person gets when they accept",
        ),
        sa.Column(
            "token_hash",
            sa.String(length=200),
            nullable=False,
            comment="Hash of the invite link",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
            comment="pending / accepted / cancelled / expired",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Link stops working after this",
        ),
        sa.Column(
            "invited_by",
            sa.String(length=36),
            nullable=True,
            comment="Who sent the invite",
        ),
        sa.Column(
            "accepted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the invite was accepted",
        ),
        sa.Column(
            "accepted_user_id",
            sa.String(length=36),
            nullable=True,
            comment="Account that accepted the invite",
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
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'cancelled', 'expired')",
            name="ck_team_invite_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["accepted_user_id"],
            ["app_user.id"],
            name=op.f("fk_team_invite_accepted_user_id"),
        ),
        sa.ForeignKeyConstraint(
            ["invited_by"], ["app_user.id"], name=op.f("fk_team_invite_invited_by")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_team_invite_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["role_id", "organisation_id"],
            ["organisation_role.id", "organisation_role.organisation_id"],
            name="fk_team_invite_role_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["organisation_role.id"], name=op.f("fk_team_invite_role_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_team_invite")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_team_invite_token_hash")),
        comment="Invites to join an organisation",
    )
    op.create_index(
        op.f("ix_team_invite_accepted_user_id"),
        "team_invite",
        ["accepted_user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_team_invite_invited_by"), "team_invite", ["invited_by"], unique=False
    )
    op.create_index(
        op.f("ix_team_invite_organisation_id"),
        "team_invite",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_team_invite_role_id"), "team_invite", ["role_id"], unique=False
    )
    op.create_index(
        "uq_team_invite_organisation_id_email",
        "team_invite",
        ["organisation_id", sa.text("lower(email)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND status = 'pending'"),
    )
    op.create_table(
        "ai_usage_event",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=True,
            comment="Owner organisation",
        ),
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=True, comment="The job"
        ),
        sa.Column(
            "feature",
            sa.String(length=40),
            nullable=False,
            comment="What the AI was used for",
        ),
        sa.Column(
            "provider", sa.String(length=40), nullable=False, comment="AI service"
        ),
        sa.Column(
            "model",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="AI model used",
        ),
        sa.Column(
            "prompt_version",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="Version of the AI instructions",
        ),
        sa.Column(
            "input_units",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Tokens sent",
        ),
        sa.Column(
            "output_units",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Tokens received",
        ),
        sa.Column(
            "seconds",
            sa.Numeric(precision=10, scale=2),
            server_default=sa.text("0"),
            nullable=False,
            comment="Audio length",
        ),
        sa.Column(
            "latency_ms",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="How long the call took",
        ),
        sa.Column(
            "status", sa.String(length=20), nullable=False, comment="success / failed"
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
        sa.CheckConstraint(
            "status IN ('success', 'failed')", name="ck_ai_usage_event_status_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_ai_usage_event_campaign_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_ai_usage_event_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_usage_event")),
        comment="What each AI call used",
    )
    op.create_index(
        op.f("ix_ai_usage_event_campaign_id"),
        "ai_usage_event",
        ["campaign_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ai_usage_event_organisation_id"),
        "ai_usage_event",
        ["organisation_id"],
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
            "campaign_id", sa.String(length=36), nullable=False, comment="The job"
        ),
        sa.Column(
            "candidate_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate",
        ),
        sa.Column(
            "stage",
            sa.String(length=20),
            server_default=sa.text("'added'"),
            nullable=False,
            comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
        ),
        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Stops two people overwriting each other",
        ),
        sa.Column(
            "unlocked_position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Highest round the candidate can open",
        ),
        sa.Column(
            "added_by",
            sa.String(length=20),
            server_default=sa.text("'recruiter'"),
            nullable=False,
            comment="recruiter / candidate",
        ),
        sa.Column(
            "extra_minutes",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Extra time allowed",
        ),
        sa.Column(
            "text_only",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Candidate types instead of speaking",
        ),
        sa.Column(
            "disabled_checks",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Proctoring checks turned off (Phase 2)",
        ),
        sa.Column(
            "marked_for_review",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Needs a person to look",
        ),
        sa.Column(
            "eligibility",
            sa.String(length=20),
            server_default=sa.text("'not_checked'"),
            nullable=False,
            comment="not_checked / eligible / not_eligible",
        ),
        sa.Column(
            "eligibility_note",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Reason for the eligibility result (Phase 2)",
        ),
        sa.Column(
            "is_sample",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="Marks sample data",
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
        sa.CheckConstraint(
            "added_by IN ('recruiter', 'candidate')",
            name="ck_application_added_by_allowed",
        ),
        sa.CheckConstraint(
            "eligibility IN ('not_checked', 'eligible', 'not_eligible')",
            name="ck_application_eligibility_allowed",
        ),
        sa.CheckConstraint(
            "stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_application_stage_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id", "organisation_id"],
            ["campaign.id", "campaign.organisation_id"],
            name="fk_application_campaign_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_application_campaign_id")
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id", "organisation_id"],
            ["candidate.id", "candidate.organisation_id"],
            name="fk_application_candidate_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["candidate_id"], ["candidate.id"], name=op.f("fk_application_candidate_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_application_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_application")),
        sa.UniqueConstraint(
            "id", "organisation_id", name="uq_application_id_organisation"
        ),
        comment="One candidate for one job",
    )
    op.create_index(
        op.f("ix_application_campaign_id"), "application", ["campaign_id"], unique=False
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
        "ix_application_organisation_id_stage",
        "application",
        ["organisation_id", "stage"],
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
        "campaign_round",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="The job"
        ),
        sa.Column(
            "type",
            sa.String(length=20),
            nullable=False,
            comment="interview / group_discussion / practical",
        ),
        sa.Column("name", sa.String(length=200), nullable=False, comment="Round name"),
        sa.Column("position", sa.Integer(), nullable=False, comment="Order"),
        sa.Column(
            "weight",
            sa.Integer(),
            nullable=False,
            comment="All round weights in one job total 100",
        ),
        sa.Column(
            "duration_minutes",
            sa.Integer(),
            server_default=sa.text("30"),
            nullable=False,
            comment="Time limit for this round",
        ),
        sa.Column(
            "pass_mark",
            sa.Integer(),
            nullable=True,
            comment="Guide only; never rejects anyone",
        ),
        sa.Column(
            "config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="Extra settings for this round type",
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
        sa.CheckConstraint(
            "type IN ('interview', 'group_discussion', 'practical')",
            name="ck_campaign_round_type_allowed",
        ),
        sa.CheckConstraint(
            "duration_minutes > 0", name="ck_campaign_round_duration_minutes_range"
        ),
        sa.CheckConstraint(
            "weight BETWEEN 0 AND 100", name="ck_campaign_round_weight_range"
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id", "organisation_id"],
            ["campaign.id", "campaign.organisation_id"],
            name="fk_campaign_round_campaign_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_campaign_round_campaign_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_campaign_round_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_campaign_round")),
        sa.UniqueConstraint(
            "id", "organisation_id", name="uq_campaign_round_id_organisation"
        ),
        comment="One round of a job",
    )
    op.create_index(
        op.f("ix_campaign_round_campaign_id"),
        "campaign_round",
        ["campaign_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_campaign_round_organisation_id"),
        "campaign_round",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "uq_campaign_round_campaign_id_position",
        "campaign_round",
        ["campaign_id", "position"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "job_skill",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="The job"
        ),
        sa.Column(
            "name", sa.String(length=200), nullable=False, comment="Skill or topic name"
        ),
        sa.Column(
            "kind",
            sa.String(length=20),
            server_default=sa.text("'skill'"),
            nullable=False,
            comment="skill / topic",
        ),
        sa.Column(
            "required",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="Must have, or nice to have",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("'manual'"),
            nullable=False,
            comment="manual / ai",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order",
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
        sa.CheckConstraint(
            "kind IN ('skill', 'topic')", name="ck_job_skill_kind_allowed"
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'ai')", name="ck_job_skill_source_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_job_skill_campaign_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_skill")),
        comment="Skills and topics for the job",
    )
    op.create_index(
        op.f("ix_job_skill_campaign_id"), "job_skill", ["campaign_id"], unique=False
    )
    op.create_index(
        "uq_job_skill_campaign_id_kind_name",
        "job_skill",
        ["campaign_id", "kind", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "rubric",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="The job"
        ),
        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Goes up when the criteria change",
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
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_rubric_campaign_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rubric")),
        comment="Scoring criteria for a job, by version",
    )
    op.create_index(
        op.f("ix_rubric_campaign_id"), "rubric", ["campaign_id"], unique=False
    )
    op.create_index(
        "uq_rubric_campaign_id_version",
        "rubric",
        ["campaign_id", "version"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "setup_draft",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="The job"
        ),
        sa.Column(
            "part",
            sa.String(length=20),
            nullable=False,
            comment="skills / rounds / questions / rubric",
        ),
        sa.Column(
            "ai_output",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
            comment="AI suggestion in a checked format",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("'manual'"),
            nullable=False,
            comment="manual / ai",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'empty'"),
            nullable=False,
            comment="empty / creating / ready / approved / failed",
        ),
        sa.Column(
            "approved_by",
            sa.String(length=36),
            nullable=True,
            comment="Who approved it",
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it was approved",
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
        sa.CheckConstraint(
            "part IN ('skills', 'rounds', 'questions', 'rubric')",
            name="ck_setup_draft_part_allowed",
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'ai')", name="ck_setup_draft_source_allowed"
        ),
        sa.CheckConstraint(
            "status IN ('empty', 'creating', 'ready', 'approved', 'failed')",
            name="ck_setup_draft_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["app_user.id"], name=op.f("fk_setup_draft_approved_by")
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"], ["campaign.id"], name=op.f("fk_setup_draft_campaign_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_setup_draft")),
        comment="AI drafts waiting for approval",
    )
    op.create_index(
        op.f("ix_setup_draft_approved_by"), "setup_draft", ["approved_by"], unique=False
    )
    op.create_index(
        op.f("ix_setup_draft_campaign_id"), "setup_draft", ["campaign_id"], unique=False
    )
    op.create_index(
        "uq_setup_draft_campaign_id_part",
        "setup_draft",
        ["campaign_id", "part"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "application_stage_event",
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "from_stage",
            sa.String(length=20),
            nullable=True,
            comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
        ),
        sa.Column(
            "to_stage",
            sa.String(length=20),
            nullable=False,
            comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
        ),
        sa.Column(
            "actor_id",
            sa.String(length=36),
            nullable=True,
            comment="Person who changed it",
        ),
        sa.Column(
            "actor_type",
            sa.String(length=20),
            server_default=sa.text("'person'"),
            nullable=False,
            comment="person / system / candidate",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why it changed",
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
        sa.CheckConstraint(
            "actor_type IN ('person', 'system', 'candidate')",
            name="ck_application_stage_event_actor_type_allowed",
        ),
        sa.CheckConstraint(
            "from_stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_application_stage_event_from_stage_allowed",
        ),
        sa.CheckConstraint(
            "to_stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_application_stage_event_to_stage_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["app_user.id"],
            name=op.f("fk_application_stage_event_actor_id"),
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_application_stage_event_application_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_application_stage_event")),
        comment="History of status changes",
    )
    op.create_index(
        op.f("ix_application_stage_event_actor_id"),
        "application_stage_event",
        ["actor_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_application_stage_event_application_id"),
        "application_stage_event",
        ["application_id"],
        unique=False,
    )
    op.create_table(
        "assessment",
        sa.Column(
            "round_id", sa.String(length=36), nullable=False, comment="The round"
        ),
        sa.Column(
            "title",
            sa.String(length=200),
            nullable=False,
            comment="Title shown to the candidate",
        ),
        sa.Column(
            "instructions",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Instructions for the candidate",
        ),
        sa.Column(
            "random_choice_count",
            sa.Integer(),
            nullable=True,
            comment="How many random questions to give (Phase 2)",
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
        sa.ForeignKeyConstraint(
            ["round_id"], ["campaign_round.id"], name=op.f("fk_assessment_round_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assessment")),
        sa.UniqueConstraint("round_id", name=op.f("uq_assessment_round_id")),
        comment="Question set for one round",
    )
    op.create_table(
        "candidate_access_token",
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "token_hash",
            sa.String(length=200),
            nullable=False,
            comment="Hash of the private link; after opening, the same value is kept in a secure cookie",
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
            comment="Set when a new link is made",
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
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_candidate_access_token_application_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_candidate_access_token")),
        sa.UniqueConstraint(
            "token_hash", name=op.f("uq_candidate_access_token_token_hash")
        ),
        comment="The private invite link for a candidate",
    )
    op.create_index(
        op.f("ix_candidate_access_token_application_id"),
        "candidate_access_token",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        "uq_candidate_access_token_application_id",
        "candidate_access_token",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND revoked_at IS NULL"),
    )
    op.create_table(
        "credit_transaction",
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
            comment="grant / purchase / usage / refund / adjustment",
        ),
        sa.Column(
            "amount",
            sa.Integer(),
            nullable=False,
            comment="Plus adds credits, minus uses them",
        ),
        sa.Column(
            "balance_after",
            sa.Integer(),
            nullable=False,
            comment="Balance after this change",
        ),
        sa.Column(
            "payment_id",
            sa.String(length=36),
            nullable=True,
            comment="Payment that bought the credits",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=True,
            comment="Candidate the credits were used for (Phase 2)",
        ),
        sa.Column("reason", sa.Text(), nullable=False, comment="Why it changed"),
        sa.Column(
            "idempotency_key",
            sa.String(length=200),
            nullable=False,
            comment="Stops the same change being counted twice",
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
        sa.CheckConstraint(
            "type IN ('grant', 'purchase', 'usage', 'refund', 'adjustment')",
            name="ck_credit_transaction_type_allowed",
        ),
        sa.CheckConstraint("amount <> 0", name="ck_credit_transaction_amount_range"),
        sa.CheckConstraint(
            "balance_after >= 0", name="ck_credit_transaction_balance_after_range"
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_credit_transaction_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_credit_transaction_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payment.id"],
            name=op.f("fk_credit_transaction_payment_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_credit_transaction")),
        sa.UniqueConstraint(
            "idempotency_key", name=op.f("uq_credit_transaction_idempotency_key")
        ),
        comment="Every credit change; rows are never edited",
    )
    op.create_index(
        op.f("ix_credit_transaction_application_id"),
        "credit_transaction",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_credit_transaction_organisation_id"),
        "credit_transaction",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        "ix_credit_transaction_organisation_id_created_at",
        "credit_transaction",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_credit_transaction_payment_id"),
        "credit_transaction",
        ["payment_id"],
        unique=False,
    )
    op.create_table(
        "file_asset",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=True,
            comment="Candidate application, for resumes",
        ),
        sa.Column(
            "kind",
            sa.String(length=20),
            nullable=False,
            comment="job_description / resume / logo",
        ),
        sa.Column(
            "storage_key",
            sa.String(length=500),
            nullable=False,
            comment="Location in private storage",
        ),
        sa.Column(
            "filename",
            sa.String(length=200),
            nullable=False,
            comment="Original file name",
        ),
        sa.Column(
            "mime_type",
            sa.String(length=200),
            nullable=False,
            comment="File type checked by the backend",
        ),
        sa.Column("size", sa.Integer(), nullable=False, comment="Size in bytes"),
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
        sa.CheckConstraint(
            "kind IN ('job_description', 'resume', 'logo')",
            name="ck_file_asset_kind_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_file_asset_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_file_asset_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_file_asset")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_file_asset_storage_key")),
        comment="Uploaded files; the file itself is in Backblaze",
    )
    op.create_index(
        op.f("ix_file_asset_application_id"),
        "file_asset",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_file_asset_organisation_id"),
        "file_asset",
        ["organisation_id"],
        unique=False,
    )
    op.create_table(
        "group_discussion",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="The job"
        ),
        sa.Column(
            "round_id",
            sa.String(length=36),
            nullable=False,
            comment="Group discussion round",
        ),
        sa.Column(
            "topic_id",
            sa.String(length=36),
            nullable=True,
            comment="Library topic; empty when AI wrote the topic",
        ),
        sa.Column("topic", sa.Text(), nullable=False, comment="Copy of the topic used"),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'lobby'"),
            nullable=False,
            comment="lobby / in_progress / completed / cancelled",
        ),
        sa.Column(
            "turn_limit",
            sa.Integer(),
            server_default=sa.text("12"),
            nullable=False,
            comment="Most turns in total",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("'library'"),
            nullable=False,
            comment="library / ai",
        ),
        sa.Column(
            "duration_minutes",
            sa.Integer(),
            server_default=sa.text("15"),
            nullable=False,
            comment="Total time",
        ),
        sa.Column(
            "turn_seconds",
            sa.Integer(),
            server_default=sa.text("60"),
            nullable=False,
            comment="Longest single turn",
        ),
        sa.Column(
            "current_participant_id",
            sa.String(length=36),
            nullable=True,
            comment="Who is speaking now; empty when it is the AI moderator",
        ),
        sa.Column(
            "turn_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the current turn started",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the discussion started",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the discussion ended",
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
        sa.CheckConstraint(
            "source IN ('library', 'ai')", name="ck_group_discussion_source_allowed"
        ),
        sa.CheckConstraint(
            "status IN ('lobby', 'in_progress', 'completed', 'cancelled')",
            name="ck_group_discussion_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id", "organisation_id"],
            ["campaign.id", "campaign.organisation_id"],
            name="fk_group_discussion_campaign_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaign.id"],
            name=op.f("fk_group_discussion_campaign_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_group_discussion_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["round_id", "organisation_id"],
            ["campaign_round.id", "campaign_round.organisation_id"],
            name="fk_group_discussion_round_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["round_id"],
            ["campaign_round.id"],
            name=op.f("fk_group_discussion_round_id"),
        ),
        sa.ForeignKeyConstraint(
            ["topic_id"], ["gd_topic.id"], name=op.f("fk_group_discussion_topic_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_group_discussion")),
        comment="One discussion",
    )
    op.create_index(
        op.f("ix_group_discussion_campaign_id"),
        "group_discussion",
        ["campaign_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_group_discussion_current_participant_id"),
        "group_discussion",
        ["current_participant_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_group_discussion_organisation_id"),
        "group_discussion",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_group_discussion_round_id"),
        "group_discussion",
        ["round_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_group_discussion_topic_id"),
        "group_discussion",
        ["topic_id"],
        unique=False,
    )
    op.create_table(
        "notice_acknowledgement",
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "notice_type",
            sa.String(length=20),
            nullable=False,
            comment="ai_interview / consent",
        ),
        sa.Column(
            "round_id",
            sa.String(length=36),
            nullable=True,
            comment="Round it applies to; empty for all rounds",
        ),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            comment="Version of the notice text",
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
        sa.CheckConstraint(
            "notice_type IN ('ai_interview', 'consent')",
            name="ck_notice_acknowledgement_notice_type_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_notice_acknowledgement_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["round_id"],
            ["campaign_round.id"],
            name=op.f("fk_notice_acknowledgement_round_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notice_acknowledgement")),
        comment="Proof the candidate accepted a notice",
    )
    op.create_index(
        op.f("ix_notice_acknowledgement_application_id"),
        "notice_acknowledgement",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notice_acknowledgement_round_id"),
        "notice_acknowledgement",
        ["round_id"],
        unique=False,
    )
    op.create_index(
        "uq_notice_acknowledgement_once",
        "notice_acknowledgement",
        ["application_id", "notice_type", "version", sa.text("coalesce(round_id, '')")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "report",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            comment="Goes up for each new report",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'creating'"),
            nullable=False,
            comment="creating / ready / failed",
        ),
        sa.Column(
            "summary",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Short summary",
        ),
        sa.Column(
            "strengths",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Strengths",
        ),
        sa.Column(
            "gaps",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Gaps",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="ai / manual (blank while creating)",
        ),
        sa.Column(
            "model",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="AI model used",
        ),
        sa.Column(
            "prompt_version",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="Version of the AI instructions",
        ),
        sa.Column(
            "basis",
            sa.String(length=20),
            server_default=sa.text("'all_rounds'"),
            nullable=False,
            comment="interview / all_rounds",
        ),
        sa.Column(
            "rubric_id",
            sa.String(length=36),
            nullable=False,
            comment="Exact criteria used",
        ),
        sa.Column(
            "overall_score",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="0 to 100, calculated from the round weights; empty until every round is scored",
        ),
        sa.Column(
            "round_scores",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Copy of each round: score, weight and status",
        ),
        sa.Column(
            "hints_used",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Number of hints given in the interview",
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
        sa.CheckConstraint(
            "basis IN ('interview', 'all_rounds')", name="ck_report_basis_allowed"
        ),
        sa.CheckConstraint(
            "source IN ('ai', 'manual', '')", name="ck_report_source_allowed"
        ),
        sa.CheckConstraint(
            "status IN ('creating', 'ready', 'failed')", name="ck_report_status_allowed"
        ),
        sa.CheckConstraint(
            "overall_score BETWEEN 0 AND 100", name="ck_report_overall_score_range"
        ),
        sa.ForeignKeyConstraint(
            ["application_id", "organisation_id"],
            ["application.id", "application.organisation_id"],
            name="fk_report_application_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_report_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_report_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["rubric_id"], ["rubric.id"], name=op.f("fk_report_rubric_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report")),
        comment="Result for one candidate, by version",
    )
    op.create_index(
        op.f("ix_report_application_id"), "report", ["application_id"], unique=False
    )
    op.create_index(
        op.f("ix_report_organisation_id"), "report", ["organisation_id"], unique=False
    )
    op.create_index(op.f("ix_report_rubric_id"), "report", ["rubric_id"], unique=False)
    op.create_index(
        "uq_report_application_id_version",
        "report",
        ["application_id", "version"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "round_attempt",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "round_id", sa.String(length=36), nullable=False, comment="The round"
        ),
        sa.Column(
            "number",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Attempt number",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'in_progress'"),
            nullable=False,
            comment="in_progress / submitted / scoring / scored / failed",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Start time, set by the backend",
        ),
        sa.Column(
            "deadline_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Time limit, set by the backend",
        ),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it was submitted",
        ),
        sa.Column(
            "submitted_by",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="candidate / timer (blank before submitting)",
        ),
        sa.Column(
            "needs_manual",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="AI could not score it, so a person must",
        ),
        sa.Column(
            "score",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Round score, 0 to 100",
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
        sa.CheckConstraint(
            "status IN ('in_progress', 'submitted', 'scoring', 'scored', 'failed')",
            name="ck_round_attempt_status_allowed",
        ),
        sa.CheckConstraint(
            "submitted_by IN ('candidate', 'timer', '')",
            name="ck_round_attempt_submitted_by_allowed",
        ),
        sa.CheckConstraint(
            "score BETWEEN 0 AND 100", name="ck_round_attempt_score_range"
        ),
        sa.ForeignKeyConstraint(
            ["application_id", "organisation_id"],
            ["application.id", "application.organisation_id"],
            name="fk_round_attempt_application_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_round_attempt_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_round_attempt_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["round_id", "organisation_id"],
            ["campaign_round.id", "campaign_round.organisation_id"],
            name="fk_round_attempt_round_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["round_id"], ["campaign_round.id"], name=op.f("fk_round_attempt_round_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_round_attempt")),
        comment="One candidate doing one round",
    )
    op.create_index(
        op.f("ix_round_attempt_application_id"),
        "round_attempt",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_round_attempt_organisation_id"),
        "round_attempt",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_round_attempt_round_id"), "round_attempt", ["round_id"], unique=False
    )
    op.create_index(
        "uq_round_attempt_application_id_round_id_number",
        "round_attempt",
        ["application_id", "round_id", "number"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "round_interviewer",
        sa.Column(
            "round_id", sa.String(length=36), nullable=False, comment="Interview round"
        ),
        sa.Column(
            "ai_interviewer_id",
            sa.String(length=36),
            nullable=False,
            comment="The interviewer",
        ),
        sa.Column(
            "position", sa.Integer(), nullable=False, comment="Speaking order: 1, 2, 3"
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
        sa.ForeignKeyConstraint(
            ["ai_interviewer_id"],
            ["ai_interviewer.id"],
            name=op.f("fk_round_interviewer_ai_interviewer_id"),
        ),
        sa.ForeignKeyConstraint(
            ["round_id"],
            ["campaign_round.id"],
            name=op.f("fk_round_interviewer_round_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_round_interviewer")),
        comment="The three interviewers for an interview round",
    )
    op.create_index(
        op.f("ix_round_interviewer_ai_interviewer_id"),
        "round_interviewer",
        ["ai_interviewer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_round_interviewer_round_id"),
        "round_interviewer",
        ["round_id"],
        unique=False,
    )
    op.create_index(
        "uq_round_interviewer_round_id_ai_interviewer_id",
        "round_interviewer",
        ["round_id", "ai_interviewer_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_round_interviewer_round_id_position",
        "round_interviewer",
        ["round_id", "position"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "rubric_criterion",
        sa.Column(
            "rubric_id", sa.String(length=36), nullable=False, comment="The rubric"
        ),
        sa.Column(
            "skill", sa.String(length=200), nullable=False, comment="Skill being scored"
        ),
        sa.Column(
            "description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="What good looks like",
        ),
        sa.Column(
            "weight",
            sa.Integer(),
            nullable=False,
            comment="All weights in one rubric total 100",
        ),
        sa.Column(
            "levels",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="Meaning of each level, 1 to 5",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order",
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
        sa.CheckConstraint(
            "weight BETWEEN 0 AND 100", name="ck_rubric_criterion_weight_range"
        ),
        sa.ForeignKeyConstraint(
            ["rubric_id"], ["rubric.id"], name=op.f("fk_rubric_criterion_rubric_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rubric_criterion")),
        comment="One skill in the scoring criteria",
    )
    op.create_index(
        op.f("ix_rubric_criterion_rubric_id"),
        "rubric_criterion",
        ["rubric_id"],
        unique=False,
    )
    op.create_index(
        "uq_rubric_criterion_rubric_id_skill",
        "rubric_criterion",
        ["rubric_id", sa.text("lower(skill)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "decision",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "actor_id", sa.String(length=36), nullable=False, comment="Who did it"
        ),
        sa.Column(
            "outcome",
            sa.String(length=20),
            nullable=False,
            comment="shortlisted / on_hold / rejected",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            nullable=False,
            comment="Note from the person; cannot be blank",
        ),
        sa.Column(
            "from_stage",
            sa.String(length=20),
            nullable=False,
            comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
        ),
        sa.Column(
            "to_stage",
            sa.String(length=20),
            nullable=False,
            comment="added / invited / in_progress / completed / shortlisted / on_hold / rejected",
        ),
        sa.Column(
            "unreviewed_events",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Proctoring flags not yet reviewed (Phase 2)",
        ),
        sa.Column(
            "report_id",
            sa.String(length=36),
            nullable=True,
            comment="Report the person was looking at",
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
        sa.CheckConstraint("btrim(reason) <> ''", name="ck_decision_reason_not_blank"),
        sa.CheckConstraint(
            "from_stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_decision_from_stage_allowed",
        ),
        sa.CheckConstraint(
            "outcome IN ('shortlisted', 'on_hold', 'rejected')",
            name="ck_decision_outcome_allowed",
        ),
        sa.CheckConstraint(
            "to_stage IN ('added', 'invited', 'in_progress', 'completed', 'shortlisted', 'on_hold', 'rejected')",
            name="ck_decision_to_stage_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["app_user.id"], name=op.f("fk_decision_actor_id")
        ),
        sa.ForeignKeyConstraint(
            ["application_id", "organisation_id"],
            ["application.id", "application.organisation_id"],
            name="fk_decision_application_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_decision_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_decision_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["report_id"], ["report.id"], name=op.f("fk_decision_report_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_decision")),
        comment="Final choice, made by a person",
    )
    op.create_index(
        op.f("ix_decision_actor_id"), "decision", ["actor_id"], unique=False
    )
    op.create_index(
        op.f("ix_decision_application_id"), "decision", ["application_id"], unique=False
    )
    op.create_index(
        op.f("ix_decision_organisation_id"),
        "decision",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_decision_report_id"), "decision", ["report_id"], unique=False
    )
    op.create_table(
        "gd_participant",
        sa.Column(
            "discussion_id",
            sa.String(length=36),
            nullable=False,
            comment="The discussion",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "name",
            sa.String(length=200),
            nullable=False,
            comment="Name shown in the room",
        ),
        sa.Column(
            "joined_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When they joined",
        ),
        sa.Column(
            "attempt_id",
            sa.String(length=36),
            nullable=True,
            comment="Attempt that receives the round score; empty until they join",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Speaking order",
        ),
        sa.Column(
            "left_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When they left early",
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
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_gd_participant_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"],
            ["round_attempt.id"],
            name=op.f("fk_gd_participant_attempt_id"),
        ),
        sa.ForeignKeyConstraint(
            ["discussion_id"],
            ["group_discussion.id"],
            name=op.f("fk_gd_participant_discussion_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_participant")),
        sa.UniqueConstraint("attempt_id", name=op.f("uq_gd_participant_attempt_id")),
        comment="Candidates in a discussion",
    )
    op.create_index(
        op.f("ix_gd_participant_application_id"),
        "gd_participant",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_gd_participant_discussion_id"),
        "gd_participant",
        ["discussion_id"],
        unique=False,
    )
    op.create_index(
        "uq_gd_participant_discussion_id_application_id",
        "gd_participant",
        ["discussion_id", "application_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "interview_session",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "attempt_id", sa.String(length=36), nullable=False, comment="The attempt"
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'in_progress'"),
            nullable=False,
            comment="in_progress / completed / failed / cancelled",
        ),
        sa.Column(
            "state",
            sa.String(length=20),
            server_default=sa.text("'asking'"),
            nullable=False,
            comment="asking / listening / thinking / finished",
        ),
        sa.Column(
            "state_since",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="When this state started",
        ),
        sa.Column(
            "current_agent",
            sa.String(length=20),
            server_default=sa.text("'hr'"),
            nullable=False,
            comment="hr / field / management",
        ),
        sa.Column(
            "mode",
            sa.String(length=20),
            server_default=sa.text("'voice'"),
            nullable=False,
            comment="voice / text",
        ),
        sa.Column(
            "mode_reason",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why it switched to text",
        ),
        sa.Column(
            "room_mode",
            sa.String(length=20),
            server_default=sa.text("'one_screen'"),
            nullable=False,
            comment="one_screen / three_screens",
        ),
        sa.Column(
            "plan",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="Planned questions for each interviewer",
        ),
        sa.Column(
            "plan_position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Current place in the plan",
        ),
        sa.Column(
            "interviewers",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="Copy of the interviewers used, so later edits do not change this interview",
        ),
        sa.Column(
            "max_questions",
            sa.Integer(),
            server_default=sa.text("7"),
            nullable=False,
            comment="Most main questions",
        ),
        sa.Column(
            "followups_per_answer",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Most follow-ups for one answer",
        ),
        sa.Column(
            "max_hints",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Most hints allowed for one question",
        ),
        sa.Column(
            "deadline_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Time limit",
        ),
        sa.Column(
            "paused_seconds",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Paused time",
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Last contact with the candidate",
        ),
        sa.Column(
            "finished_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it ended",
        ),
        sa.Column(
            "end_reason",
            sa.String(length=40),
            server_default=sa.text("''"),
            nullable=False,
            comment="completed / time_up / left / error",
        ),
        sa.Column(
            "provider_session_id",
            sa.String(length=200),
            nullable=True,
            comment="Session ID from the voice service",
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
        sa.CheckConstraint(
            "current_agent IN ('hr', 'field', 'management')",
            name="ck_interview_session_current_agent_allowed",
        ),
        sa.CheckConstraint(
            "mode IN ('voice', 'text')", name="ck_interview_session_mode_allowed"
        ),
        sa.CheckConstraint(
            "room_mode IN ('one_screen', 'three_screens')",
            name="ck_interview_session_room_mode_allowed",
        ),
        sa.CheckConstraint(
            "state IN ('asking', 'listening', 'thinking', 'finished')",
            name="ck_interview_session_state_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('in_progress', 'completed', 'failed', 'cancelled')",
            name="ck_interview_session_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["application_id", "organisation_id"],
            ["application.id", "application.organisation_id"],
            name="fk_interview_session_application_same_organisation",
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_interview_session_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"],
            ["round_attempt.id"],
            name=op.f("fk_interview_session_attempt_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_interview_session_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_session")),
        sa.UniqueConstraint("attempt_id", name=op.f("uq_interview_session_attempt_id")),
        comment="One live AI interview",
    )
    op.create_index(
        op.f("ix_interview_session_application_id"),
        "interview_session",
        ["application_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_session_organisation_id"),
        "interview_session",
        ["organisation_id"],
        unique=False,
    )
    op.create_table(
        "job_requirement",
        sa.Column(
            "campaign_id", sa.String(length=36), nullable=False, comment="The job"
        ),
        sa.Column(
            "title",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Job title",
        ),
        sa.Column(
            "field",
            sa.String(length=40),
            nullable=False,
            comment="One of the nine fields in the allowed values sheet",
        ),
        sa.Column(
            "description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Job description text, pasted or read from the file",
        ),
        sa.Column(
            "location",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Job location",
        ),
        sa.Column(
            "min_experience",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Minimum years of experience",
        ),
        sa.Column(
            "experience_level",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="fresher / junior / mid / senior (blank if not set)",
        ),
        sa.Column(
            "openings",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Number of positions",
        ),
        sa.Column(
            "file_id",
            sa.String(length=36),
            nullable=True,
            comment="Uploaded job description; empty when the text was pasted",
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
        sa.CheckConstraint(
            "experience_level IN ('fresher', 'junior', 'mid', 'senior', '')",
            name="ck_job_requirement_experience_level_allowed",
        ),
        sa.CheckConstraint(
            "field IN ('it', 'management', 'law', 'commerce', 'marketing_sales', 'design', 'engineering', 'education', 'healthcare')",
            name="ck_job_requirement_field_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaign.id"],
            name=op.f("fk_job_requirement_campaign_id"),
        ),
        sa.ForeignKeyConstraint(
            ["file_id"], ["file_asset.id"], name=op.f("fk_job_requirement_file_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_requirement")),
        sa.UniqueConstraint("campaign_id", name=op.f("uq_job_requirement_campaign_id")),
        comment="Details of the job",
    )
    op.create_index(
        op.f("ix_job_requirement_file_id"), "job_requirement", ["file_id"], unique=False
    )
    op.create_table(
        "question",
        sa.Column(
            "assessment_id",
            sa.String(length=36),
            nullable=False,
            comment="The question set",
        ),
        sa.Column(
            "type",
            sa.String(length=20),
            nullable=False,
            comment="interview / written / case_study / choice / coding",
        ),
        sa.Column("body", sa.Text(), nullable=False, comment="The question or task"),
        sa.Column(
            "passage",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Case study or background text",
        ),
        sa.Column(
            "options",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Choices, for choice questions",
        ),
        sa.Column(
            "correct_option",
            sa.Integer(),
            nullable=True,
            comment="Correct choice; never sent to the candidate",
        ),
        sa.Column(
            "explanation",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Explanation for the reviewer",
        ),
        sa.Column(
            "expected_points",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Scoring guide; never sent to the candidate",
        ),
        sa.Column(
            "coding",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="Coding setup (Phase 2)",
        ),
        sa.Column(
            "skill",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Skill it tests",
        ),
        sa.Column(
            "difficulty",
            sa.String(length=20),
            server_default=sa.text("'medium'"),
            nullable=False,
            comment="easy / medium / hard",
        ),
        sa.Column(
            "marks",
            sa.Integer(),
            server_default=sa.text("5"),
            nullable=False,
            comment="Highest marks",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'draft'"),
            nullable=False,
            comment="draft / approved / removed",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("'manual'"),
            nullable=False,
            comment="manual / ai",
        ),
        sa.Column(
            "approved_by",
            sa.String(length=36),
            nullable=True,
            comment="Who approved it",
        ),
        sa.Column(
            "approved_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When it was approved",
        ),
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order",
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
        sa.CheckConstraint(
            "difficulty IN ('easy', 'medium', 'hard')",
            name="ck_question_difficulty_allowed",
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'ai')", name="ck_question_source_allowed"
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'approved', 'removed')",
            name="ck_question_status_allowed",
        ),
        sa.CheckConstraint(
            "type IN ('interview', 'written', 'case_study', 'choice', 'coding')",
            name="ck_question_type_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["app_user.id"], name=op.f("fk_question_approved_by")
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"], ["assessment.id"], name=op.f("fk_question_assessment_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_question")),
        comment="Questions and tasks",
    )
    op.create_index(
        op.f("ix_question_approved_by"), "question", ["approved_by"], unique=False
    )
    op.create_index(
        op.f("ix_question_assessment_id"), "question", ["assessment_id"], unique=False
    )
    op.create_table(
        "report_skill_score",
        sa.Column(
            "report_id", sa.String(length=36), nullable=False, comment="The report"
        ),
        sa.Column(
            "criterion_id",
            sa.String(length=36),
            nullable=False,
            comment="The scoring criterion",
        ),
        sa.Column(
            "level",
            sa.Integer(),
            nullable=True,
            comment="Score; empty if there was not enough evidence",
        ),
        sa.Column(
            "max_level",
            sa.Integer(),
            server_default=sa.text("5"),
            nullable=False,
            comment="Highest possible level",
        ),
        sa.Column(
            "original_level",
            sa.Integer(),
            nullable=True,
            comment="AI level before a person changed it (Phase 2)",
        ),
        sa.Column(
            "changed_by",
            sa.String(length=36),
            nullable=True,
            comment="Who changed it (Phase 2)",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            nullable=False,
            comment="Why this level was given; cannot be blank",
        ),
        sa.Column(
            "change_reason",
            sa.Text(),
            nullable=True,
            comment="Why a person changed the level (Phase 2)",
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
        sa.CheckConstraint(
            "btrim(reason) <> ''", name="ck_report_skill_score_reason_not_blank"
        ),
        sa.CheckConstraint(
            "level BETWEEN 0 AND max_level", name="ck_report_skill_score_level_range"
        ),
        sa.ForeignKeyConstraint(
            ["changed_by"],
            ["app_user.id"],
            name=op.f("fk_report_skill_score_changed_by"),
        ),
        sa.ForeignKeyConstraint(
            ["criterion_id"],
            ["rubric_criterion.id"],
            name=op.f("fk_report_skill_score_criterion_id"),
        ),
        sa.ForeignKeyConstraint(
            ["report_id"], ["report.id"], name=op.f("fk_report_skill_score_report_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_skill_score")),
        comment="Score for one skill",
    )
    op.create_index(
        op.f("ix_report_skill_score_changed_by"),
        "report_skill_score",
        ["changed_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_report_skill_score_criterion_id"),
        "report_skill_score",
        ["criterion_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_report_skill_score_report_id"),
        "report_skill_score",
        ["report_id"],
        unique=False,
    )
    op.create_index(
        "uq_report_skill_score_report_id_criterion_id",
        "report_skill_score",
        ["report_id", "criterion_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "resume_match",
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=False,
            comment="The candidate's application",
        ),
        sa.Column(
            "file_id", sa.String(length=36), nullable=True, comment="Resume file"
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'waiting'"),
            nullable=False,
            comment="waiting / running / ready / failed",
        ),
        sa.Column(
            "text",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Text read from the resume",
        ),
        sa.Column(
            "score", sa.Integer(), nullable=True, comment="Match, 0 to 100; advice only"
        ),
        sa.Column(
            "items",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Each job skill with its result and reason",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="ai / manual (blank while waiting)",
        ),
        sa.Column(
            "model",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="AI model used",
        ),
        sa.Column(
            "prompt_version",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="Version of the AI instructions",
        ),
        sa.Column(
            "summary",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Short summary of the match",
        ),
        sa.Column(
            "skills",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Skills found in the resume",
        ),
        sa.Column(
            "gaps",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="Required skills that are missing or weak",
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
        sa.CheckConstraint(
            "source IN ('ai', 'manual', '')", name="ck_resume_match_source_allowed"
        ),
        sa.CheckConstraint(
            "status IN ('waiting', 'running', 'ready', 'failed')",
            name="ck_resume_match_status_allowed",
        ),
        sa.CheckConstraint(
            "score BETWEEN 0 AND 100", name="ck_resume_match_score_range"
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_resume_match_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["file_id"], ["file_asset.id"], name=op.f("fk_resume_match_file_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resume_match")),
        sa.UniqueConstraint(
            "application_id", name=op.f("uq_resume_match_application_id")
        ),
        comment="AI result from the resume",
    )
    op.create_index(
        op.f("ix_resume_match_file_id"), "resume_match", ["file_id"], unique=False
    )
    op.create_table(
        "answer",
        sa.Column(
            "attempt_id", sa.String(length=36), nullable=False, comment="The attempt"
        ),
        sa.Column(
            "question_id", sa.String(length=36), nullable=False, comment="The question"
        ),
        sa.Column(
            "value",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="The answer",
        ),
        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Goes up on each save",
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
        sa.ForeignKeyConstraint(
            ["attempt_id"], ["round_attempt.id"], name=op.f("fk_answer_attempt_id")
        ),
        sa.ForeignKeyConstraint(
            ["question_id"], ["question.id"], name=op.f("fk_answer_question_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_answer")),
        comment="Candidate answers",
    )
    op.create_index(
        op.f("ix_answer_attempt_id"), "answer", ["attempt_id"], unique=False
    )
    op.create_index(
        op.f("ix_answer_question_id"), "answer", ["question_id"], unique=False
    )
    op.create_index(
        "uq_answer_attempt_id_question_id",
        "answer",
        ["attempt_id", "question_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "answer_score",
        sa.Column(
            "attempt_id", sa.String(length=36), nullable=False, comment="The attempt"
        ),
        sa.Column(
            "question_id", sa.String(length=36), nullable=False, comment="The question"
        ),
        sa.Column(
            "score",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="Score given",
        ),
        sa.Column(
            "max_score",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            comment="Highest possible score",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            nullable=False,
            comment="ai / manual / system",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            nullable=False,
            comment="Why this score was given; cannot be blank",
        ),
        sa.Column(
            "evidence",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Quote from the answer",
        ),
        sa.Column(
            "original_score",
            sa.Numeric(precision=5, scale=2),
            nullable=True,
            comment="AI score before a person changed it (Phase 2)",
        ),
        sa.Column(
            "original_source",
            sa.String(length=20),
            nullable=True,
            comment="Source of the original score (Phase 2)",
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
        sa.CheckConstraint(
            "btrim(reason) <> ''", name="ck_answer_score_reason_not_blank"
        ),
        sa.CheckConstraint(
            "source IN ('ai', 'manual', 'system')",
            name="ck_answer_score_source_allowed",
        ),
        sa.CheckConstraint(
            "score BETWEEN 0 AND max_score", name="ck_answer_score_score_range"
        ),
        sa.ForeignKeyConstraint(
            ["attempt_id"],
            ["round_attempt.id"],
            name=op.f("fk_answer_score_attempt_id"),
        ),
        sa.ForeignKeyConstraint(
            ["question_id"], ["question.id"], name=op.f("fk_answer_score_question_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_answer_score")),
        comment="Score for one answer",
    )
    op.create_index(
        op.f("ix_answer_score_attempt_id"), "answer_score", ["attempt_id"], unique=False
    )
    op.create_index(
        op.f("ix_answer_score_question_id"),
        "answer_score",
        ["question_id"],
        unique=False,
    )
    op.create_index(
        "uq_answer_score_attempt_id_question_id",
        "answer_score",
        ["attempt_id", "question_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "attempt_question",
        sa.Column(
            "attempt_id", sa.String(length=36), nullable=False, comment="The attempt"
        ),
        sa.Column(
            "question_id", sa.String(length=36), nullable=False, comment="The question"
        ),
        sa.Column("position", sa.Integer(), nullable=False, comment="Order"),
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
        sa.ForeignKeyConstraint(
            ["attempt_id"],
            ["round_attempt.id"],
            name=op.f("fk_attempt_question_attempt_id"),
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["question.id"],
            name=op.f("fk_attempt_question_question_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_attempt_question")),
        comment="Questions given in one attempt",
    )
    op.create_index(
        op.f("ix_attempt_question_attempt_id"),
        "attempt_question",
        ["attempt_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_attempt_question_question_id"),
        "attempt_question",
        ["question_id"],
        unique=False,
    )
    op.create_index(
        "uq_attempt_question_attempt_id_question_id",
        "attempt_question",
        ["attempt_id", "question_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "gd_turn",
        sa.Column(
            "discussion_id",
            sa.String(length=36),
            nullable=False,
            comment="The discussion",
        ),
        sa.Column(
            "participant_id",
            sa.String(length=36),
            nullable=True,
            comment="Speaker; empty for the AI moderator",
        ),
        sa.Column("position", sa.Integer(), nullable=False, comment="Order"),
        sa.Column("text", sa.Text(), nullable=False, comment="What was said"),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When speaking started",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When speaking ended",
        ),
        sa.Column(
            "client_request_id",
            sa.String(length=40),
            nullable=True,
            comment="Stops the same turn being saved twice",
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
        sa.ForeignKeyConstraint(
            ["discussion_id"],
            ["group_discussion.id"],
            name=op.f("fk_gd_turn_discussion_id"),
        ),
        sa.ForeignKeyConstraint(
            ["participant_id"],
            ["gd_participant.id"],
            name=op.f("fk_gd_turn_participant_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_turn")),
        comment="Each thing said in the discussion",
    )
    op.create_index(
        op.f("ix_gd_turn_discussion_id"), "gd_turn", ["discussion_id"], unique=False
    )
    op.create_index(
        op.f("ix_gd_turn_participant_id"), "gd_turn", ["participant_id"], unique=False
    )
    op.create_index(
        "uq_gd_turn_discussion_id_client_request_id",
        "gd_turn",
        ["discussion_id", "client_request_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_gd_turn_discussion_id_position",
        "gd_turn",
        ["discussion_id", "position"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "interview_turn",
        sa.Column(
            "session_id", sa.String(length=36), nullable=False, comment="The interview"
        ),
        sa.Column("position", sa.Integer(), nullable=False, comment="Order"),
        sa.Column(
            "speaker",
            sa.String(length=20),
            nullable=False,
            comment="hr / field / management / candidate",
        ),
        sa.Column(
            "kind",
            sa.String(length=20),
            nullable=False,
            comment="question / answer / followup / hint / closing",
        ),
        sa.Column("text", sa.Text(), nullable=False, comment="What was said"),
        sa.Column(
            "skill",
            sa.String(length=200),
            server_default=sa.text("''"),
            nullable=False,
            comment="Skill this question tests",
        ),
        sa.Column(
            "parent_turn_id",
            sa.String(length=36),
            nullable=True,
            comment="For follow-ups, hints and answers: the turn it belongs to",
        ),
        sa.Column(
            "input_mode",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="voice / text (blank for the AI)",
        ),
        sa.Column(
            "source",
            sa.String(length=20),
            server_default=sa.text("''"),
            nullable=False,
            comment="ai / candidate / plan",
        ),
        sa.Column(
            "client_request_id",
            sa.String(length=40),
            nullable=True,
            comment="Stops the same turn being saved twice",
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When speaking started",
        ),
        sa.Column(
            "ended_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When speaking ended",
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
        sa.CheckConstraint(
            "input_mode IN ('voice', 'text', '')",
            name="ck_interview_turn_input_mode_allowed",
        ),
        sa.CheckConstraint(
            "kind IN ('question', 'answer', 'followup', 'hint', 'closing')",
            name="ck_interview_turn_kind_allowed",
        ),
        sa.CheckConstraint(
            "source IN ('ai', 'candidate', 'plan', '')",
            name="ck_interview_turn_source_allowed",
        ),
        sa.CheckConstraint(
            "speaker IN ('hr', 'field', 'management', 'candidate')",
            name="ck_interview_turn_speaker_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["parent_turn_id"],
            ["interview_turn.id"],
            name=op.f("fk_interview_turn_parent_turn_id"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["interview_session.id"],
            name=op.f("fk_interview_turn_session_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interview_turn")),
        comment="Each thing said in the interview",
    )
    op.create_index(
        op.f("ix_interview_turn_parent_turn_id"),
        "interview_turn",
        ["parent_turn_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_turn_session_id"),
        "interview_turn",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        "uq_interview_turn_session_id_client_request_id",
        "interview_turn",
        ["session_id", "client_request_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_interview_turn_session_id_position",
        "interview_turn",
        ["session_id", "position"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "report_evidence",
        sa.Column(
            "skill_score_id",
            sa.String(length=36),
            nullable=False,
            comment="The skill score",
        ),
        sa.Column(
            "source_type",
            sa.String(length=20),
            nullable=False,
            comment="interview_turn / answer / gd_turn",
        ),
        sa.Column(
            "source_id",
            sa.String(length=36),
            nullable=False,
            comment="ID of the turn or answer; checked by the backend",
        ),
        sa.Column(
            "quote",
            sa.Text(),
            nullable=False,
            comment="Exact words; must exist in the source",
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
        sa.CheckConstraint(
            "source_type IN ('interview_turn', 'answer', 'gd_turn')",
            name="ck_report_evidence_source_type_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["skill_score_id"],
            ["report_skill_score.id"],
            name=op.f("fk_report_evidence_skill_score_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_report_evidence")),
        comment="Quotes that support a score",
    )
    op.create_index(
        op.f("ix_report_evidence_skill_score_id"),
        "report_evidence",
        ["skill_score_id"],
        unique=False,
    )
    op.create_table(
        "gd_criterion_score",
        sa.Column(
            "participant_id",
            sa.String(length=36),
            nullable=False,
            comment="Who is scored",
        ),
        sa.Column(
            "criterion",
            sa.String(length=40),
            nullable=False,
            comment="One of the eight criteria",
        ),
        sa.Column(
            "score",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            comment="Score given",
        ),
        sa.Column(
            "max_score",
            sa.Numeric(precision=5, scale=2),
            server_default=sa.text("10"),
            nullable=False,
            comment="Highest possible score",
        ),
        sa.Column(
            "reason", sa.Text(), nullable=False, comment="Why this score was given"
        ),
        sa.Column(
            "quote",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Exact words from the transcript",
        ),
        sa.Column(
            "evidence_turn_id",
            sa.String(length=36),
            nullable=True,
            comment="Turn the quote comes from",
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
        sa.CheckConstraint(
            "btrim(reason) <> ''", name="ck_gd_criterion_score_reason_not_blank"
        ),
        sa.CheckConstraint(
            "criterion IN ('communication', 'confidence', 'knowledge', 'logic', 'listening', 'leadership', 'teamwork', 'time_use')",
            name="ck_gd_criterion_score_criterion_allowed",
        ),
        sa.CheckConstraint(
            "score BETWEEN 0 AND max_score", name="ck_gd_criterion_score_score_range"
        ),
        sa.ForeignKeyConstraint(
            ["evidence_turn_id"],
            ["gd_turn.id"],
            name=op.f("fk_gd_criterion_score_evidence_turn_id"),
        ),
        sa.ForeignKeyConstraint(
            ["participant_id"],
            ["gd_participant.id"],
            name=op.f("fk_gd_criterion_score_participant_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_criterion_score")),
        comment="Eight scores for each participant",
    )
    op.create_index(
        op.f("ix_gd_criterion_score_evidence_turn_id"),
        "gd_criterion_score",
        ["evidence_turn_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_gd_criterion_score_participant_id"),
        "gd_criterion_score",
        ["participant_id"],
        unique=False,
    )
    op.create_index(
        "uq_gd_criterion_score_participant_id_criterion",
        "gd_criterion_score",
        ["participant_id", "criterion"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_foreign_key(
        "fk_organisation_logo_file",
        "organisation",
        "file_asset",
        ["logo_file_id"],
        ["id"],
        use_alter=True,
    )
    op.create_foreign_key(
        "fk_group_discussion_current_participant",
        "group_discussion",
        "gd_participant",
        ["current_participant_id"],
        ["id"],
        use_alter=True,
    )


def downgrade() -> None:
    op.drop_constraint("fk_organisation_logo_file", "organisation", type_="foreignkey")
    op.drop_constraint(
        "fk_group_discussion_current_participant",
        "group_discussion",
        type_="foreignkey",
    )
    op.drop_table("gd_criterion_score")
    op.drop_table("report_evidence")
    op.drop_table("interview_turn")
    op.drop_table("gd_turn")
    op.drop_table("attempt_question")
    op.drop_table("answer_score")
    op.drop_table("answer")
    op.drop_table("resume_match")
    op.drop_table("report_skill_score")
    op.drop_table("question")
    op.drop_table("job_requirement")
    op.drop_table("interview_session")
    op.drop_table("gd_participant")
    op.drop_table("decision")
    op.drop_table("rubric_criterion")
    op.drop_table("round_interviewer")
    op.drop_table("round_attempt")
    op.drop_table("report")
    op.drop_table("notice_acknowledgement")
    op.drop_table("group_discussion")
    op.drop_table("file_asset")
    op.drop_table("credit_transaction")
    op.drop_table("candidate_access_token")
    op.drop_table("assessment")
    op.drop_table("application_stage_event")
    op.drop_table("setup_draft")
    op.drop_table("rubric")
    op.drop_table("job_skill")
    op.drop_table("campaign_round")
    op.drop_table("application")
    op.drop_table("ai_usage_event")
    op.drop_table("team_invite")
    op.drop_table("role_permission")
    op.drop_table("organisation_settings")
    op.drop_table("membership_role")
    op.drop_table("membership_module")
    op.drop_table("campaign")
    op.drop_table("user_session")
    op.drop_table("permission")
    op.drop_table("payment")
    op.drop_table("organisation_status_event")
    op.drop_table("organisation_role")
    op.drop_table("organisation_plan")
    op.drop_table("organisation_module")
    op.drop_table("membership")
    op.drop_table("gd_topic")
    op.drop_table("credit_wallet")
    op.drop_table("candidate")
    op.drop_table("background_job")
    op.drop_table("audit_event")
    op.drop_table("assessment_template")
    op.drop_table("ai_interviewer")
    op.drop_table("plan")
    op.drop_table("organisation")
    op.drop_table("app_user")
    op.drop_table("access_module")
