from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.background_jobs.constants import JobStatus
from src.background_jobs.schemas import JobQueued
from src.exceptions import raise_api_error
from src.messages import service
from src.messages.constants import MessageStatus, MessageText
from src.messages.schemas import (
    MessagePreview,
    MessagePreviewRequest,
    MessageRead,
    PersonalLink,
)
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["messages"])

CanRead = Annotated[AuthContext, Depends(require_permission("candidates.read"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]
CanPreview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.update", "reports.decide"))
]
Page = Annotated[PaginationParams, Depends(pagination_params)]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = (
    "No permission, the account or organisation is not active, or wrong origin"
)
NOT_FOUND = "Not found in your organisation"
INVALID = "Validation failed"
WITHDRAWN = "The person's data was deleted"


@router.get(
    "/messages",
    operation_id="list_messages",
    summary="List emails to candidates",
    description=(
        "Requires `candidates.read`. Newest first. When email is not set up, this is "
        "where the team reads what would have been sent (`simulated`)."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_messages(
    context: CanRead,
    session: DbSession,
    page: Page,
    status: Annotated[
        MessageStatus | None, Query(description="Only this status")
    ] = None,
    application_id: Annotated[
        IdStr | None, Query(description="Only messages about this application")
    ] = None,
    campaign_id: Annotated[
        IdStr | None, Query(description="Only messages of this campaign")
    ] = None,
) -> ApiResponse[PaginatedData[MessageRead]]:
    try:
        messages = await service.list_messages(
            session,
            context,
            page,
            status=status,
            application_id=application_id,
            campaign_id=campaign_id,
        )
        return success(MessageText.LISTED, messages)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/messages/{message_id}/resend",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="resend_message",
    summary="Send a message again",
    description=(
        "Requires `candidates.update`. For a message that is `failed` or `simulated`, "
        "or stays `queued` because the worker stopped. One that still waits is not sent "
        "twice. An email with a personal link gets a new link. Read the result "
        "from `GET /background-jobs/{job_id}` or the message's status."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Already sent, being sent, or the person's data was deleted",
            422: INVALID,
        }
    ),
)
async def resend_message(
    message_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[JobQueued]:
    try:
        job = await service.resend_message(session, context, message_id)
        return success(
            MessageText.RESEND_STARTED,
            JobQueued(job_id=job.id, status=JobStatus(job.status)),
            status.HTTP_202_ACCEPTED,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/personal-link",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_personal_link",
    summary="Create a personal link to share by hand",
    description=(
        "Requires `candidates.update`. For when the email did not arrive or email is "
        "not set up. Whoever has the link can act as this candidate. Links sent earlier "
        "keep working."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: WITHDRAWN,
            422: INVALID,
        }
    ),
)
async def create_personal_link(
    application_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[PersonalLink]:
    try:
        link = await service.create_link(session, context, application_id)
        return success(MessageText.LINK_CREATED, link, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/message-preview",
    operation_id="preview_message",
    summary="Preview what a candidate will read",
    description=(
        "Requires `candidates.update` or `reports.decide`. Saves and sends nothing. For "
        "an interview message, send the times that are chosen on the screen; without "
        "them the saved time is used, if there is one."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: WITHDRAWN,
            422: INVALID,
        }
    ),
)
async def preview_message(
    application_id: IdStr,
    data: MessagePreviewRequest,
    context: CanPreview,
    session: DbSession,
) -> ApiResponse[MessagePreview]:
    try:
        preview = await service.preview(session, context, application_id, data)
        return success(MessageText.PREVIEWED, preview)
    except Exception as exc:
        raise_api_error(exc)
