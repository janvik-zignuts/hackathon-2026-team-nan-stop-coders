"""add the report text to recommendation

Revision ID: a9c4e7f2b6d1
Revises: c3f7a9d1e524
Create Date: 2026-12-26 20:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "a9c4e7f2b6d1"
down_revision = "c3f7a9d1e524"
branch_labels = None
depends_on = None

OLD_REASONS = "[{text, attempt_id, question_id, turn_id, criterion}], one answer each"
NEW_REASONS = (
    "[{kind, text, attempt_id, question_id, turn_id, criterion}], one answer each"
)


def _change_comment(new: str, old: str) -> None:
    op.alter_column(
        "recommendation",
        "reasons",
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        existing_nullable=False,
        existing_server_default=sa.text("'[]'::jsonb"),
        comment=new,
        existing_comment=old,
    )


def upgrade() -> None:
    op.add_column(
        "recommendation",
        sa.Column(
            "headline",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Title of the report, about the skills. Can be empty",
        ),
    )
    op.add_column(
        "recommendation",
        sa.Column(
            "next_questions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="What a person could ask next",
        ),
    )
    _change_comment(NEW_REASONS, OLD_REASONS)


def downgrade() -> None:
    _change_comment(OLD_REASONS, NEW_REASONS)
    op.drop_column("recommendation", "next_questions")
    op.drop_column("recommendation", "headline")
