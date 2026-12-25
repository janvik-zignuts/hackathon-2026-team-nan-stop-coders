from datetime import timedelta
from enum import StrEnum

# The plan of an organisation that does not pay. scripts/seed.py creates it
FREE_PLAN_CODE = "free"

CURRENCY = "INR"

# Used by scripts/seed.py. Later changes are made by the platform admin
# (code, name, description, price in paise before GST, credits, days they last)
STARTER_PLANS: tuple[tuple[str, str, str, int, int, int | None], ...] = (
    (FREE_PLAN_CODE, "Free", "Try Verviq with a few interviews", 0, 5, None),
    ("starter", "Starter", "For a first hiring round", 499_900, 50, 90),
    ("growth", "Growth", "For regular hiring", 1_499_900, 200, 90),
    ("scale", "Scale", "For campus and high volume hiring", 3_599_900, 600, 90),
)

# The token follows a #, which browsers never send to a server, so it stays out of logs
CHECKOUT_LINK_PATH = "/checkout#token="
CHECKOUT_LIFETIME = timedelta(days=30)

# Warn when this share of the credits is left, or this long before credits expire
LOW_CREDITS_PERCENT = 20
EXPIRY_WARNING = timedelta(days=5)
# How many organisations the worker handles in one round
NOTICE_BATCH = 50

# Dates such as the due date are days in India
BUSINESS_TIMEZONE = "Asia/Kolkata"

INVOICE_PREFIX = "INV"
CREDIT_NOTE_PREFIX = "CN"


class PackStatus(StrEnum):
    ACTIVE = "active"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class OrderTerms(StrEnum):
    """How an order is paid."""

    CUSTOMER_PAYS = "customer_pays"
    ALREADY_PAID = "already_paid"
    PAY_LATER = "pay_later"
    COMPLIMENTARY = "complimentary"


class OrderStatus(StrEnum):
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"
    # Never saved: an unpaid order whose due date has passed is shown as overdue
    OVERDUE = "overdue"


class PaymentMethod(StrEnum):
    BANK_TRANSFER = "bank_transfer"
    UPI = "upi"
    CHEQUE = "cheque"
    OTHER = "other"
    # Saved by the backend only, never by a person
    RAZORPAY = "razorpay"


class PaymentStatus(StrEnum):
    RECEIVED = "received"
    REFUNDED = "refunded"


class PaymentResult(StrEnum):
    """What the payment list shows. A payment that was refunded later did arrive."""

    RECEIVED = "received"
    FAILED = "failed"


class CreditKind(StrEnum):
    ADDED = "added"
    USED = "used"
    ADJUSTED = "adjusted"
    EXPIRED = "expired"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"


class InvoiceKind(StrEnum):
    INVOICE = "invoice"
    CREDIT_NOTE = "credit_note"


class AuditAction(StrEnum):
    PLAN_CREATED = "plan.created"
    PLAN_UPDATED = "plan.updated"
    ORDER_CREATED = "order.created"
    ORDER_CANCELLED = "order.cancelled"
    PAYMENT_REPORTED = "order.payment_reported"
    PAYMENT_RECORDED = "payment.recorded"
    PAYMENT_REFUNDED = "payment.refunded"
    # Money arrived online that fits no open order, so a person must pay it back
    PAYMENT_NOT_MATCHED = "payment.not_matched"
    CREDITS_ADJUSTED = "credits.adjusted"
    BILLING_DETAILS_UPDATED = "billing_details.updated"


class BillingMessage:
    PLANS_LISTED = "Plans fetched successfully."
    PLAN_CREATED = "Plan created successfully."
    PLAN_UPDATED = "Plan updated successfully."
    BILLING_FETCHED = "Billing fetched successfully."
    DETAILS_SAVED = "Billing details saved."
    ORDERS_LISTED = "Orders fetched successfully."
    ORDER_FETCHED = "Order fetched successfully."
    ORDER_CREATED = "Order created. Please complete the payment."
    ORDER_CANCELLED = "Order cancelled."
    PAYMENT_REPORTED = "Thank you. We'll check your payment and email you."
    FREE_PLAN_STARTED = "You are now on the Free plan."
    PAYMENTS_LISTED = "Payments fetched successfully."
    PAYMENT_RECORDED = "Payment recorded and credits added."
    PAYMENT_REFUNDED = "Payment refunded. Unused credits were removed."
    CREDITS_FETCHED = "Credits fetched successfully."
    CREDITS_ADJUSTED = "Credits updated successfully."
    INVOICES_LISTED = "Invoices fetched successfully."
    INVOICE_FETCHED = "Invoice fetched successfully."

    PLAN_NOT_AVAILABLE = "This plan is not available. Please choose another one."
    PLAN_CODE_IN_USE = "A plan with this code already exists."
    FREE_PLAN_FIXED = "The Free plan must stay free, public and active."
    FREE_PLAN_USED = "Your organisation has already used the Free plan."
    ORDER_NOT_OPEN = "This order is already paid or cancelled."
    ORDER_BEING_CHECKED = (
        "We are checking your last payment. Please wait for our email."
    )
    REFERENCE_USED = "This payment reference is already recorded."
    AMOUNT_NOTE_NEEDED = "The amount differs from the order. Please add a note."
    ALREADY_REFUNDED = "This payment is already refunded."
    REFUND_REFERENCE_NEEDED = "Please add the transfer number of the refund."
    REFUND_REFUSED = "Razorpay could not make this refund. Please check it in the Razorpay dashboard."
    REFUND_TOO_HIGH = "The refund cannot be more than the payment."
    NOT_ENOUGH_CREDITS = "The organisation does not have that many credits."
    NO_CREDITS_TO_ADD_TO = "This organisation has no active plan. Give it a plan first."
    CHECKOUT_NOT_VALID = "This payment link is not valid any more."
    TRY_AGAIN = "Another change was made at the same time. Please try again."


# Codes used in GST numbers and invoices
STATES = {
    "01": "Jammu and Kashmir",
    "02": "Himachal Pradesh",
    "03": "Punjab",
    "04": "Chandigarh",
    "05": "Uttarakhand",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra",
    "29": "Karnataka",
    "30": "Goa",
    "31": "Lakshadweep",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "34": "Puducherry",
    "35": "Andaman and Nicobar Islands",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "38": "Ladakh",
}
