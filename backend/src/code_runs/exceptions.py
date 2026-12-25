from fastapi import status

from src.code_runs.constants import CodeRunMessage
from src.exceptions import AppError


class RunNotAvailableError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = CodeRunMessage.NOT_AVAILABLE


class WaitForRunError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CodeRunMessage.WAIT


class TooManyRunsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CodeRunMessage.TOO_MANY
