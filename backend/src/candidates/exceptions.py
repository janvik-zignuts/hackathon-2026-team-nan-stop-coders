from fastapi import status

from src.candidates.constants import CandidateMessage
from src.exceptions import AppError, NotFoundError


class CandidatesNotOpenError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CandidateMessage.NOT_OPEN


class RulesAlreadyMetError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CandidateMessage.RULES_ALREADY_MET


class UploadChangedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CandidateMessage.UPLOAD_CHANGED


class ResumeNotFoundError(NotFoundError):
    message = CandidateMessage.NO_RESUME


class ResumeTooLargeError(AppError):
    status_code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    message = CandidateMessage.RESUME_TOO_LARGE


class ResumeNotSupportedError(AppError):
    status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE
    message = CandidateMessage.RESUME_NOT_SUPPORTED
