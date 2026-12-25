"""Only the fields that Verviq uses. Card and bank details are never read."""

from typing import Any

from pydantic import BaseModel


class RazorpayPayment(BaseModel):
    id: str
    # Empty for payments that were not made for an order
    order_id: str | None = None
    amount: int
    currency: str
    status: str
    method: str = ""
    # Why it failed, in words for the customer
    error_description: str | None = None
    created_at: int


class RazorpayRefund(BaseModel):
    id: str
    payment_id: str
    amount: int
    status: str


class WebhookEvent(BaseModel):
    event: str
    # Its shape depends on the event
    payload: dict[str, Any]
