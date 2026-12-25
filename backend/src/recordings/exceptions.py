from fastapi import status

from src.exceptions import AppError
from src.recordings.constants import RecordingMessage


class RecordingNotReadyError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RecordingMessage.NOT_READY
