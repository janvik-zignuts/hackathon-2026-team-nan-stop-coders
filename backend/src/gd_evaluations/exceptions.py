from fastapi import status

from src.exceptions import AppError


class DiscussionScoreConflictError(AppError):
    """The score is not in a state that allows this. `data.reason` is a code."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message, data={"reason": reason})
