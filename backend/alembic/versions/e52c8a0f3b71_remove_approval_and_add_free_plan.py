"""remove approval of organisations, add admin contact details and plans

Organisations waiting for approval become active with every module on. Rejected ones
become inactive. Run `python -m scripts.seed` afterwards: it adds the free plan.

Revision ID: e52c8a0f3b71
Revises: d41b7f9e2a60
Create Date: 2026-12-25 20:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "e52c8a0f3b71"
down_revision = "d41b7f9e2a60"
branch_labels = None
depends_on = None


def _audit_columns() -> list[sa.Column]:
    return [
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
    ]


def upgrade() -> None:
    op.add_column(
        "organisation",
        sa.Column(
            "email",
            sa.String(length=200),
            nullable=True,
            comment="Company contact email; never used to log in",
        ),
    )
    op.add_column(
        "app_user",
        sa.Column(
            "phone",
            sa.String(length=40),
            nullable=True,
            comment="Contact number of the person",
        ),
    )
    op.add_column(
        "team_invite",
        sa.Column(
            "name",
            sa.String(length=200),
            nullable=True,
            comment="Full name, given when an owner is invited",
        ),
    )
    op.add_column(
        "team_invite",
        sa.Column(
            "phone",
            sa.String(length=40),
            nullable=True,
            comment="Contact number, given when an owner is invited",
        ),
    )

    # Nobody approves organisations any more, so none may stay waiting
    op.execute(
        """
        UPDATE organisation_module SET is_enabled = true, updated_at = now()
        WHERE NOT is_enabled AND deleted_at IS NULL AND organisation_id IN (
            SELECT id FROM organisation
            WHERE status = 'pending' AND deleted_at IS NULL
        )
        """
    )
    op.execute(
        """
        INSERT INTO organisation_status_event
            (id, organisation_id, from_status, to_status, reason)
        SELECT gen_random_uuid()::text, id, status,
            CASE status WHEN 'pending' THEN 'active' ELSE 'inactive' END,
            'Approval by Verviq was removed'
        FROM organisation
        WHERE status IN ('pending', 'rejected') AND deleted_at IS NULL
        """
    )
    op.execute(
        """
        UPDATE organisation SET updated_at = now(), status = CASE
            WHEN status = 'pending' AND deleted_at IS NULL THEN 'active'
            ELSE 'inactive' END
        WHERE status IN ('pending', 'rejected')
        """
    )
    op.drop_constraint("ck_organisation_status_allowed", "organisation", type_="check")
    op.create_check_constraint(
        "ck_organisation_status_allowed",
        "organisation",
        "status IN ('invited', 'active', 'inactive')",
    )
    op.alter_column(
        "organisation",
        "status",
        existing_type=sa.String(length=20),
        existing_nullable=False,
        server_default=sa.text("'invited'"),
        existing_comment="pending / invited / active / inactive / rejected",
        comment="invited (the owner has no password yet) / active / inactive",
    )

    op.create_table(
        "plan",
        sa.Column(
            "code", sa.String(length=40), nullable=False, comment="Fixed short name"
        ),
        sa.Column(
            "name",
            sa.String(length=120),
            nullable=False,
            comment="Name shown on screen",
        ),
        sa.Column(
            "description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="What the plan includes",
        ),
        sa.Column(
            "price_minor",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Price in paise: 100 = 1 rupee",
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            server_default=sa.text("'INR'"),
            nullable=False,
            comment="Currency code",
        ),
        sa.Column(
            "included_credits",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Credits given with the plan",
        ),
        sa.Column(
            "limits",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment="Most an organisation can use in total, by key, such as interviews. "
            "A missing key means no limit",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="Can be assigned",
        ),
        *_audit_columns(),
        sa.CheckConstraint(
            "price_minor >= 0 AND included_credits >= 0",
            name="ck_plan_price_minor_range",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plan")),
        sa.UniqueConstraint("code", name=op.f("uq_plan_code")),
        comment="Plans created by the platform admin",
    )
    op.create_table(
        "organisation_plan",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column("plan_id", sa.String(length=36), nullable=False, comment="The plan"),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'active'"),
            nullable=False,
            comment="active / expired / cancelled",
        ),
        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
            comment="Start",
        ),
        sa.Column(
            "ends_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="End; empty means no end date",
        ),
        *_audit_columns(),
        sa.CheckConstraint(
            "status IN ('active', 'expired', 'cancelled')",
            name="ck_organisation_plan_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_organisation_plan_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["plan.id"], name=op.f("fk_organisation_plan_plan_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organisation_plan")),
        comment="Which plan an organisation is on",
    )
    op.create_index(
        op.f("ix_organisation_plan_organisation_id"),
        "organisation_plan",
        ["organisation_id"],
    )
    op.create_index(
        op.f("ix_organisation_plan_plan_id"), "organisation_plan", ["plan_id"]
    )
    op.create_index(
        "uq_organisation_plan_organisation_id",
        "organisation_plan",
        ["organisation_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND status = 'active'"),
    )


def downgrade() -> None:
    """The changed statuses stay as they are: active and inactive are valid before too."""
    op.drop_table("organisation_plan")
    op.drop_table("plan")
    op.alter_column(
        "organisation",
        "status",
        existing_type=sa.String(length=20),
        existing_nullable=False,
        server_default=sa.text("'pending'"),
        existing_comment="invited (the owner has no password yet) / active / inactive",
        comment="pending / invited / active / inactive / rejected",
    )
    op.drop_constraint("ck_organisation_status_allowed", "organisation", type_="check")
    op.create_check_constraint(
        "ck_organisation_status_allowed",
        "organisation",
        "status IN ('pending', 'invited', 'active', 'inactive', 'rejected')",
    )
    op.drop_column("team_invite", "phone")
    op.drop_column("team_invite", "name")
    op.drop_column("app_user", "phone")
    op.drop_column("organisation", "email")
