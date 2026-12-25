"""add projects to work tasks

Revision ID: c8a4f2b6d713
Revises: b7f3e1a9c542
Create Date: 2026-12-26 20:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "c8a4f2b6d713"
down_revision = "b7f3e1a9c542"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "work_submission",
        sa.Column(
            "project_files",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="[{path, content}], every file of a project",
        ),
    )
    op.create_table(
        "project_run",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column(
            "kind",
            sa.String(length=20),
            nullable=False,
            comment="test / preview / final / team_preview",
        ),
        sa.Column(
            "results",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="[{name, passed, error}] of the tests",
        ),
        sa.Column(
            "output",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Printed text, when something failed",
        ),
        sa.Column(
            "sandbox_id",
            sa.String(length=100),
            nullable=True,
            comment="preview: the computer at E2B",
        ),
        sa.Column(
            "url",
            sa.String(length=500),
            nullable=True,
            comment="preview: where it can be seen",
        ),
        sa.Column(
            "paths",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="preview: the files that are in it",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="preview: E2B removes it then",
        ),
        sa.Column(
            "finished_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Empty: still running, or it failed",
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
            ["attempt_id"], ["attempt.id"], name=op.f("fk_project_run_attempt_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_run")),
        comment="Tests and previews of projects, in a sandbox at E2B",
    )
    op.create_index(
        "ix_project_run_attempt_id_created_at",
        "project_run",
        ["attempt_id", "created_at"],
    )
    op.create_index("ix_project_run_expires_at", "project_run", ["expires_at"])
    op.create_index(
        "uq_project_run_attempt_id_final",
        "project_run",
        ["attempt_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'final' AND deleted_at IS NULL"),
    )


def downgrade() -> None:
    """Drops the projects of candidates. Marks that came from them stay."""
    op.drop_table("project_run")
    op.drop_column("work_submission", "project_files")
