from fastapi import status

from src.exceptions import AppError, UnauthorizedError
from src.voice_interviews.constants import VoiceMessage


class InvitationNotValidError(AppError):
    """`data.reason` is not_found, revoked, expired or in_person."""

    status_code = status.HTTP_404_NOT_FOUND

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message, data={"reason": reason})


class NoInvitationError(UnauthorizedError):
    message = VoiceMessage.NO_INVITATION


class VoiceConflictError(AppError):
    """The interview is not in a state that allows this. `data.reason` is a code."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message, data={"reason": reason})


class RecordingUnavailableError(AppError):
    """Every interview is recorded, so none can start now. They can try again."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    def __init__(self) -> None:
        super().__init__(
            VoiceMessage.RECORDING_UNAVAILABLE,
            data={"reason": "recording_unavailable"},
        )
