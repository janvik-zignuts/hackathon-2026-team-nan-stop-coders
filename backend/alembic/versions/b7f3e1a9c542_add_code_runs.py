"""add runs of candidate code

Revision ID: b7f3e1a9c542
Revises: a4d9c2f7e681
Create Date: 2026-12-26 16:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "b7f3e1a9c542"
down_revision = "a4d9c2f7e681"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "code_run",
        sa.Column("attempt_id", sa.String(length=36), nullable=False, comment="Try"),
        sa.Column(
            "question_id",
            sa.String(length=36),
            nullable=False,
            comment="Code question",
        ),
        sa.Column(
            "is_final",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="With the hidden tests after submitting. The candidate never sees it",
        ),
        sa.Column(
            "language",
            sa.String(length=20),
            nullable=False,
            comment="python / javascript / java / cpp",
        ),
        sa.Column("code", sa.Text(), nullable=False, comment="What was run"),
        sa.Column(
            "custom_input",
            sa.Text(),
            nullable=True,
            comment="The candidate's own input. Empty: the tests of the question",
        ),
        sa.Column(
            "results",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="[{status, output, error}], in the order of the tests",
        ),
        sa.Column(
            "compile_error",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why nothing could run",
        ),
        sa.Column(
            "note",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="final: AI about the quality of the code. Not part of the mark",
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
            ["attempt_id"], ["attempt.id"], name=op.f("fk_code_run_attempt_id")
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["test_question.id"],
            name=op.f("fk_code_run_question_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_code_run")),
        comment="Runs of the code of candidates, in a sandbox at E2B",
    )
    op.create_index(
        "ix_code_run_attempt_id_created_at", "code_run", ["attempt_id", "created_at"]
    )
    op.create_index(op.f("ix_code_run_question_id"), "code_run", ["question_id"])
    op.create_index(
        "uq_code_run_attempt_id_question_id_final",
        "code_run",
        ["attempt_id", "question_id"],
        unique=True,
        postgresql_where=sa.text("is_final AND deleted_at IS NULL"),
    )


def downgrade() -> None:
    """Drops the runs. Marks that came from them stay."""
    op.drop_table("code_run")
