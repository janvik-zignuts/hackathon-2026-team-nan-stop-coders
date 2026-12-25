from fastapi import status

from src.discussion_topics.constants import TopicMessage
from src.exceptions import AppError


class TitleInUseError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = TopicMessage.TITLE_IN_USE
