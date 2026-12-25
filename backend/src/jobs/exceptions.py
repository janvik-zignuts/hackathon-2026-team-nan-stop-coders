from fastapi import status

from src.exceptions import AppError, NotFoundError
from src.jobs.constants import JobMessage


class JobAlreadyAddedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.ALREADY_ADDED


class JobNotReadyError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.NOT_READY


class JobNotPickableError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.JOB_CLOSED


class JobHasApplicationsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.HAS_APPLICATIONS


class JobInUseError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.IN_USE


class JobNotFoundError(NotFoundError):
    message = JobMessage.NOT_FOUND
