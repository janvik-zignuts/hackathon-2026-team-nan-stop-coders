from fastapi import status

from src.constants import ResponseMessage
from src.exceptions import AppError
from src.questions.constants import QuestionMessage


class QuestionNotValidError(AppError):
    """Some fields are wrong. The same shape as a validation error of FastAPI."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    message = ResponseMessage.VALIDATION_FAILED

    def __init__(self, errors: dict[str, str]) -> None:
        super().__init__(
            data={
                "errors": [
                    {"field": f"body.{field}", "error": error}
                    for field, error in errors.items()
                ]
            }
        )


class QuestionListChangedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = QuestionMessage.LIST_CHANGED


class QuestionLimitError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = QuestionMessage.LIMIT


class LastQuestionError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = QuestionMessage.LAST_QUESTION
