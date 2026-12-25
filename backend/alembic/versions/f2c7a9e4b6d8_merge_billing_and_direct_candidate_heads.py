"""merge the billing and direct candidate heads

Two branches were built at the same time: billing (b8d3f60a2c95) and people added
without a campaign (e9b4d7c1a3f6). They change different tables, so joining them
changes nothing.

Revision ID: f2c7a9e4b6d8
Revises: b8d3f60a2c95, e9b4d7c1a3f6
Create Date: 2026-12-25 23:59:00.000000

"""

# revision identifiers, used by Alembic.
revision = "f2c7a9e4b6d8"
down_revision = ("b8d3f60a2c95", "e9b4d7c1a3f6")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
