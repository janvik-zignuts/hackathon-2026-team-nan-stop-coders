"""The only place that calls Razorpay."""

import hashlib
import hmac
import logging
from typing import Any

import httpx

from src.razorpay.config import razorpay_settings
from src.razorpay.constants import (
    API_URL,
    CAPTURE_WITHIN_MINUTES,
    TIMEOUT_SECONDS,
    RazorpayStatus,
)
from src.razorpay.exceptions import (
    RazorpayError,
    RazorpayNotConfiguredError,
    RazorpayRefusedError,
    WebhookNotValidError,
)
from src.razorpay.schemas import RazorpayPayment, RazorpayRefund, WebhookEvent

logger = logging.getLogger(__name__)

_http = httpx.AsyncClient(base_url=API_URL, timeout=TIMEOUT_SECONDS)


async def _call(
    method: str,
    path: str,
    *,
    json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    if not razorpay_settings.is_configured:
        raise RazorpayNotConfiguredError
    try:
        response = await _http.request(
            method,
            path,
            json=json,
            headers=headers,
            auth=(
                razorpay_settings.RAZORPAY_KEY_ID,
                razorpay_settings.RAZORPAY_KEY_SECRET.get_secret_value(),
            ),
        )
    except httpx.HTTPError as exc:
        logger.warning("Razorpay %s failed: %s", method, type(exc).__name__)
        raise RazorpayError from exc
    if response.is_success:
        return response.json()
    # The answer's text is left out, because it can repeat what was sent
    logger.warning("Razorpay %s answered %s", method, response.status_code)
    if response.is_client_error and response.status_code not in (409, 429):
        raise RazorpayRefusedError
    raise RazorpayError


async def create_order(*, amount: int, currency: str, reference: str) -> str:
    """Prepare a payment of a fixed amount. Returns Razorpay's ID of it."""
    answer = await _call(
        "POST",
        "/orders",
        json={
            "amount": amount,
            "currency": currency,
            "notes": {"verviq_order": reference},
            "payment": {
                "capture": "automatic",
                "capture_options": {
                    "automatic_expiry_period": CAPTURE_WITHIN_MINUTES,
                    "refund_speed": "normal",
                },
            },
        },
    )
    return answer["id"]


async def get_payment(payment_id: str) -> RazorpayPayment:
    """Read a payment, and take the money if the bank has only reserved it."""
    payment = await _get_payment(payment_id)
    if payment.status != RazorpayStatus.AUTHORIZED:
        return payment
    try:
        answer = await _call(
            "POST",
            f"/payments/{payment_id}/capture",
            json={"amount": payment.amount, "currency": payment.currency},
        )
    except RazorpayRefusedError:
        # Razorpay took it by itself in the meantime
        return await _get_payment(payment_id)
    return RazorpayPayment.model_validate(answer)


async def _get_payment(payment_id: str) -> RazorpayPayment:
    return RazorpayPayment.model_validate(await _call("GET", f"/payments/{payment_id}"))


async def find_captured_payment(razorpay_order_id: str) -> RazorpayPayment | None:
    """The payment of an order that was paid, although nobody told us."""
    answer = await _call("GET", f"/orders/{razorpay_order_id}/payments")
    payments = [RazorpayPayment.model_validate(item) for item in answer["items"]]
    return next(
        (item for item in payments if item.status == RazorpayStatus.CAPTURED), None
    )


async def refund(payment_id: str, *, amount: int, key: str) -> RazorpayRefund:
    """Pay money back. The same key can never pay it back twice."""
    answer = await _call(
        "POST",
        f"/payments/{payment_id}/refund",
        json={"amount": amount},
        headers={"X-Refund-Idempotency": key},
    )
    result = RazorpayRefund.model_validate(answer)
    if result.status == RazorpayStatus.FAILED:
        raise RazorpayRefusedError
    return result


def _is_signed(content: bytes, signature: str, secret: str) -> bool:
    expected = hmac.new(secret.encode(), content, hashlib.sha256).hexdigest()
    # As bytes, because comparing text fails for letters outside ASCII
    return bool(secret) and hmac.compare_digest(expected.encode(), signature.encode())


def is_checkout_signed(razorpay_order_id: str, payment_id: str, signature: str) -> bool:
    """Whether Razorpay itself says that this payment belongs to this order."""
    return _is_signed(
        f"{razorpay_order_id}|{payment_id}".encode(),
        signature,
        razorpay_settings.RAZORPAY_KEY_SECRET.get_secret_value(),
    )


def read_webhook(body: bytes, signature: str) -> WebhookEvent:
    """Check that Razorpay sent this, before anything in it is read."""
    secret = razorpay_settings.RAZORPAY_WEBHOOK_SECRET.get_secret_value()
    if not _is_signed(body, signature, secret):
        raise WebhookNotValidError
    return WebhookEvent.model_validate_json(body)


async def close() -> None:
    await _http.aclose()
