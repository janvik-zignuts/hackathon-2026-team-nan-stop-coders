from fastapi import status

from src.exceptions import AppError
from src.livekit.constants import LiveKitMessage


class LiveKitNotConfiguredError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = LiveKitMessage.NOT_CONFIGURED


class LiveKitUnavailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = LiveKitMessage.UNAVAILABLE


class LiveKitWebhookNotValidError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    message = LiveKitMessage.WEBHOOK_NOT_VALID
