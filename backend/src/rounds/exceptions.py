from fastapi import status

from src.exceptions import AppError
from src.rounds.constants import RoundMessage


class SkillsNotApprovedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.SKILLS_FIRST


class PlanNotApprovedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.PLAN_FIRST


class NotAnInterviewError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.NOT_AN_INTERVIEW


class RoundHasQuestionsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.HAS_QUESTIONS


class WrittenInInterviewError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.WRITTEN_IN_INTERVIEW


class RoundNotReadyError(AppError):
    """`data.problems` lists what the round still needs."""

    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.NOT_READY


class JobPublishedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.PUBLISHED


class NothingToWriteError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.ALL_WRITTEN


class ProjectRoundNotAvailableError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = RoundMessage.PROJECTS_NOT_READY


class ProjectNotCheckableError(AppError):
    status_code = status.HTTP_409_CONFLICT
