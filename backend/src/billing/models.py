from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class Plan(AuditedBase):
    """What an organisation can buy: a number of credits for a time."""

    __tablename__ = "plan"
    __table_args__ = (
        CheckConstraint(
            "price_minor >= 0 AND included_credits >= 0",
            name="ck_plan_price_minor_range",
        ),
        CheckConstraint("valid_days >= 1", name="ck_plan_valid_days_positive"),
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
        Integer,
        server_default=text("0"),
        comment="Price before GST in paise: 100 = 1 rupee",
    )
    currency: Mapped[str] = mapped_column(
        String(3), server_default=text("'INR'"), comment="Currency code"
    )
    included_credits: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Credits given with the plan"
    )
    valid_days: Mapped[int | None] = mapped_column(
        Integer, comment="How long the credits last; empty means no end date"
    )
    is_public: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("true"),
        comment="False: only the platform admin can give it",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), comment="Can be bought or given"
    )
    position: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Order on screen"
    )


class BillingOrder(AuditedBase):
    """One plan bought by or given to one organisation, at a fixed price."""

    __tablename__ = "billing_order"
    __table_args__ = (
        CheckConstraint(
            "status IN ('awaiting_payment', 'paid', 'cancelled', 'refunded')",
            name="ck_billing_order_status_allowed",
        ),
        CheckConstraint(
            "terms IN ('customer_pays', 'already_paid', 'pay_later', 'complimentary')",
            name="ck_billing_order_terms_allowed",
        ),
        CheckConstraint(
            "price_minor >= 0 AND tax_minor >= 0 "
            "AND total_minor = price_minor + tax_minor",
            name="ck_billing_order_total_minor",
        ),
        CheckConstraint(
            "terms <> 'pay_later' OR due_on IS NOT NULL",
            name="ck_billing_order_due_on_needed",
        ),
        # The customer finishes or cancels one order before the next
        Index(
            "uq_billing_order_organisation_id",
            "organisation_id",
            unique=True,
            postgresql_where=text(
                "deleted_at IS NULL AND status = 'awaiting_payment' "
                "AND terms = 'customer_pays'"
            ),
        ),
        Index("ix_billing_order_status_created_at", "status", "created_at"),
        {"comment": "Plans bought by or given to organisations"},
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
    reference: Mapped[str] = mapped_column(
        String(20), unique=True, comment="Short number the customer adds to a transfer"
    )
    plan_name: Mapped[str] = mapped_column(
        String(120), comment="Plan name when it was ordered"
    )
    credits: Mapped[int] = mapped_column(Integer, comment="Credits when ordered")
    valid_days: Mapped[int | None] = mapped_column(
        Integer, comment="Days the credits last; empty means no end date"
    )
    price_minor: Mapped[int] = mapped_column(Integer, comment="Price before GST, paise")
    tax_percent: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="GST rate; 0 when none is charged"
    )
    tax_minor: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="GST in paise"
    )
    total_minor: Mapped[int] = mapped_column(Integer, comment="Amount to pay, paise")
    currency: Mapped[str] = mapped_column(
        String(3), server_default=text("'INR'"), comment="Currency code"
    )
    terms: Mapped[str] = mapped_column(
        String(20),
        comment="customer_pays / already_paid / pay_later / complimentary",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        server_default=text("'awaiting_payment'"),
        comment="awaiting_payment / paid / cancelled / refunded",
    )
    due_on: Mapped[date | None] = mapped_column(
        Date, comment="Last day to pay; only for pay_later"
    )
    reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why it was given or cancelled"
    )
    link_token_hash: Mapped[str | None] = mapped_column(
        String(200), unique=True, comment="Hash of the payment link's token"
    )
    customer_reference: Mapped[str | None] = mapped_column(
        String(100), comment="Transfer number the customer reported"
    )
    payment_reported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the customer said that they paid"
    )
    razorpay_order_id: Mapped[str | None] = mapped_column(
        String(40), unique=True, comment="Razorpay's ID, once online payment started"
    )
    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the payment was confirmed"
    )


class OrganisationPlan(AuditedBase):
    """A pack of credits. An organisation can have several at the same time."""

    __tablename__ = "organisation_plan"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'expired', 'cancelled')",
            name="ck_organisation_plan_status_allowed",
        ),
        CheckConstraint(
            "credits_left >= 0 AND credits_left <= credits_total",
            name="ck_organisation_plan_credits_left",
        ),
        Index("ix_organisation_plan_status_ends_at", "status", "ends_at"),
        {"comment": "Credits an organisation bought or was given"},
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
    order_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("billing_order.id"),
        unique=True,
        comment="The order it came with; empty for the free plan",
    )
    credits_total: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Credits added to this pack"
    )
    credits_left: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Credits not used yet"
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
    low_warned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the owner heard that few are left"
    )
    empty_warned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the owner heard that none are left"
    )
    expiry_warned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the owner heard that it ends soon"
    )


class CreditTransaction(AuditedBase):
    """One change of the credits. Rows are only added, never edited."""

    __tablename__ = "credit_transaction"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('added', 'used', 'adjusted', 'expired', 'refunded', 'cancelled')",
            name="ck_credit_transaction_kind_allowed",
        ),
        CheckConstraint("amount <> 0", name="ck_credit_transaction_amount_not_zero"),
        CheckConstraint(
            "(kind = 'used') = (application_id IS NOT NULL)",
            name="ck_credit_transaction_application_when_used",
        ),
        # One candidate can never cost two credits for the same application
        Index(
            "uq_credit_transaction_application_id",
            "application_id",
            unique=True,
            postgresql_where=text("application_id IS NOT NULL"),
        ),
        Index(
            "ix_credit_transaction_organisation_id_created_at",
            "organisation_id",
            "created_at",
        ),
        {"comment": "Every change of the credits; rows are never edited"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    organisation_plan_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation_plan.id"),
        index=True,
        comment="The pack that changed",
    )
    kind: Mapped[str] = mapped_column(
        String(20),
        comment="added / used / adjusted / expired / refunded / cancelled",
    )
    amount: Mapped[int] = mapped_column(
        Integer, comment="Above 0 adds credits, below 0 takes them"
    )
    application_id: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("application.id"),
        comment="Whose interview used the credit",
    )
    reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why the platform admin changed it"
    )


class Payment(AuditedBase):
    """Money received for an order. No card or bank account details."""

    __tablename__ = "payment"
    __table_args__ = (
        CheckConstraint(
            "method IN ('bank_transfer', 'upi', 'cheque', 'other', 'razorpay')",
            name="ck_payment_method_allowed",
        ),
        CheckConstraint(
            "status IN ('received', 'refunded')", name="ck_payment_status_allowed"
        ),
        CheckConstraint(
            "amount_minor > 0 AND refund_minor BETWEEN 0 AND amount_minor",
            name="ck_payment_amount_minor",
        ),
        # The same transfer cannot pay for two orders
        Index(
            "uq_payment_method_reference",
            "method",
            text("lower(reference)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index("ix_payment_paid_on", "paid_on"),
        {"comment": "Payments of organisations, by transfer or online"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Who paid",
    )
    order_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("billing_order.id"),
        unique=True,
        comment="What it paid for",
    )
    amount_minor: Mapped[int] = mapped_column(Integer, comment="Received, in paise")
    currency: Mapped[str] = mapped_column(
        String(3), server_default=text("'INR'"), comment="Currency code"
    )
    method: Mapped[str] = mapped_column(
        String(20), comment="bank_transfer / upi / cheque / other / razorpay"
    )
    reference: Mapped[str] = mapped_column(
        String(100), comment="Transfer, cheque or Razorpay payment number"
    )
    paid_on: Mapped[date] = mapped_column(Date, comment="Day the money arrived")
    note: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Such as why the amount differs"
    )
    status: Mapped[str] = mapped_column(
        String(20), server_default=text("'received'"), comment="received / refunded"
    )
    refund_minor: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Paid back, in paise"
    )
    refund_reference: Mapped[str | None] = mapped_column(
        String(100), comment="Transfer number of the refund"
    )
    refund_reason: Mapped[str | None] = mapped_column(Text, comment="Why")
    refunded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the refund was recorded"
    )


class FailedPayment(AuditedBase):
    """An online payment that did not work. The customer can try again."""

    __tablename__ = "failed_payment"
    __table_args__ = (
        Index("ix_failed_payment_failed_at", "failed_at"),
        {"comment": "Online payments that failed, as Razorpay reported them"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Who tried to pay",
    )
    order_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("billing_order.id"),
        index=True,
        comment="What it was for. One order can have several",
    )
    amount_minor: Mapped[int] = mapped_column(Integer, comment="In paise")
    currency: Mapped[str] = mapped_column(String(3), comment="Currency code")
    reference: Mapped[str] = mapped_column(
        String(100), unique=True, comment="Razorpay payment number"
    )
    note: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Such as paid by card"
    )
    reason: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Why it failed, from Razorpay"
    )
    failed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="When the customer tried"
    )


class BillingProfile(AuditedBase):
    """Who the invoices of an organisation are for."""

    __tablename__ = "billing_profile"
    __table_args__ = ({"comment": "Billing details of organisations"},)

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        unique=True,
        comment="One row for each organisation",
    )
    name: Mapped[str] = mapped_column(String(200), comment="Legal name")
    address: Mapped[str] = mapped_column(Text, comment="Full address")
    state_code: Mapped[str] = mapped_column(String(2), comment="GST code of the state")
    gst_number: Mapped[str | None] = mapped_column(String(15), comment="If registered")


class Invoice(AuditedBase):
    """An invoice or credit note. It keeps the details of the day it was made."""

    __tablename__ = "invoice"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('invoice', 'credit_note')", name="ck_invoice_kind_allowed"
        ),
        # One of each kind, because a payment is refunded once
        UniqueConstraint("payment_id", "kind", name="uq_invoice_payment_id_kind"),
        UniqueConstraint("series", "sequence", name="uq_invoice_series_sequence"),
        {"comment": "Invoices and credit notes; rows are never edited"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Who it is for",
    )
    payment_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("payment.id"), comment="The payment"
    )
    kind: Mapped[str] = mapped_column(String(20), comment="invoice / credit_note")
    series: Mapped[str] = mapped_column(
        String(12), comment="Kind and financial year, such as INV/26-27"
    )
    sequence: Mapped[int] = mapped_column(
        Integer, comment="Counts up without gaps in a series"
    )
    issued_on: Mapped[date] = mapped_column(Date, comment="Date on the invoice")
    price_minor: Mapped[int] = mapped_column(Integer, comment="Before GST, in paise")
    cgst_minor: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Central GST, same state"
    )
    sgst_minor: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="State GST, same state"
    )
    igst_minor: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="GST between states"
    )
    total_minor: Mapped[int] = mapped_column(Integer, comment="With GST, in paise")
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, comment="Seller, buyer and plan as printed"
    )
