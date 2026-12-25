from src.exceptions import AppError, ExternalServiceError
from src.razorpay.constants import RazorpayErrorCode, RazorpayMessage


class RazorpayError(ExternalServiceError):
    message = RazorpayMessage.UNAVAILABLE

    def __init__(
        self,
        code: RazorpayErrorCode = RazorpayErrorCode.UNAVAILABLE,
        *,
        can_retry: bool = True,
    ) -> None:
        super().__init__(code, can_retry=can_retry)


class RazorpayNotConfiguredError(RazorpayError):
    message = RazorpayMessage.NOT_CONFIGURED

    def __init__(self) -> None:
        super().__init__(RazorpayErrorCode.NOT_CONFIGURED, can_retry=False)


class RazorpayRefusedError(RazorpayError):
    """Razorpay answered, but refused: the same request would fail again."""

    def __init__(self) -> None:
        super().__init__(RazorpayErrorCode.REFUSED, can_retry=False)


class WebhookNotValidError(AppError):
    message = RazorpayMessage.WEBHOOK_NOT_VALID
