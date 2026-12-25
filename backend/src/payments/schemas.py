from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from src.billing.schemas import CheckoutRequest


class OnlinePayment(BaseModel):
    """What the payment window of Razorpay needs."""

    key_id: str = Field(
        description="`key` of the window. Not secret", examples=["rzp_test_EXAMPLE"]
    )
    razorpay_order_id: str = Field(
        description="`order_id` of the window", examples=["order_EXAMPLE"]
    )
    amount_minor: int = Field(description="In paise. Fixed: Razorpay checks it")
    currency: str = Field(examples=["INR"])
    name: str = Field(description="Who receives the money")
    description: str = Field(examples=["Growth plan, VQ7KM2QXRT"])


class OnlinePaymentResult(BaseModel):
    """What the payment window returns after a payment. Send it without changes."""

    razorpay_payment_id: Annotated[
        str, StringConstraints(pattern=r"^pay_[A-Za-z0-9]{1,40}$")
    ]
    razorpay_signature: Annotated[str, StringConstraints(max_length=200)]


class CheckoutPaymentResult(CheckoutRequest, OnlinePaymentResult):
    pass
