from fastapi import status

from src.exceptions import AppError
from src.projects.constants import ProjectMessage


class NotAProjectError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = ProjectMessage.NOT_A_PROJECT


class NothingToRunError(AppError):
    status_code = status.HTTP_409_CONFLICT


class TooManyProjectRunsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = ProjectMessage.TOO_MANY


class ProjectsNotAvailableError(AppError):
    """For the team. A candidate also reads that their work is saved."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = ProjectMessage.NOT_AVAILABLE


class PreviewsUsedError(AppError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = ProjectMessage.ALL_PREVIEWS_USED
