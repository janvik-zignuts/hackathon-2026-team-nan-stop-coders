"""add owner, invite modules and token rotation

Revision ID: 7c1e4b92d6af
Revises: 253159b17456
Create Date: 2026-12-25 14:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "7c1e4b92d6af"
down_revision = "253159b17456"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "membership",
        sa.Column(
            "is_owner",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
            comment="The organisation's one owner; changes only by transfer",
        ),
    )
    op.create_index(
        "uq_membership_organisation_id_owner",
        "membership",
        ["organisation_id"],
        unique=True,
        postgresql_where=sa.text("is_owner AND deleted_at IS NULL"),
    )
    op.add_column(
        "team_invite",
        sa.Column(
            "disabled_modules",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
            comment="IDs of modules switched off for this person when they accept",
        ),
    )
    op.add_column(
        "user_session",
        sa.Column(
            "previous_token_hash",
            sa.String(length=200),
            nullable=True,
            comment="Hash of the refresh token replaced by the current one",
        ),
    )
    op.add_column(
        "user_session",
        sa.Column(
            "rotated_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the refresh token was last replaced",
        ),
    )


def downgrade() -> None:
    op.drop_column("user_session", "rotated_at")
    op.drop_column("user_session", "previous_token_hash")
    op.drop_column("team_invite", "disabled_modules")
    op.drop_index("uq_membership_organisation_id_owner", table_name="membership")
    op.drop_column("membership", "is_owner")
