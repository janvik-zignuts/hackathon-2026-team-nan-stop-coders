from fastapi import status

from src.exceptions import AppError, NotFoundError
from src.jobs.constants import JobInputMessage, JobMessage


class JobSharedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.SHARED


class JobHasApplicationsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.HAS_APPLICATIONS


class JobInUseError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.IN_USE


class TooManyJobsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobMessage.TOO_MANY


class JobNotFoundError(NotFoundError):
    message = JobMessage.NOT_FOUND


class JobInCampaignError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = JobInputMessage.IN_CAMPAIGN
