from fastapi import status

from src.exceptions import AppError
from src.interviews.constants import InterviewMessage


class NoInterviewQuestionsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.NO_QUESTIONS


class InterviewFinishedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.FINISHED


class InterviewStoppedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.NEEDS_TEAM


class NotCurrentTurnError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.NOT_CURRENT_TURN


class RequestIdUsedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.REQUEST_ID_USED


class QuestionsLockedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.QUESTIONS_LOCKED


class QuestionsNotPossibleError(AppError):
    """The message says what is missing."""

    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.QUESTIONS_OFF


class WindowNotAllowedError(AppError):
    """The message says why no interview time can be offered."""

    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.NOT_IN_INTERVIEW


class RecordingNotAskedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.RECORDING_NOT_ASKED


class RecordingTextChangedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = InterviewMessage.RECORDING_TEXT_CHANGED
