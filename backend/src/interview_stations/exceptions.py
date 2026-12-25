from fastapi import status

from src.exceptions import AppError, UnauthorizedError
from src.interview_stations.constants import StationMessage


class NoStationError(UnauthorizedError):
    """The computer was disconnected, or the invitation was withdrawn."""

    message = StationMessage.NO_STATION


class StationConflictError(AppError):
    """The computers are not in a state that allows this. `data.reason` is a code."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message, data={"reason": reason})
