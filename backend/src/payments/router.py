from typing import Annotated

from fastapi import APIRouter, Header, Path, Request

from src.auth.dependencies import DbSession, Owner
from src.billing.constants import BillingMessage, OrderStatus
from src.billing.schemas import CheckoutRead, CheckoutRequest, OrderRead
from src.exceptions import raise_api_error
from src.payments import service
from src.payments.constants import OnlinePaymentMessage
from src.payments.schemas import (
    CheckoutPaymentResult,
    OnlinePayment,
    OnlinePaymentResult,
)
from src.razorpay.constants import RazorpayMessage
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(tags=["online payment"])
# Without the check of the Origin header, see main.py
webhook_router = APIRouter(tags=["online payment"])

OrderId = Annotated[IdStr, Path(description="Order ID")]

START = (
    "Open the payment window of Razorpay with the answer. Calling it again is safe: it "
    "returns the same payment."
)
CONFIRM = (
    "Send what the payment window returned. While `data` still says `awaiting_payment` "
    "the bank is confirming; Verviq emails the customer afterwards."
)
LINK = "Public: the token of the payment link is the only credential."
OWNER = "Only the owner of the organisation."
START_CONFLICT = "The order is paid or cancelled, or a transfer is being checked"
COMMON_ERRORS = {
    422: "Validation failed",
    503: "Razorpay cannot be reached, or is not set up",
}
CHECKOUT_ERRORS = {
    403: "The request did not come from the frontend",
    404: BillingMessage.CHECKOUT_NOT_VALID,
    **COMMON_ERRORS,
}
OWNER_ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "Not the owner, the organisation is not active, or wrong origin",
    404: "Not found",
    **COMMON_ERRORS,
}


def _confirm_message(status: OrderStatus) -> str:
    if status == OrderStatus.PAID:
        return OnlinePaymentMessage.CONFIRMED
    return OnlinePaymentMessage.PENDING


@router.post(
    "/checkout/online-payment",
    operation_id="start_checkout_online_payment",
    summary="Start an online payment, before the first login",
    description=f"{LINK} {START}",
    responses=error_responses({**CHECKOUT_ERRORS, 409: START_CONFLICT}),
)
async def start_checkout_online_payment(
    data: CheckoutRequest, session: DbSession
) -> ApiResponse[OnlinePayment]:
    try:
        payment = await service.start_checkout(session, data.token.get_secret_value())
        return success(OnlinePaymentMessage.STARTED, payment)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/checkout/online-payment/confirm",
    operation_id="confirm_checkout_online_payment",
    summary="Finish an online payment, before the first login",
    description=f"{LINK} {CONFIRM} The link to set a password is emailed.",
    responses=error_responses(
        {**CHECKOUT_ERRORS, 400: OnlinePaymentMessage.NOT_VERIFIED}
    ),
)
async def confirm_checkout_online_payment(
    data: CheckoutPaymentResult, session: DbSession
) -> ApiResponse[CheckoutRead]:
    try:
        checkout = await service.confirm_checkout(
            session, data.token.get_secret_value(), data
        )
        return success(_confirm_message(checkout.order.status), checkout)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/billing/orders/{order_id}/online-payment",
    operation_id="start_online_payment",
    summary="Start an online payment",
    description=f"{OWNER} {START} Also for `pay_later` orders.",
    responses=error_responses({**OWNER_ERRORS, 409: START_CONFLICT}),
)
async def start_online_payment(
    order_id: OrderId, context: Owner, session: DbSession
) -> ApiResponse[OnlinePayment]:
    try:
        payment = await service.start_own(session, context.organisation_id, order_id)
        return success(OnlinePaymentMessage.STARTED, payment)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/billing/orders/{order_id}/online-payment/confirm",
    operation_id="confirm_online_payment",
    summary="Finish an online payment",
    description=f"{OWNER} {CONFIRM} Credits are added at once.",
    responses=error_responses({**OWNER_ERRORS, 400: OnlinePaymentMessage.NOT_VERIFIED}),
)
async def confirm_online_payment(
    order_id: OrderId, data: OnlinePaymentResult, context: Owner, session: DbSession
) -> ApiResponse[OrderRead]:
    try:
        order = await service.confirm_own(
            session, context.organisation_id, order_id, data
        )
        return success(_confirm_message(order.status), order)
    except Exception as exc:
        raise_api_error(exc)


@webhook_router.post(
    "/billing/webhooks/razorpay",
    operation_id="receive_razorpay_webhook",
    summary="Receive events from Razorpay",
    description=(
        "Only for Razorpay, never for the frontend. The signature of the raw body is "
        "the only credential. Uses `payment.captured`, `payment.failed` and "
        "`refund.processed`; other events are accepted and ignored."
    ),
    responses=error_responses({400: RazorpayMessage.WEBHOOK_NOT_VALID}),
)
async def receive_razorpay_webhook(
    request: Request,
    session: DbSession,
    x_razorpay_signature: Annotated[
        str, Header(description="Made by Razorpay with the webhook secret")
    ] = "",
) -> ApiResponse[EmptyData]:
    try:
        await service.handle_webhook(
            session, await request.body(), x_razorpay_signature
        )
        return success(OnlinePaymentMessage.WEBHOOK_HANDLED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
