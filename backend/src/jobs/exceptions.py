from fastapi import status

from src.exceptions import AppError
from src.jobs.constants import JobMessage


class JobSharedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.SHARED


class JobHasApplicationsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.HAS_APPLICATIONS


class JobInUseError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.IN_USE
