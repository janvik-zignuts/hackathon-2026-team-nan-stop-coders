"""join the rounds of any kind and the scores of group discussions

Both were made at the same time. This changes no table.

Revision ID: c3f7a9d1e524
Revises: f1a6d3b8c247, b8e5d2a9f473
Create Date: 2026-12-26 23:50:00.000000

"""

# revision identifiers, used by Alembic.
revision = "c3f7a9d1e524"
down_revision = ("f1a6d3b8c247", "b8e5d2a9f473")
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Nothing to change: both sides did their part already."""


def downgrade() -> None:
    """Nothing to undo."""
