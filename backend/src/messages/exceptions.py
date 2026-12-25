from fastapi import status

from src.exceptions import AppError
from src.messages.constants import MessageText


class CandidateWithdrawnError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = MessageText.WITHDRAWN


class MessageNotResendableError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = MessageText.NOT_RESENDABLE


class MessageBeingSentError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = MessageText.BEING_SENT


class NoCampaignError(AppError):
    """Messages are written for a campaign. People added directly have none yet."""

    status_code = status.HTTP_409_CONFLICT
    message = MessageText.NO_CAMPAIGN
