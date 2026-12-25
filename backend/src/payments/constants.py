class OnlinePaymentMessage:
    STARTED = "Payment is ready."
    CONFIRMED = "Payment received. Thank you!"
    PENDING = "Your bank is still confirming the payment. We'll email you."
    WEBHOOK_HANDLED = "Received."

    NOT_VERIFIED = (
        "We could not confirm this payment. If money left your account, please contact "
        "us before you pay again."
    )
