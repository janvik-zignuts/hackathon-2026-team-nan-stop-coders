from fastapi import status

from src.exceptions import AppError


class ClaimRefusedError(AppError):
    """`data.reason` is ended or taken."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message, data={"reason": reason})
