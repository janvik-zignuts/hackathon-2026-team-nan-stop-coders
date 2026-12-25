"""add files, background jobs and AI usage

Revision ID: c3f8a1d7e042
Revises: 7c1e4b92d6af
Create Date: 2026-12-25 16:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "c3f8a1d7e042"
down_revision = "7c1e4b92d6af"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "file_asset",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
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
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "kind IN ('job_description', 'resume', 'logo')",
            name="ck_file_asset_kind_allowed",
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
        op.f("ix_file_asset_organisation_id"),
        "file_asset",
        ["organisation_id"],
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
            comment="When the latest try started",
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
            comment="Stops the same task being created twice while unfinished",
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
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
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
    op.create_index(
        "uq_background_job_idempotency_key_unfinished",
        "background_job",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text(
            "status IN ('queued', 'running') AND deleted_at IS NULL"
        ),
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
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "status IN ('success', 'failed')", name="ck_ai_usage_event_status_allowed"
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
        op.f("ix_ai_usage_event_organisation_id"),
        "ai_usage_event",
        ["organisation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("ai_usage_event")
    op.drop_table("background_job")
    op.drop_table("file_asset")
