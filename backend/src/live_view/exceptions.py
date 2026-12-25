from fastapi import status

from src.exceptions import AppError


class LiveViewConflictError(AppError):
    """Watching is not possible now. `data.reason` is a code."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message, data={"reason": reason})
