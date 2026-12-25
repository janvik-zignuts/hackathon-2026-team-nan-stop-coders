from fastapi import status

from src.exceptions import AppError
from src.templates.constants import TemplateMessage


class TemplateNotReadableError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = TemplateMessage.NOT_READABLE


class NoInterviewInTemplateError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    message = TemplateMessage.NO_INTERVIEW
