"""add orders, payments, credits, invoices, AI interviewers and discussion topics

Joins the two latest migrations of develop. Organisations on the free plan get its new
5 credits, minus the interviews they already used. Run `python -m scripts.seed`
afterwards: it adds the paid plans and the first AI interviewers.

Revision ID: b8d3f60a2c95
Revises: e52c8a0f3b71, a2d84f6b1c37
Create Date: 2026-12-25 23:00:00.000000

"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = "b8d3f60a2c95"
down_revision = ("e52c8a0f3b71", "a2d84f6b1c37")
branch_labels = None
depends_on = None

FREE_CREDITS = 5
LIMITS_COMMENT = (
    "Most an organisation can use in total, by key, such as interviews. "
    "A missing key means no limit"
)


def upgrade() -> None:
    _change_plans()
    _create_orders()
    _change_organisation_plans()
    _create_other_tables()
    _fill_credits()


def _change_plans() -> None:
    op.add_column(
        "plan",
        sa.Column(
            "valid_days",
            sa.Integer(),
            nullable=True,
            comment="How long the credits last; empty means no end date",
        ),
    )
    op.add_column(
        "plan",
        sa.Column(
            "is_public",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
            comment="False: only the platform admin can give it",
        ),
    )
    op.add_column(
        "plan",
        sa.Column(
            "position",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Order on screen",
        ),
    )
    op.create_check_constraint("ck_plan_valid_days_positive", "plan", "valid_days >= 1")
    op.alter_column(
        "plan",
        "price_minor",
        existing_type=sa.Integer(),
        existing_nullable=False,
        existing_server_default=sa.text("0"),
        existing_comment="Price in paise: 100 = 1 rupee",
        comment="Price before GST in paise: 100 = 1 rupee",
    )
    op.alter_column(
        "plan",
        "is_active",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        existing_server_default=sa.text("true"),
        existing_comment="Can be assigned",
        comment="Can be bought or given",
    )
    # Credits take the place of limits
    op.drop_column("plan", "limits")
    op.execute(
        f"UPDATE plan SET included_credits = {FREE_CREDITS}, updated_at = now() "
        "WHERE code = 'free'"
    )


def _create_orders() -> None:
    op.create_table(
        "billing_order",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column("plan_id", sa.String(length=36), nullable=False, comment="The plan"),
        sa.Column(
            "reference",
            sa.String(length=20),
            nullable=False,
            comment="Short number the customer adds to a transfer",
        ),
        sa.Column(
            "plan_name",
            sa.String(length=120),
            nullable=False,
            comment="Plan name when it was ordered",
        ),
        sa.Column(
            "credits", sa.Integer(), nullable=False, comment="Credits when ordered"
        ),
        sa.Column(
            "valid_days",
            sa.Integer(),
            nullable=True,
            comment="Days the credits last; empty means no end date",
        ),
        sa.Column(
            "price_minor",
            sa.Integer(),
            nullable=False,
            comment="Price before GST, paise",
        ),
        sa.Column(
            "tax_percent",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="GST rate; 0 when none is charged",
        ),
        sa.Column(
            "tax_minor",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="GST in paise",
        ),
        sa.Column(
            "total_minor", sa.Integer(), nullable=False, comment="Amount to pay, paise"
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            server_default=sa.text("'INR'"),
            nullable=False,
            comment="Currency code",
        ),
        sa.Column(
            "terms",
            sa.String(length=20),
            nullable=False,
            comment="customer_pays / already_paid / pay_later / complimentary",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'awaiting_payment'"),
            nullable=False,
            comment="awaiting_payment / paid / cancelled / refunded",
        ),
        sa.Column(
            "due_on",
            sa.Date(),
            nullable=True,
            comment="Last day to pay; only for pay_later",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why it was given or cancelled",
        ),
        sa.Column(
            "link_token_hash",
            sa.String(length=200),
            nullable=True,
            comment="Hash of the payment link's token",
        ),
        sa.Column(
            "customer_reference",
            sa.String(length=100),
            nullable=True,
            comment="Transfer number the customer reported",
        ),
        sa.Column(
            "payment_reported_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the customer said that they paid",
        ),
        sa.Column(
            "razorpay_order_id",
            sa.String(length=40),
            nullable=True,
            comment="Razorpay's ID, once online payment started",
        ),
        sa.Column(
            "paid_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the payment was confirmed",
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
            "status IN ('awaiting_payment', 'paid', 'cancelled', 'refunded')",
            name="ck_billing_order_status_allowed",
        ),
        sa.CheckConstraint(
            "terms <> 'pay_later' OR due_on IS NOT NULL",
            name="ck_billing_order_due_on_needed",
        ),
        sa.CheckConstraint(
            "terms IN ('customer_pays', 'already_paid', 'pay_later', 'complimentary')",
            name="ck_billing_order_terms_allowed",
        ),
        sa.CheckConstraint(
            "price_minor >= 0 AND tax_minor >= 0 AND total_minor = price_minor + tax_minor",
            name="ck_billing_order_total_minor",
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_billing_order_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"], ["plan.id"], name=op.f("fk_billing_order_plan_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_billing_order")),
        sa.UniqueConstraint(
            "link_token_hash", name=op.f("uq_billing_order_link_token_hash")
        ),
        sa.UniqueConstraint(
            "razorpay_order_id", name=op.f("uq_billing_order_razorpay_order_id")
        ),
        sa.UniqueConstraint("reference", name=op.f("uq_billing_order_reference")),
        comment="Plans bought by or given to organisations",
    )
    op.create_index(
        op.f("ix_billing_order_organisation_id"),
        "billing_order",
        ["organisation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_billing_order_plan_id"), "billing_order", ["plan_id"], unique=False
    )
    op.create_index(
        "ix_billing_order_status_created_at",
        "billing_order",
        ["status", "created_at"],
        unique=False,
    )
    op.create_index(
        "uq_billing_order_organisation_id",
        "billing_order",
        ["organisation_id"],
        unique=True,
        postgresql_where=sa.text(
            "deleted_at IS NULL AND status = 'awaiting_payment' AND terms = 'customer_pays'"
        ),
    )


def _change_organisation_plans() -> None:
    # An organisation can have several packs of credits at the same time
    op.drop_index(
        "uq_organisation_plan_organisation_id", table_name="organisation_plan"
    )
    op.add_column(
        "organisation_plan",
        sa.Column(
            "order_id",
            sa.String(length=36),
            nullable=True,
            comment="The order it came with; empty for the free plan",
        ),
    )
    op.add_column(
        "organisation_plan",
        sa.Column(
            "credits_total",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Credits added to this pack",
        ),
    )
    op.add_column(
        "organisation_plan",
        sa.Column(
            "credits_left",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Credits not used yet",
        ),
    )
    for name, comment in (
        ("low_warned_at", "When the owner heard that few are left"),
        ("empty_warned_at", "When the owner heard that none are left"),
        ("expiry_warned_at", "When the owner heard that it ends soon"),
    ):
        op.add_column(
            "organisation_plan",
            sa.Column(name, sa.DateTime(timezone=True), nullable=True, comment=comment),
        )
    op.create_foreign_key(
        op.f("fk_organisation_plan_order_id"),
        "organisation_plan",
        "billing_order",
        ["order_id"],
        ["id"],
    )
    op.create_unique_constraint(
        op.f("uq_organisation_plan_order_id"), "organisation_plan", ["order_id"]
    )
    op.create_check_constraint(
        "ck_organisation_plan_credits_left",
        "organisation_plan",
        "credits_left >= 0 AND credits_left <= credits_total",
    )
    op.create_index(
        "ix_organisation_plan_status_ends_at",
        "organisation_plan",
        ["status", "ends_at"],
    )
    op.create_table_comment(
        "organisation_plan",
        "Credits an organisation bought or was given",
        existing_comment="Which plan an organisation is on",
    )


def _fill_credits() -> None:
    """Give each running plan its credits, with a history that matches."""
    op.execute(
        f"""
        UPDATE organisation_plan AS pack
        SET credits_total = greatest({FREE_CREDITS}, used.number),
            credits_left = greatest({FREE_CREDITS}, used.number) - used.number,
            updated_at = now()
        FROM (
            SELECT organisation.id AS organisation_id,
                count(DISTINCT attempt.application_id) AS number
            FROM organisation
            LEFT JOIN application ON application.organisation_id = organisation.id
            LEFT JOIN (
                attempt JOIN campaign_step
                    ON campaign_step.id = attempt.step_id
                    AND campaign_step.kind = 'interview'
            ) ON attempt.application_id = application.id
            GROUP BY organisation.id
        ) AS used
        WHERE used.organisation_id = pack.organisation_id
            AND pack.status = 'active' AND pack.deleted_at IS NULL
        """
    )
    op.execute(
        """
        INSERT INTO credit_transaction
            (id, organisation_id, organisation_plan_id, kind, amount, created_at)
        SELECT gen_random_uuid()::text, organisation_id, id, 'added', credits_total,
            created_at
        FROM organisation_plan
        WHERE status = 'active' AND deleted_at IS NULL
        """
    )
    op.execute(
        """
        INSERT INTO credit_transaction
            (id, organisation_id, organisation_plan_id, kind, amount, application_id,
            created_at)
        SELECT gen_random_uuid()::text, pack.organisation_id, pack.id, 'used', -1,
            application.id, min(attempt.started_at)
        FROM organisation_plan AS pack
        JOIN application ON application.organisation_id = pack.organisation_id
        JOIN attempt ON attempt.application_id = application.id
        JOIN campaign_step ON campaign_step.id = attempt.step_id
        WHERE campaign_step.kind = 'interview'
            AND pack.status = 'active' AND pack.deleted_at IS NULL
        GROUP BY pack.organisation_id, pack.id, application.id
        """
    )


def _create_other_tables() -> None:
    op.create_table(
        "payment",
        sa.Column(
            "organisation_id", sa.String(length=36), nullable=False, comment="Who paid"
        ),
        sa.Column(
            "order_id", sa.String(length=36), nullable=False, comment="What it paid for"
        ),
        sa.Column(
            "amount_minor", sa.Integer(), nullable=False, comment="Received, in paise"
        ),
        sa.Column(
            "currency",
            sa.String(length=3),
            server_default=sa.text("'INR'"),
            nullable=False,
            comment="Currency code",
        ),
        sa.Column(
            "method",
            sa.String(length=20),
            nullable=False,
            comment="bank_transfer / upi / cheque / other / razorpay",
        ),
        sa.Column(
            "reference",
            sa.String(length=100),
            nullable=False,
            comment="Transfer, cheque or Razorpay payment number",
        ),
        sa.Column(
            "paid_on", sa.Date(), nullable=False, comment="Day the money arrived"
        ),
        sa.Column(
            "note",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Such as why the amount differs",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'received'"),
            nullable=False,
            comment="received / refunded",
        ),
        sa.Column(
            "refund_minor",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Paid back, in paise",
        ),
        sa.Column(
            "refund_reference",
            sa.String(length=100),
            nullable=True,
            comment="Transfer number of the refund",
        ),
        sa.Column("refund_reason", sa.Text(), nullable=True, comment="Why"),
        sa.Column(
            "refunded_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="When the refund was recorded",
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
            "method IN ('bank_transfer', 'upi', 'cheque', 'other', 'razorpay')",
            name="ck_payment_method_allowed",
        ),
        sa.CheckConstraint(
            "status IN ('received', 'refunded')", name="ck_payment_status_allowed"
        ),
        sa.CheckConstraint(
            "amount_minor > 0 AND refund_minor BETWEEN 0 AND amount_minor",
            name="ck_payment_amount_minor",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["billing_order.id"], name=op.f("fk_payment_order_id")
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_payment_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payment")),
        sa.UniqueConstraint("order_id", name=op.f("uq_payment_order_id")),
        comment="Payments of organisations, by transfer or online",
    )
    op.create_index(
        op.f("ix_payment_organisation_id"), "payment", ["organisation_id"], unique=False
    )
    op.create_index("ix_payment_paid_on", "payment", ["paid_on"], unique=False)
    op.create_index(
        "uq_payment_method_reference",
        "payment",
        ["method", sa.text("lower(reference)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "credit_transaction",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Owner organisation",
        ),
        sa.Column(
            "organisation_plan_id",
            sa.String(length=36),
            nullable=False,
            comment="The pack that changed",
        ),
        sa.Column(
            "kind",
            sa.String(length=20),
            nullable=False,
            comment="added / used / adjusted / expired / refunded / cancelled",
        ),
        sa.Column(
            "amount",
            sa.Integer(),
            nullable=False,
            comment="Above 0 adds credits, below 0 takes them",
        ),
        sa.Column(
            "application_id",
            sa.String(length=36),
            nullable=True,
            comment="Whose interview used the credit",
        ),
        sa.Column(
            "reason",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Why the platform admin changed it",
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
            "(kind = 'used') = (application_id IS NOT NULL)",
            name="ck_credit_transaction_application_when_used",
        ),
        sa.CheckConstraint(
            "kind IN ('added', 'used', 'adjusted', 'expired', 'refunded', 'cancelled')",
            name="ck_credit_transaction_kind_allowed",
        ),
        sa.CheckConstraint("amount <> 0", name="ck_credit_transaction_amount_not_zero"),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["application.id"],
            name=op.f("fk_credit_transaction_application_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_credit_transaction_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["organisation_plan_id"],
            ["organisation_plan.id"],
            name=op.f("fk_credit_transaction_organisation_plan_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_credit_transaction")),
        comment="Every change of the credits; rows are never edited",
    )
    op.create_index(
        "ix_credit_transaction_organisation_id_created_at",
        "credit_transaction",
        ["organisation_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_credit_transaction_organisation_plan_id"),
        "credit_transaction",
        ["organisation_plan_id"],
        unique=False,
    )
    op.create_index(
        "uq_credit_transaction_application_id",
        "credit_transaction",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text("application_id IS NOT NULL"),
    )
    op.create_table(
        "billing_profile",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="One row for each organisation",
        ),
        sa.Column("name", sa.String(length=200), nullable=False, comment="Legal name"),
        sa.Column("address", sa.Text(), nullable=False, comment="Full address"),
        sa.Column(
            "state_code",
            sa.String(length=2),
            nullable=False,
            comment="GST code of the state",
        ),
        sa.Column(
            "gst_number", sa.String(length=15), nullable=True, comment="If registered"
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
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_billing_profile_organisation_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_billing_profile")),
        sa.UniqueConstraint(
            "organisation_id", name=op.f("uq_billing_profile_organisation_id")
        ),
        comment="Billing details of organisations",
    )
    op.create_table(
        "invoice",
        sa.Column(
            "organisation_id",
            sa.String(length=36),
            nullable=False,
            comment="Who it is for",
        ),
        sa.Column(
            "payment_id", sa.String(length=36), nullable=False, comment="The payment"
        ),
        sa.Column(
            "kind",
            sa.String(length=20),
            nullable=False,
            comment="invoice / credit_note",
        ),
        sa.Column(
            "series",
            sa.String(length=12),
            nullable=False,
            comment="Kind and financial year, such as INV/26-27",
        ),
        sa.Column(
            "sequence",
            sa.Integer(),
            nullable=False,
            comment="Counts up without gaps in a series",
        ),
        sa.Column(
            "issued_on", sa.Date(), nullable=False, comment="Date on the invoice"
        ),
        sa.Column(
            "price_minor", sa.Integer(), nullable=False, comment="Before GST, in paise"
        ),
        sa.Column(
            "cgst_minor",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Central GST, same state",
        ),
        sa.Column(
            "sgst_minor",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="State GST, same state",
        ),
        sa.Column(
            "igst_minor",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="GST between states",
        ),
        sa.Column(
            "total_minor", sa.Integer(), nullable=False, comment="With GST, in paise"
        ),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            comment="Seller, buyer and plan as printed",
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
            "kind IN ('invoice', 'credit_note')", name="ck_invoice_kind_allowed"
        ),
        sa.ForeignKeyConstraint(
            ["organisation_id"],
            ["organisation.id"],
            name=op.f("fk_invoice_organisation_id"),
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"], ["payment.id"], name=op.f("fk_invoice_payment_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invoice")),
        sa.UniqueConstraint("payment_id", "kind", name="uq_invoice_payment_id_kind"),
        sa.UniqueConstraint("series", "sequence", name="uq_invoice_series_sequence"),
        comment="Invoices and credit notes; rows are never edited",
    )
    op.create_index(
        op.f("ix_invoice_organisation_id"), "invoice", ["organisation_id"], unique=False
    )
    op.create_table(
        "ai_interviewer",
        sa.Column(
            "name", sa.String(length=120), nullable=False, comment="Name candidates see"
        ),
        sa.Column(
            "role",
            sa.String(length=20),
            nullable=False,
            comment="hr / domain / manager",
        ),
        sa.Column(
            "voice",
            sa.String(length=20),
            nullable=False,
            comment="warm / clear / calm / lively",
        ),
        sa.Column(
            "language",
            sa.String(length=10),
            server_default=sa.text("'en-IN'"),
            nullable=False,
            comment="Language they speak",
        ),
        sa.Column(
            "instructions",
            sa.Text(),
            nullable=False,
            comment="How to run the interview; candidates never see it",
        ),
        sa.Column(
            "published",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
            comment="The values in use. An interview copies them when it starts",
        ),
        sa.Column(
            "version",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
            comment="Goes up with each publish",
        ),
        sa.Column(
            "published_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Last publish",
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
            "role IN ('hr', 'domain', 'manager')", name="ck_ai_interviewer_role_allowed"
        ),
        sa.CheckConstraint(
            "(version = 0) = (published IS NULL)", name="ck_ai_interviewer_published"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_interviewer")),
        comment="AI interviewers, shared by all organisations",
    )
    op.create_table(
        "gd_topic",
        sa.Column(
            "title",
            sa.String(length=200),
            nullable=False,
            comment="The question to discuss",
        ),
        sa.Column(
            "description",
            sa.Text(),
            server_default=sa.text("''"),
            nullable=False,
            comment="Background for the group",
        ),
        sa.Column(
            "field",
            sa.String(length=20),
            nullable=True,
            comment="Field of work; empty fits every field",
        ),
        sa.Column(
            "level",
            sa.String(length=20),
            server_default=sa.text("'medium'"),
            nullable=False,
            comment="easy / medium / hard",
        ),
        sa.Column(
            "minutes",
            sa.Integer(),
            server_default=sa.text("15"),
            nullable=False,
            comment="Length of the discussion, 5 to 60",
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
            "field IN ('it', 'management', 'law', 'commerce', 'marketing_sales', 'design', 'engineering', 'education', 'healthcare')",
            name="ck_gd_topic_field_allowed",
        ),
        sa.CheckConstraint(
            "level IN ('easy', 'medium', 'hard')", name="ck_gd_topic_level_allowed"
        ),
        sa.CheckConstraint("minutes BETWEEN 5 AND 60", name="ck_gd_topic_minutes"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gd_topic")),
        comment="Group discussion topics, shared by all organisations",
    )
    op.create_index(
        "uq_gd_topic_title",
        "gd_topic",
        [sa.text("lower(title)")],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    """Orders, payments, invoices and the credit history are lost."""
    for table in (
        "gd_topic",
        "ai_interviewer",
        "invoice",
        "billing_profile",
        "credit_transaction",
        "payment",
    ):
        op.drop_table(table)

    op.drop_index("ix_organisation_plan_status_ends_at", table_name="organisation_plan")
    op.drop_constraint(
        "ck_organisation_plan_credits_left", "organisation_plan", type_="check"
    )
    for name in (
        "expiry_warned_at",
        "empty_warned_at",
        "low_warned_at",
        "credits_left",
        "credits_total",
        "order_id",
    ):
        op.drop_column("organisation_plan", name)
    op.drop_table("billing_order")
    # Only one plan can be active again, so the newest one stays
    op.execute(
        """
        UPDATE organisation_plan AS older SET status = 'expired', updated_at = now()
        FROM organisation_plan AS newer
        WHERE older.organisation_id = newer.organisation_id
            AND older.status = 'active' AND older.deleted_at IS NULL
            AND newer.status = 'active' AND newer.deleted_at IS NULL
            AND (older.starts_at, older.id) < (newer.starts_at, newer.id)
        """
    )
    op.create_index(
        "uq_organisation_plan_organisation_id",
        "organisation_plan",
        ["organisation_id"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND status = 'active'"),
    )
    op.create_table_comment(
        "organisation_plan",
        "Which plan an organisation is on",
        existing_comment="Credits an organisation bought or was given",
    )

    op.add_column(
        "plan",
        sa.Column(
            "limits",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
            comment=LIMITS_COMMENT,
        ),
    )
    op.execute(
        "UPDATE plan SET included_credits = 0, "
        "limits = jsonb_build_object('interviews', 2) WHERE code = 'free'"
    )
    op.alter_column(
        "plan",
        "is_active",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        existing_server_default=sa.text("true"),
        existing_comment="Can be bought or given",
        comment="Can be assigned",
    )
    op.alter_column(
        "plan",
        "price_minor",
        existing_type=sa.Integer(),
        existing_nullable=False,
        existing_server_default=sa.text("0"),
        existing_comment="Price before GST in paise: 100 = 1 rupee",
        comment="Price in paise: 100 = 1 rupee",
    )
    op.drop_constraint("ck_plan_valid_days_positive", "plan", type_="check")
    for name in ("position", "is_public", "valid_days"):
        op.drop_column("plan", name)
