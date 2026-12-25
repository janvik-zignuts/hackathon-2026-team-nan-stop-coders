from fastapi import status

from src.exceptions import AppError
from src.work_tasks.constants import WorkTaskMessage


class NotAWorkTaskError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = WorkTaskMessage.NOT_A_WORK_TASK


class TooManyFilesError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = WorkTaskMessage.TOO_MANY_FILES


class WorkFileTooLargeError(AppError):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    message = WorkTaskMessage.TOO_LARGE


class WorkFileNotAcceptedError(AppError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE

    def __init__(self, extensions: list[str]) -> None:
        types = ", ".join(extension[1:].upper() for extension in extensions)
        super().__init__(WorkTaskMessage.FILE_NOT_ACCEPTED.format(types=types))
