from fastapi import status

from src.exceptions import AppError
from src.platform_admin.constants import PlatformMessage


class OwnAccountError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = PlatformMessage.OWN_ACCOUNT


class AlreadyActiveError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = PlatformMessage.ALREADY_ACTIVE


class AlreadyInactiveError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = PlatformMessage.ALREADY_INACTIVE


class ResetNotSentError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = PlatformMessage.RESET_NOT_SENT
