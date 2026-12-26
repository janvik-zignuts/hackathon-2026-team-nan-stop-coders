"""allow several coding problems in one work task

Revision ID: e6c9f2b5d8a4
Revises: b7e4a2c9d615
Create Date: 2026-12-26 23:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "e6c9f2b5d8a4"
down_revision = "b7e4a2c9d615"
branch_labels = None
depends_on = None

INDEX = "uq_code_run_attempt_id_final_work_task"
FINAL = sa.text("is_final AND question_id IS NULL AND deleted_at IS NULL")


def upgrade() -> None:
    op.add_column(
        "work_submission",
        sa.Column(
            "code_answers",
            postgresql.JSONB(none_as_null=True),
            nullable=True,
            comment="[{problem, language, code}]. Empty: no code, or an older row",
        ),
    )
    op.add_column(
        "code_run",
        sa.Column(
            "problem",
            sa.Integer(),
            server_default=sa.text("1"),
            nullable=False,
            comment="Which coding problem of the work task, from 1",
        ),
    )
    op.drop_index(INDEX, table_name="code_run")
    op.create_index(
        INDEX,
        "code_run",
        ["attempt_id", "problem"],
        unique=True,
        postgresql_where=FINAL,
    )


def downgrade() -> None:
    op.drop_index(INDEX, table_name="code_run")
    # The old table has room for one problem only. The marks that were given stay
    op.execute("DELETE FROM code_run WHERE problem > 1")
    op.create_index(
        INDEX, "code_run", ["attempt_id"], unique=True, postgresql_where=FINAL
    )
    op.drop_column("code_run", "problem")
    op.execute(
        """
        UPDATE work_submission AS saved
        SET language = answer.value ->> 'language', code = answer.value ->> 'code'
        FROM work_submission AS source
        CROSS JOIN LATERAL jsonb_array_elements(source.code_answers) AS answer
        WHERE saved.id = source.id
          AND source.code_answers IS NOT NULL
          AND answer.value ->> 'problem' = '1'
        """
    )
    op.drop_column("work_submission", "code_answers")
