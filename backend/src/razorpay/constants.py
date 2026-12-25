from enum import StrEnum

API_URL = "https://api.razorpay.com/v1"
TIMEOUT_SECONDS = 15

# Razorpay takes the money by itself, also when the customer closes the page. If the
# bank confirms later than this many minutes, Razorpay pays the money back
CAPTURE_WITHIN_MINUTES = 12


class RazorpayStatus(StrEnum):
    """The payment statuses that matter here. Only `captured` means money received."""

    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    REFUNDED = "refunded"
    FAILED = "failed"


class WebhookEventName(StrEnum):
    PAYMENT_CAPTURED = "payment.captured"
    PAYMENT_FAILED = "payment.failed"
    REFUND_PROCESSED = "refund.processed"


class RazorpayErrorCode(StrEnum):
    NOT_CONFIGURED = "razorpay_not_configured"
    UNAVAILABLE = "razorpay_unavailable"
    REFUSED = "razorpay_refused"


class RazorpayMessage:
    NOT_CONFIGURED = "Online payment is not available yet."
    UNAVAILABLE = (
        "Online payment is not working right now. Please try again in a few minutes."
    )
    WEBHOOK_NOT_VALID = "The webhook signature is not valid."
