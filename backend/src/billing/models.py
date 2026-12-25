from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Plan(AuditedBase):
    __tablename__ = "plan"
    __table_args__ = (
        CheckConstraint(
            "price_minor >= 0 AND included_credits >= 0",
            name="ck_plan_price_minor_range",
        ),
        {"comment": "Plans created by the platform admin"},
    )

    code: Mapped[str] = mapped_column(
        String(40), unique=True, comment="Fixed short name"
    )
    name: Mapped[str] = mapped_column(String(120), comment="Name shown on screen")
    description: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="What the plan includes"
    )
    price_minor: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Price in paise: 100 = 1 rupee"
    )
    currency: Mapped[str] = mapped_column(
        String(3), server_default=text("'INR'"), comment="Currency code"
    )
    included_credits: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Credits given with the plan"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), comment="Can be assigned"
    )


class OrganisationPlan(AuditedBase):
    __tablename__ = "organisation_plan"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'expired', 'cancelled')",
            name="ck_organisation_plan_status_allowed",
        ),
        Index(
            "uq_organisation_plan_organisation_id",
            "organisation_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND status = 'active'"),
        ),
        {"comment": "Which plan an organisation is on"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    plan_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("plan.id"), index=True, comment="The plan"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'active'"),
        comment="active / expired / cancelled",
    )
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), comment="Start"
    )
    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="End; empty means no end date"
    )


class CreditWallet(AuditedBase):
    __tablename__ = "credit_wallet"
    __table_args__ = (
        CheckConstraint("balance >= 0", name="ck_credit_wallet_balance_range"),
        {"comment": "Current credit balance"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        unique=True,
        comment="Owner organisation",
    )
    balance: Mapped[int] = mapped_column(
        Integer,
        server_default=text("0"),
        comment="Never below 0; changes only together with a credit_transaction",
    )


class CreditTransaction(AuditedBase):
    __tablename__ = "credit_transaction"
    __table_args__ = (
        CheckConstraint("amount <> 0", name="ck_credit_transaction_amount_range"),
        CheckConstraint(
            "balance_after >= 0", name="ck_credit_transaction_balance_after_range"
        ),
        CheckConstraint(
            "type IN ('grant', 'purchase', 'usage', 'refund', 'adjustment')",
            name="ck_credit_transaction_type_allowed",
        ),
        Index(
            "ix_credit_transaction_organisation_id_created_at",
            "organisation_id",
            "created_at",
        ),
        {"comment": "Every credit change; rows are never edited"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    type: Mapped[str] = mapped_column(
        String(20), comment="grant / purchase / usage / refund / adjustment"
    )
    amount: Mapped[int] = mapped_column(
        Integer, comment="Plus adds credits, minus uses them"
    )
    balance_after: Mapped[int] = mapped_column(
        Integer, comment="Balance after this change"
    )
    payment_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("payment.id"),
        index=True,
        comment="Payment that bought the credits",
    )
    application_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        index=True,
        comment="Candidate the credits were used for (Phase 2)",
    )
    reason: Mapped[str] = mapped_column(Text, comment="Why it changed")
    idempotency_key: Mapped[str] = mapped_column(
        String(200), unique=True, comment="Stops the same change being counted twice"
    )


class Payment(AuditedBase):
    __tablename__ = "payment"
    __table_args__ = (
        CheckConstraint("amount_minor >= 0", name="ck_payment_amount_minor_range"),
        CheckConstraint(
            "method IN ('bank_transfer', 'upi', 'cash', 'other')",
            name="ck_payment_method_allowed",
        ),
        CheckConstraint(
            "status IN ('pending', 'paid', 'failed', 'refunded')",
            name="ck_payment_status_allowed",
        ),
        CheckConstraint(
            "provider IN ('manual', 'razorpay')", name="ck_payment_provider_allowed"
        ),
        Index("ix_payment_organisation_id_created_at", "organisation_id", "created_at"),
        {"comment": "Payment records added by the platform admin"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    plan_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH), ForeignKey("plan.id"), index=True, comment="Plan paid for"
    )
    credits: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Credits bought"
    )
    amount_minor: Mapped[int] = mapped_column(
        Integer, comment="Amount in paise: 100 = 1 rupee"
    )
    currency: Mapped[str] = mapped_column(
        String(3), server_default=text("'INR'"), comment="Currency code"
    )
    method: Mapped[str] = mapped_column(
        String(20), comment="bank_transfer / upi / cash / other"
    )
    reference: Mapped[str] = mapped_column(
        String(200),
        server_default=text("''"),
        comment="Bank or receipt number; never card or bank account details",
    )
    note: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Extra details"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'paid'"),
        comment="pending / paid / failed / refunded",
    )
    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When it was paid"
    )
    provider: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'manual'"),
        comment="manual now; razorpay later",
    )
    provider_order_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, comment="For online checkout later"
    )
    provider_payment_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, comment="For online checkout later"
    )
