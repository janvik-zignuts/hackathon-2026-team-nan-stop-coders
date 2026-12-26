"""choose how a work task is handed in with the round

Revision ID: f4a8d1c7b3e6
Revises: e6c9f2b5d8a4
Create Date: 2026-12-26 23:30:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "f4a8d1c7b3e6"
down_revision = "e6c9f2b5d8a4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "campaign_step",
        sa.Column(
            "submit_as",
            postgresql.JSONB(),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="work_task: text / file / link / code / project. Empty: not chosen "
            "yet, or an older round that has it only in its content",
        ),
    )


def downgrade() -> None:
    op.drop_column("campaign_step", "submit_as")
