from fastapi import status

from src.campaigns.constants import CampaignMessage
from src.exceptions import AppError


class CampaignChangedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = "Someone else saved first. Load the latest version and try again."


class CampaignLockedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.JOB_LOCKED


class SetupInJobError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.SETUP_IN_JOB


class SetupFinalisedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.FINALISED


class EditsWouldBeLostError(AppError):
    """Send the request again with `replace_edits=true` after the person confirms."""

    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.EDITS_WOULD_BE_LOST

    def __init__(self) -> None:
        super().__init__(data={"needs_confirmation": True})


class CampaignClosedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.CLOSED


class DetailsLockedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.DETAILS_LOCKED


class DirectSetupError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.DIRECT_ONLY_JOB


class SetupIncompleteError(AppError):
    """`data.missing` lists every item that is missing, as `{step, text}`."""

    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.SETUP_MUST_STAY_COMPLETE


class StepInUseError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.STEP_IN_USE


class NoStepsError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.NO_STEPS


class NotDraftError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.ONLY_DRAFT


class SuggestionsNotAllowedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.NO_SUGGESTIONS


class NotPublishedError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.NOT_PUBLISHED


class StatusChangeError(AppError):
    status_code = status.HTTP_409_CONFLICT
    message = CampaignMessage.STATUS_CHANGE_NOT_ALLOWED


class SetupFieldError(AppError):
    """A field problem found in the service, in the shape of a validation error."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

    def __init__(self, field: str, error: str) -> None:
        super().__init__(error, data={"errors": [{"field": field, "error": error}]})
