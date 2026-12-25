from fastapi import status

from src.exceptions import AppError
from src.files.constants import FileMessage


class FileTooLargeError(AppError):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    message = FileMessage.TOO_LARGE


class FileNotSupportedError(AppError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    message = FileMessage.NOT_SUPPORTED


class TaskFileNotSupportedError(FileNotSupportedError):
    message = FileMessage.TASK_FILE_NOT_SUPPORTED
