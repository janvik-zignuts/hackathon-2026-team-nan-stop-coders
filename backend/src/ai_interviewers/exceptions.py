from fastapi import status

from src.ai_interviewers.constants import InterviewerMessage
from src.exceptions import AppError


class NothingToPublishError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewerMessage.NOTHING_TO_PUBLISH
