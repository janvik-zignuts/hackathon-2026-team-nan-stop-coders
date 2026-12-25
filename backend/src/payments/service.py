"""Paying an order online. Orders, credits and invoices are in src/billing."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import AppUser
from src.billing import service as billing_service
from src.billing.config import billing_settings
from src.billing.constants import OrderStatus
from src.billing.models import BillingOrder
from src.billing.schemas import AdminOrder, CheckoutRead, OrderRead
from src.billing.utils import format_rupees
from src.email import service as email_service
from src.exceptions import NotFoundError
from src.organisations import service as organisation_service
from src.organisations.constants import OrganisationStatus
from src.organisations.models import Membership, Organisation
from src.payments.exceptions import PaymentNotVerifiedError
from src.payments.schemas import OnlinePayment, OnlinePaymentResult
from src.razorpay import client as razorpay_client
from src.razorpay.config import razorpay_settings
from src.razorpay.constants import RazorpayStatus, WebhookEventName
from src.razorpay.schemas import RazorpayPayment, RazorpayRefund

logger = logging.getLogger(__name__)


async def start_checkout(session: AsyncSession, token: str) -> OnlinePayment:
    order = await billing_service.find_checkout_order(session, token)
    return await _start(session, order)


async def start_own(
    session: AsyncSession, organisation_id: str, order_id: str
) -> OnlinePayment:
    order = await billing_service.find_own_order(session, organisation_id, order_id)
    return await _start(session, order)


async def _start(session: AsyncSession, order: BillingOrder) -> OnlinePayment:
    """Prepare the payment once. Opening the window again uses the same one."""
    billing_service.check_can_pay_online(order)
    # No transaction may wait for Razorpay
    await session.commit()
    razorpay_order_id = order.razorpay_order_id
    if razorpay_order_id is None:
        razorpay_order_id = await billing_service.save_razorpay_order(
            session,
            order.id,
            await razorpay_client.create_order(
                amount=order.total_minor,
                currency=order.currency,
                reference=order.reference,
            ),
        )
    else:
        # They may have paid already, if the page was closed and no webhook came
        paid = await razorpay_client.find_captured_payment(razorpay_order_id)
        if paid is not None:
            await _save(session, paid)
            await session.refresh(order)
            billing_service.check_can_pay_online(order)
    return OnlinePayment(
        key_id=razorpay_settings.RAZORPAY_KEY_ID,
        razorpay_order_id=razorpay_order_id,
        amount_minor=order.total_minor,
        currency=order.currency,
        name=billing_settings.BILLING_SELLER_NAME,
        description=f"{order.plan_name} plan, {order.reference}",
    )


async def confirm_checkout(
    session: AsyncSession, token: str, result: OnlinePaymentResult
) -> CheckoutRead:
    order = await billing_service.find_checkout_order(session, token)
    await _confirm(session, order, result)
    return await billing_service.read_checkout(session, token)


async def confirm_own(
    session: AsyncSession,
    organisation_id: str,
    order_id: str,
    result: OnlinePaymentResult,
) -> OrderRead:
    order = await billing_service.find_own_order(session, organisation_id, order_id)
    await _confirm(session, order, result)
    return billing_service.read_order(order)


async def _confirm(
    session: AsyncSession, order: BillingOrder, result: OnlinePaymentResult
) -> None:
    """The order stays unpaid while the bank still confirms; the webhook follows."""
    if order.razorpay_order_id is None or not razorpay_client.is_checkout_signed(
        order.razorpay_order_id, result.razorpay_payment_id, result.razorpay_signature
    ):
        raise PaymentNotVerifiedError
    # The webhook can be faster than the page
    if order.status == OrderStatus.PAID:
        return
    # No transaction may wait for Razorpay
    await session.commit()
    payment = await razorpay_client.get_payment(result.razorpay_payment_id)
    if payment.status == RazorpayStatus.CAPTURED:
        await _save(session, payment)
    await session.refresh(order)


async def handle_webhook(session: AsyncSession, body: bytes, signature: str) -> None:
    """Razorpay repeats an event until it gets a 2xx answer, so repeats do nothing."""
    event = razorpay_client.read_webhook(body, signature)
    if event.event == WebhookEventName.PAYMENT_CAPTURED:
        await _save(
            session, RazorpayPayment.model_validate(event.payload["payment"]["entity"])
        )
    elif event.event == WebhookEventName.PAYMENT_FAILED:
        await billing_service.record_failed_payment(
            session, RazorpayPayment.model_validate(event.payload["payment"]["entity"])
        )
        await session.commit()
    elif event.event == WebhookEventName.REFUND_PROCESSED:
        await billing_service.record_online_refund(
            session, RazorpayRefund.model_validate(event.payload["refund"]["entity"])
        )
        await session.commit()


async def _save(session: AsyncSession, payment: RazorpayPayment) -> None:
    recorded = await billing_service.record_online_payment(session, payment)
    await session.commit()
    if recorded is not None:
        organisation, order = recorded
        await tell_customer(
            session, organisation, order, amount_minor=payment.amount, actor=None
        )


async def tell_customer(
    session: AsyncSession,
    organisation: Organisation,
    order: AdminOrder,
    *,
    amount_minor: int,
    actor: AppUser | None,
) -> tuple[bool, str | None]:
    """Email the customer after the payment was saved and committed.

    Returns whether the email was sent, and the link to set a password. Only a company
    that nobody has joined yet gets that link; others get a receipt.
    """
    if organisation.status == OrganisationStatus.INVITED:
        try:
            link, email, name = await organisation_service.renew_owner_invite(
                session, organisation.id, actor=actor
            )
        except NotFoundError:
            # The payment is saved, so this must not look like a failed payment
            await session.rollback()
            logger.error("Order %s is paid, but has no open invite", order.reference)
            return False, None
        await session.commit()
        link = await organisation_service.email_invite(
            link, to=email, organisation_name=name, is_owner=True
        )
        return link.email_sent, link.invite_link
    owner_email = await session.scalar(
        select(AppUser.email)
        .join(Membership, Membership.user_id == AppUser.id)
        .where(
            Membership.organisation_id == organisation.id,
            Membership.is_owner,
            Membership.deleted_at.is_(None),
            AppUser.deleted_at.is_(None),
        )
    )
    # Reading opened a transaction, which must not wait for the email service
    await session.commit()
    sent = owner_email is not None and await email_service.send_payment_received(
        to=owner_email,
        organisation_name=organisation.name,
        plan_name=order.plan_name,
        amount=format_rupees(amount_minor),
        credits=order.credits,
    )
    return sent, None
