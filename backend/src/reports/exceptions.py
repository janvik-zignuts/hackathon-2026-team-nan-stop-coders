from fastapi import status

from src.exceptions import AppError
from src.reports.constants import ReportMessage


class NothingFinishedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = ReportMessage.NOTHING_FINISHED


class NotComparableError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    message = ReportMessage.NOT_COMPARABLE
