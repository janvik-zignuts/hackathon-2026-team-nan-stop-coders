"""add owner, invite modules, token rotation, contact details and one-time tokens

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
    op.add_column(
        "organisation",
        sa.Column(
            "website", sa.String(length=200), nullable=True, comment="Company website"
        ),
    )
    op.add_column(
        "organisation",
        sa.Column(
            "phone", sa.String(length=40), nullable=True, comment="Company phone number"
        ),
    )
    op.create_table(
        "one_time_token",
        sa.Column(
            "user_id", sa.String(length=36), nullable=False, comment="The person"
        ),
        sa.Column(
            "kind", sa.String(length=40), nullable=False, comment="password_reset"
        ),
        sa.Column(
            "token_hash",
            sa.String(length=200),
            nullable=False,
            comment="Hash of the link's token",
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="Link stops working after this",
        ),
        sa.Column(
            "used_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Set when the link is used; it works once",
        ),
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.String(length=36), nullable=True),
        sa.Column(
            "is_deleted",
            sa.Boolean(),
            sa.Computed("deleted_at IS NOT NULL", persisted=True),
            nullable=False,
            comment="Set by the database from deleted_at; never write to it",
        ),
        sa.CheckConstraint(
            "kind IN ('password_reset')", name="ck_one_time_token_kind_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["app_user.id"], name=op.f("fk_one_time_token_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_one_time_token")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_one_time_token_token_hash")),
        comment="Links that work once, such as a password reset",
    )
    op.create_index(
        op.f("ix_one_time_token_user_id"), "one_time_token", ["user_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_one_time_token_user_id"), table_name="one_time_token")
    op.drop_table("one_time_token")
    op.drop_column("organisation", "phone")
    op.drop_column("organisation", "website")
    op.drop_column("user_session", "rotated_at")
    op.drop_column("user_session", "previous_token_hash")
    op.drop_column("team_invite", "disabled_modules")
    op.drop_index("uq_membership_organisation_id_owner", table_name="membership")
    op.drop_column("membership", "is_owner")
