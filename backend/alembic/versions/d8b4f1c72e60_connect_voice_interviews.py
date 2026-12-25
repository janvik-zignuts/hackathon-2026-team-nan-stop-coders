"""connect voice interviews to the interview round

Revision ID: d8b4f1c72e60
Revises: c3d9a1f47b26
Create Date: 2026-12-25 21:30:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "d8b4f1c72e60"
down_revision = "c3d9a1f47b26"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "interview",
        sa.Column(
            "attempt_id",
            sa.String(length=36),
            nullable=True,
            comment="The candidate's try at the interview round. A lost call can add a row",
        ),
    )
    op.create_foreign_key(
        op.f("fk_interview_attempt_id"), "interview", "attempt", ["attempt_id"], ["id"]
    )
    op.create_index(op.f("ix_interview_attempt_id"), "interview", ["attempt_id"])
    op.add_column(
        "voice_question",
        sa.Column(
            "turn_id",
            sa.String(length=36),
            nullable=True,
            comment="The same question in the interview round, which is what gets marked",
        ),
    )
    op.create_foreign_key(
        op.f("fk_voice_question_turn_id"),
        "voice_question",
        "interview_turn",
        ["turn_id"],
        ["id"],
    )
    op.create_index(op.f("ix_voice_question_turn_id"), "voice_question", ["turn_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_voice_question_turn_id"), table_name="voice_question")
    op.drop_constraint(
        op.f("fk_voice_question_turn_id"), "voice_question", type_="foreignkey"
    )
    op.drop_column("voice_question", "turn_id")
    op.drop_index(op.f("ix_interview_attempt_id"), table_name="interview")
    op.drop_constraint(op.f("fk_interview_attempt_id"), "interview", type_="foreignkey")
    op.drop_column("interview", "attempt_id")
