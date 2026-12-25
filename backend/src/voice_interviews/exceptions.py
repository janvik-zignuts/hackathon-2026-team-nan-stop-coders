from fastapi import status

from src.exceptions import AppError, NotFoundError
from src.voice_interviews.constants import InterviewMessage


class InterviewNotFoundError(NotFoundError):
    message = InterviewMessage.INTERVIEW_NOT_FOUND


class QuestionNotFoundError(NotFoundError):
    message = InterviewMessage.QUESTION_NOT_FOUND


class PlanItemNotFoundError(NotFoundError):
    message = InterviewMessage.PLAN_ITEM_NOT_FOUND


class PlanInvalidError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.PLAN_INVALID


class InterviewEndedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.ALREADY_ENDED


class IdInUseError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.ID_IN_USE


class UnknownReferenceError(AppError):
    """A write names a round, agent, plan item or question of another interview."""

    def __init__(self, name: str) -> None:
        super().__init__(InterviewMessage.UNKNOWN_REFERENCE.format(name=name))


class InterviewTimeUpError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.TIME_IS_UP


class AllAnsweredError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.ALL_ANSWERED


class NoRecordingError(NotFoundError):
    message = InterviewMessage.NO_RECORDING


class RecordingNotReadyError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.RECORDING_NOT_READY
