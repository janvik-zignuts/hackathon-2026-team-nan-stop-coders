"""merge the jobs and free plan heads

Two branches were merged into develop at the same time, and both built on
d41b7f9e2a60: the jobs of a campaign (a2d84f6b1c37) and the free plan
(e52c8a0f3b71). They change different tables, so joining them changes nothing.

Revision ID: b3d9f2c7a1e5
Revises: a2d84f6b1c37, e52c8a0f3b71
Create Date: 2026-12-25 22:00:00.000000

"""

# revision identifiers, used by Alembic.
revision = "b3d9f2c7a1e5"
down_revision = ("a2d84f6b1c37", "e52c8a0f3b71")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
