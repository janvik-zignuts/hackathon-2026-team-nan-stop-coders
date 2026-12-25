"""add failed online payments

Revision ID: e6f1b3d8a524
Revises: c4d9e2a6f135
Create Date: 2026-12-26 10:00:00.000000

"""

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision = "e6f1b3d8a524"
down_revision = "c4d9e2a6f135"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "failed_payment",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Who tried to pay",
        ),
        sa.Column(
            "order_id",
            sa.String(length=36),
            nullable=False,
            comment="What it was for. One order can have several",
        ),
        sa.Column("amount_minor", sa.Integer(), nullable=False, comment="In paise"),
        sa.Column(
            "currency", sa.String(length=3), nullable=False, comment="Currency code"
        ),
        sa.Column(
            "reference",
            sa.String(length=100),
            nullable=False,
            comment="Razorpay payment number",
        ),
        sa.Column(
            "note",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Such as paid by card",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why it failed, from Razorpay",
        ),
        sa.Column(
            "failed_at",
            sa.DateTime(timezone=True),
            nullable=False,
            comment="When the customer tried",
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
        sa.ForeignKeyConstraint(
            ["order_id"], ["billing_order.id"], name=op.f("fk_failed_payment_order_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_failed_payment_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_failed_payment")),
        sa.UniqueConstraint("reference", name=op.f("uq_failed_payment_reference")),
        comment="Online payments that failed, as Razorpay reported them",
    )
    op.create_index("ix_failed_payment_failed_at", "failed_payment", ["failed_at"])
    op.create_index(op.f("ix_failed_payment_order_id"), "failed_payment", ["order_id"])
    op.create_index(
        op.f("ix_failed_payment_organisation_id"), "failed_payment", ["organisation_id"]
    )


def downgrade() -> None:
    op.drop_table("failed_payment")
