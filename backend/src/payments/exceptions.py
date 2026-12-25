from src.exceptions import AppError
from src.payments.constants import OnlinePaymentMessage


class PaymentNotVerifiedError(AppError):
    message = OnlinePaymentMessage.NOT_VERIFIED
