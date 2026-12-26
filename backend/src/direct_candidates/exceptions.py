from fastapi import status

from src.direct_candidates.constants import DirectMessage
from src.exceptions import AppError, NotFoundError


class DirectCandidateNotFoundError(NotFoundError):
    message = DirectMessage.NOT_FOUND


class ReadingNotFoundError(NotFoundError):
    message = DirectMessage.READING_NOT_FOUND


class ReadingNotReadyError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = DirectMessage.READING_NOT_READY


class ReadingUsedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = DirectMessage.READING_USED


class ResumeTooLargeError(AppError):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    message = DirectMessage.RESUME_TOO_LARGE


class ResumeNotSupportedError(AppError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    message = DirectMessage.RESUME_NOT_SUPPORTED


class JobNotOpenError(AppError):
    """The job is missing, of another organisation, or closed: a field problem."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message, data={"errors": [{"field": field, "error": message}]})


class AlreadyInProgressError(AppError):
    """The person has another application in progress. HR may see which job."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, job_title: str, application_id: str) -> None:
        super().__init__(
            DirectMessage.ALREADY_IN_PROGRESS.format(job=job_title or "another job"),
            data={"application_id": application_id},
        )


class PersonRepeatedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = DirectMessage.PERSON_REPEATED


class EmailTakenError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = DirectMessage.EMAIL_TAKEN


class NotDirectError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = DirectMessage.NOT_DIRECT


class JobLockedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = DirectMessage.JOB_LOCKED


class AlreadyTookPartError(AppError):
    """A closed application counts too: nobody takes the same rounds twice."""

    status_code = status.HTTP_409_CONFLICT
    message = DirectMessage.TOOK_PART

    def __init__(self, application_id: str) -> None:
        super().__init__(
            data={"reason": "already_took_part", "application_id": application_id}
        )


class JobClosedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = DirectMessage.JOB_CLOSED
