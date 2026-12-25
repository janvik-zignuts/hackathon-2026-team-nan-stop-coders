"""run the code of work tasks instead of tests

Revision ID: d5b8e1a4c7f3
Revises: d4b9e2c7f613
Create Date: 2026-12-26 22:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "d5b8e1a4c7f3"
down_revision = "d4b9e2c7f613"
branch_labels = None
depends_on = None

INDEX = "uq_code_run_attempt_id_final_work_task"
OLD_COMMENT = "Code question"
NEW_COMMENT = "Only for runs of a test, from before code was run in work tasks"


def upgrade() -> None:
    op.alter_column(
        "code_run",
        "question_id",
        existing_type=sa.String(length=36),
        nullable=True,
        comment=NEW_COMMENT,
        existing_comment=OLD_COMMENT,
    )
    op.create_index(
        INDEX,
        "code_run",
        ["attempt_id"],
        unique=True,
        postgresql_where=sa.text(
            "is_final AND question_id IS NULL AND deleted_at IS NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index(INDEX, table_name="code_run")
    # The old table cannot hold these runs. The marks that they gave stay
    op.execute("DELETE FROM code_run WHERE question_id IS NULL")
    op.alter_column(
        "code_run",
        "question_id",
        existing_type=sa.String(length=36),
        nullable=False,
        comment=OLD_COMMENT,
        existing_comment=NEW_COMMENT,
    )
