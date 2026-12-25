from fastapi import status

from src.constants import ResponseMessage
from src.exceptions import AppError
from src.reviews.constants import ReviewMessage


class ReviewConflictError(AppError):
    """The change does not fit the candidate's current state."""

    status_code = status.HTTP_409_CONFLICT


class ApplicationChangedError(ReviewConflictError):
    message = ReviewMessage.APPLICATION_CHANGED


class AlreadyDecidedError(ReviewConflictError):
    message = ReviewMessage.ALREADY_DECIDED


class WithdrawnError(ReviewConflictError):
    message = ReviewMessage.WITHDRAWN


class ConfirmationNeededError(ReviewConflictError):
    message = ReviewMessage.CONFIRMATION_NEEDED


class InvalidFieldError(AppError):
    """A field problem that needs the database, in the shape of validation errors."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    message = ResponseMessage.VALIDATION_FAILED

    def __init__(self, field: str, error: str) -> None:
        super().__init__(data={"errors": [{"field": field, "error": error}]})
