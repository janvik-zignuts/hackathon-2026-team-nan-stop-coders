from datetime import date, datetime
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from src.auth.schemas import LinkToken
from src.billing.config import GST_NUMBER_PATTERN
from src.billing.constants import (
    FREE_PLAN_CODE,
    STATES,
    CreditKind,
    InvoiceKind,
    OrderStatus,
    OrderTerms,
    PackStatus,
    PaymentMethod,
    PaymentResult,
)
from src.billing.utils import today

MAX_PRICE_MINOR = 1_000_000_000
MAX_CREDITS = 100_000
MAX_VALID_DAYS = 3650

PlanCode = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=40, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$"
    ),
]
PlanName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
RequiredReason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)
]
Reference = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=100)
]


def _reject_null(value: object) -> object:
    if value is None:
        raise ValueError("Must not be null.")
    return value


def _clean_gst_number(value: object) -> object:
    if isinstance(value, str):
        return value.replace(" ", "").upper() or None
    return value


# Plans


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str = Field(description="Stable plan key", examples=["starter"])
    name: str = Field(description="Label to show", examples=["Starter"])
    description: str = Field(description="What the plan is for; may be empty")
    price_minor: int = Field(
        description="Price before GST in paise: 100 is 1 rupee", examples=[499900]
    )
    currency: str = Field(description="Currency code", examples=["INR"])
    included_credits: int = Field(description="1 credit is 1 candidate's interview")
    valid_days: int | None = Field(description="Null: the credits have no end date")


class PublicPlan(PlanRead):
    tax_percent: int = Field(
        description="GST added at checkout; 0 when none is charged"
    )
    tax_minor: int = Field(description="GST in paise")
    total_minor: int = Field(description="Amount to pay, in paise")


class PublicPlans(BaseModel):
    items: list[PublicPlan] = Field(description="In the order to show them")


class AdminPlan(PlanRead):
    id: str
    is_public: bool = Field(description="False: only the platform admin can give it")
    is_active: bool = Field(description="False: retired. Nobody new can get it")
    position: int = Field(description="Order on screen")
    active_organisations: int = Field(
        description="Organisations that have a running pack of this plan"
    )


class AdminPlans(BaseModel):
    items: list[AdminPlan] = Field(description="All plans, also retired ones")


class PlanCreate(BaseModel):
    code: PlanCode = Field(
        description="Small letters, digits and hyphens. Cannot be changed later",
        examples=["campus-2027"],
    )
    name: PlanName
    description: LongText = ""
    price_minor: int = Field(
        ge=0, le=MAX_PRICE_MINOR, description="Price before GST in paise"
    )
    included_credits: int = Field(ge=1, le=MAX_CREDITS)
    valid_days: int | None = Field(
        default=90, ge=1, le=MAX_VALID_DAYS, description="Null: no end date"
    )
    is_public: bool = Field(
        default=True, description="False: a custom plan that only you can give"
    )
    position: int = Field(default=0, ge=0, le=1000)


class PlanUpdate(BaseModel):
    """Send only what changes. Orders and packs that exist keep their values."""

    name: PlanName | None = None
    description: LongText | None = None
    price_minor: int | None = Field(default=None, ge=0, le=MAX_PRICE_MINOR)
    included_credits: int | None = Field(default=None, ge=1, le=MAX_CREDITS)
    valid_days: int | None = Field(
        default=None, ge=1, le=MAX_VALID_DAYS, description="Null: no end date"
    )
    is_public: bool | None = None
    is_active: bool | None = Field(default=None, description="False retires the plan")
    position: int | None = Field(default=None, ge=0, le=1000)

    _not_null = field_validator(
        "name",
        "description",
        "price_minor",
        "included_credits",
        "is_public",
        "is_active",
        "position",
        mode="before",
    )(_reject_null)


# Payments


class PaymentDetails(BaseModel):
    method: PaymentMethod
    reference: Reference = Field(
        description="Transfer or cheque number. It can be used once",
        examples=["UTR123456789"],
    )
    paid_on: date = Field(description="Day the money arrived; not in the future")
    amount_minor: int | None = Field(
        default=None,
        ge=1,
        le=2 * MAX_PRICE_MINOR,
        description="Received amount in paise. Left out: the total of the order",
    )
    note: LongText = Field(
        default="", description="Needed when the amount differs from the order"
    )

    @field_validator("paid_on")
    @classmethod
    def _not_in_future(cls, value: date) -> date:
        if value > today():
            raise ValueError("Must not be in the future.")
        return value


class PaymentCreate(PaymentDetails):
    """A transfer that the platform admin saw in the bank account."""

    @field_validator("method")
    @classmethod
    def _not_online(cls, value: PaymentMethod) -> PaymentMethod:
        if value == PaymentMethod.RAZORPAY:
            raise ValueError("Online payments are recorded automatically.")
        return value


class RefundCreate(BaseModel):
    amount_minor: int | None = Field(
        default=None, ge=1, description="In paise. Left out: the full payment"
    )
    reference: Reference | None = Field(
        default=None,
        description="Transfer number of the refund. Leave it out for `razorpay`",
    )
    reason: RequiredReason


class PaymentRead(BaseModel):
    id: str
    organisation_id: str
    organisation_name: str
    order_id: str
    order_reference: str
    plan_name: str
    amount_minor: int = Field(description="In paise")
    currency: str
    method: PaymentMethod
    reference: str
    paid_on: date = Field(description="`failed`: the day the customer tried")
    note: str
    status: PaymentResult = Field(
        description="`received` also when it was refunded later: then `refund_minor` "
        "is above 0"
    )
    failure_reason: str | None = Field(
        default=None, description="Only for `failed`, in the words of Razorpay"
    )
    refund_minor: int = Field(description="Paid back, in paise; 0 without a refund")
    refund_reference: str | None
    refund_reason: str | None
    refunded_at: datetime | None
    created_at: datetime = Field(description="When it was recorded")


# Orders


class PlanGrant(BaseModel):
    """A plan for an organisation, and how it is paid."""

    plan_code: PlanCode = Field(default=FREE_PLAN_CODE, examples=["growth"])
    terms: OrderTerms = Field(
        default=OrderTerms.CUSTOMER_PAYS,
        description="`customer_pays`: credits come after the payment. `already_paid`: "
        "send `payment`. `pay_later`: send `due_on`; credits come now and stop when it "
        "is overdue. `complimentary`: send `reason`. Ignored for the Free plan",
    )
    due_on: date | None = Field(default=None, description="Only for `pay_later`")
    payment: PaymentCreate | None = Field(
        default=None, description="Only for `already_paid`"
    )
    reason: LongText = Field(default="", description="Needed for `complimentary`")

    @model_validator(mode="after")
    def _fits_terms(self) -> Self:
        if self.plan_code == FREE_PLAN_CODE:
            return self
        if self.terms == OrderTerms.PAY_LATER:
            if self.due_on is None or self.due_on < today():
                raise ValueError("Pay later needs a due date from today on.")
        elif self.terms == OrderTerms.ALREADY_PAID:
            if self.payment is None:
                raise ValueError("Already paid needs the payment details.")
        elif self.terms == OrderTerms.COMPLIMENTARY and len(self.reason) < 3:
            raise ValueError("Please say why this plan is complimentary.")
        return self


class OrderCreate(BaseModel):
    plan_code: PlanCode = Field(examples=["growth"])


class OrderRead(BaseModel):
    id: str
    reference: str = Field(
        description="Ask the customer to add it to the transfer",
        examples=["VQ7KM2QXRT"],
    )
    plan_name: str
    credits: int
    valid_days: int | None
    price_minor: int = Field(description="Before GST, in paise")
    tax_percent: int
    tax_minor: int
    total_minor: int = Field(description="Amount to pay, in paise")
    currency: str
    terms: OrderTerms
    status: OrderStatus = Field(
        description="`overdue`: a `pay_later` order whose due date has passed"
    )
    due_on: date | None
    customer_reference: str | None = Field(
        description="Transfer number the customer reported"
    )
    payment_reported_at: datetime | None = Field(
        description="Not null: show `We are checking your payment`"
    )
    paid_at: datetime | None
    created_at: datetime


class AdminOrder(OrderRead):
    organisation_id: str
    organisation_name: str
    reason: str = Field(description="Why it was given or cancelled; may be empty")


class PaymentAccount(BaseModel):
    """Where to send the money. Empty values are not set up."""

    account_name: str
    account_number: str
    ifsc: str
    upi_id: str


class PaymentReport(BaseModel):
    reference: Reference = Field(description="Transfer number from the bank or UPI app")


class CancelOrder(BaseModel):
    reason: LongText = ""


# Billing details


class BillingDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ] = Field(description="Legal name for the invoice")
    address: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1000)
    ]
    state_code: str = Field(
        description="GST code of the state, two digits", examples=["24"]
    )
    gst_number: Annotated[
        Annotated[str, StringConstraints(pattern=GST_NUMBER_PATTERN)] | None,
        BeforeValidator(_clean_gst_number),
    ] = Field(default=None, description="Only if registered for GST")

    @field_validator("state_code")
    @classmethod
    def _known_state(cls, value: str) -> str:
        if value not in STATES:
            raise ValueError("Must be a known state code.")
        return value

    @model_validator(mode="after")
    def _same_state(self) -> Self:
        if self.gst_number and self.gst_number[:2] != self.state_code:
            raise ValueError("The GST number belongs to another state.")
        return self


class StateOption(BaseModel):
    code: str
    name: str


# The payment page, opened with a private link before anyone has a login


class CheckoutRequest(BaseModel):
    token: LinkToken = Field(description="Token from the payment link")


class CheckoutDetails(CheckoutRequest):
    billing_details: BillingDetails


class CheckoutReport(CheckoutRequest, PaymentReport):
    pass


class CheckoutRead(BaseModel):
    organisation_name: str
    order: OrderRead
    pay_to: PaymentAccount | None = Field(
        description="Null: not set up yet. Say that Verviq will email the details"
    )
    can_pay_online: bool = Field(
        description="True: offer `Pay online`. False: only a transfer is possible"
    )
    billing_details: BillingDetails | None
    states: list[StateOption] = Field(description="For the billing details")


# Credits


class CreditPack(BaseModel):
    id: str
    plan_name: str
    credits_total: int
    credits_left: int
    status: PackStatus
    is_blocked: bool = Field(
        description="True: its payment is overdue, so its credits cannot be used"
    )
    starts_at: datetime
    ends_at: datetime | None = Field(description="Null: no end date")


class CreditTransactionRead(BaseModel):
    id: str
    kind: CreditKind
    amount: int = Field(description="Above 0 adds credits, below 0 takes them")
    plan_name: str
    candidate_name: str | None = Field(description="Whose interview used the credit")
    reason: str
    created_at: datetime


class CreditSummary(BaseModel):
    credits_left: int = Field(description="Credits that can be used now")
    packs: list[CreditPack] = Field(
        description="Running packs. The one that is used first comes first"
    )


class CreditAdjustment(BaseModel):
    amount: int = Field(
        ge=-MAX_CREDITS,
        le=MAX_CREDITS,
        description="Above 0 adds credits to the pack that ends last. Below 0 takes "
        "them from the pack that ends first",
        examples=[5],
    )
    reason: RequiredReason = Field(description="Kept with the change")

    @field_validator("amount")
    @classmethod
    def _not_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("Must not be 0.")
        return value


class BillingOverview(CreditSummary):
    plan: PlanRead | None = Field(
        description="Plan of the newest running pack; null when nothing is running"
    )
    open_order: OrderRead | None = Field(description="The order waiting for payment")
    can_use_free_plan: bool = Field(
        description="True: `Switch to Free` can be offered, because it was never used"
    )
    pay_to: PaymentAccount | None = Field(
        description="Null: not set up yet. Say that Verviq will email the details"
    )
    can_pay_online: bool = Field(
        description="True: offer `Pay online`. False: only a transfer is possible"
    )
    billing_details: BillingDetails | None
    states: list[StateOption] = Field(description="For the billing details")


# Invoices


class InvoiceItem(BaseModel):
    id: str
    number: str = Field(examples=["INV/26-27/00001"])
    kind: InvoiceKind
    issued_on: date
    plan_name: str
    total_minor: int = Field(description="In paise")
    currency: str


class InvoiceParty(BaseModel):
    name: str
    address: str
    state_code: str = Field(description="Empty when not known")
    state_name: str
    gst_number: str = Field(description="Empty when not registered")


class InvoiceRead(InvoiceItem):
    title: str = Field(
        description="Heading to print", examples=["Tax invoice", "Invoice"]
    )
    order_reference: str
    payment_reference: str
    seller: InvoiceParty
    buyer: InvoiceParty
    service_code: str = Field(description="SAC code; empty when not set up")
    credits: int
    tax_percent: int
    price_minor: int
    cgst_minor: int
    sgst_minor: int
    igst_minor: int
