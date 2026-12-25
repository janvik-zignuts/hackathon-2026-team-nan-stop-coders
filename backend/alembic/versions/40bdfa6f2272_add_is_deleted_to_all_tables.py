"""add is_deleted to all tables

Revision ID: 40bdfa6f2272
Revises: a5e96b0c2bfa
Create Date: 2026-12-25 11:31:55.568356

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "40bdfa6f2272"
down_revision = "a5e96b0c2bfa"
branch_labels = None
depends_on = None

TABLES = (
    "access_module",
    "app_user",
    "audit_event",
    "membership",
    "membership_module",
    "membership_role",
    "organisation",
    "organisation_module",
    "organisation_role",
    "organisation_settings",
    "organisation_status_event",
    "permission",
    "role_permission",
    "team_invite",
    "user_session",
)


def upgrade() -> None:
    for table in TABLES:
        op.add_column(
            table,
            sa.Column(
                "is_deleted",
                sa.Boolean(),
                sa.Computed("deleted_at IS NOT NULL", persisted=True),
                nullable=False,
                comment="Set by the database from deleted_at; never write to it",
            ),
        )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_column(table, "is_deleted")
