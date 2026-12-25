from fastapi import status

from src.candidate_portal.constants import PortalMessage
from src.constants import ResponseMessage
from src.exceptions import AppError, UnauthorizedError


class LinkNotValidError(UnauthorizedError):
    message = PortalMessage.LINK_NOT_VALID


class TooManyRequestsError(AppError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    message = PortalMessage.TOO_MANY_REQUESTS


class NotAcceptingError(AppError):
    """The campaign takes no applications. `data.state` says why."""

    status_code = status.HTTP_409_CONFLICT
    message = PortalMessage.CLOSED


class InvalidFieldsError(AppError):
    """Problems found by a service, in the same shape as other validation errors."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    message = ResponseMessage.VALIDATION_FAILED

    def __init__(self, fields: dict[str, str]) -> None:
        super().__init__(
            data={
                "errors": [
                    {"field": f"body.{field}", "error": error}
                    for field, error in fields.items()
                ]
            }
        )


class TooManyHelpRequestsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = PortalMessage.TOO_MANY_HELP_REQUESTS


class NewTimeNotPossibleError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = PortalMessage.NO_TIME_TO_CHANGE


class HelpAlreadyAnsweredError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = PortalMessage.HELP_ALREADY_ANSWERED


class DataDeletedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = PortalMessage.WITHDRAWN
