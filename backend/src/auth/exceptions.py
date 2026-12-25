from fastapi import Request, status
from fastapi.responses import JSONResponse

from src.auth.constants import AuthMessage
from src.auth.utils import clear_session_cookies
from src.exceptions import (
    AppError,
    PermissionDeniedError,
    UnauthorizedError,
    app_error_handler,
)


class InvalidCredentialsError(UnauthorizedError):
    message = AuthMessage.INVALID_CREDENTIALS


class AdminLoginNeededError(PermissionDeniedError):
    message = AuthMessage.USE_ADMIN_LOGIN


class OrganisationLoginNeededError(PermissionDeniedError):
    message = AuthMessage.USE_ORGANISATION_LOGIN


class WrongCurrentPasswordError(AppError):
    # Not 401: the frontend would refresh the session and send the password again
    message = AuthMessage.WRONG_CURRENT_PASSWORD


class AccountLockedError(AppError):
    status_code = status.HTTP_423_LOCKED
    message = AuthMessage.ACCOUNT_LOCKED


class AccountInactiveError(PermissionDeniedError):
    message = AuthMessage.ACCOUNT_INACTIVE


class NoOrganisationError(PermissionDeniedError):
    message = AuthMessage.NO_ORGANISATION


class OrganisationUnavailableError(PermissionDeniedError):
    message = AuthMessage.ORGANISATION_INACTIVE


class OriginNotAllowedError(PermissionDeniedError):
    message = AuthMessage.ORIGIN_NOT_ALLOWED


class EmailInUseError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = AuthMessage.EMAIL_IN_USE


class ResetNotValidError(AppError):
    message = AuthMessage.RESET_NOT_VALID


class PasswordReusedError(AppError):
    """The new password is the current one. Same shape as other validation errors."""

    # Not 400: on a reset, the frontend takes that to mean the link no longer works
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    message = AuthMessage.PASSWORD_REUSED

    def __init__(self) -> None:
        super().__init__(
            data={"errors": [{"field": "body.new_password", "error": self.message}]}
        )


class SessionEndedError(UnauthorizedError):
    """The refresh token no longer works, so the user has to log in again."""

    message = AuthMessage.SESSION_ENDED


async def session_ended_handler(
    request: Request, exc: SessionEndedError
) -> JSONResponse:
    """Also clear the cookies, so the frontend does not treat the user as logged in."""
    response = await app_error_handler(request, exc)
    clear_session_cookies(response)
    return response
