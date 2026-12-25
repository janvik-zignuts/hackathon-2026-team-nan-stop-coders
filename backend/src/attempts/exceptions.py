from fastapi import status

from src.attempts.constants import (
    START_PROBLEM_MESSAGES,
    AttemptMessage,
    StartProblem,
)
from src.exceptions import AppError


class StepNotStartedError(AppError):
    """The step cannot start now. `data.reason` tells the frontend what to show."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, reason: StartProblem) -> None:
        super().__init__(START_PROBLEM_MESSAGES[reason], data={"reason": reason})


class NoticeChangedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = AttemptMessage.NOTICE_CHANGED


class AttemptFinishedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = AttemptMessage.FINISHED


class TimeUpError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = AttemptMessage.TIME_UP


class SessionStoppedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = AttemptMessage.STOPPED


class NotATestError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = AttemptMessage.NOT_A_TEST


class ModeNotAvailableError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = AttemptMessage.MODE_NOT_AVAILABLE


class ExplanationRefusedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = AttemptMessage.EXPLANATIONS_CLOSED


class InvalidFieldError(AppError):
    """A field problem that only the service can see, shaped like a validation error."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

    def __init__(self, field: str, error: str) -> None:
        super().__init__(error, data={"errors": [{"field": field, "error": error}]})


class HeldByVoiceError(AppError):
    """The AI interviewers hold this interview in a live call."""

    status_code = status.HTTP_409_CONFLICT
    message = AttemptMessage.HELD_BY_VOICE
