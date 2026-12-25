from typing import Annotated

from fastapi import APIRouter, Depends

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.live_view import service
from src.live_view.constants import LiveViewMessage
from src.live_view.schemas import LiveInterviewList, LiveView, ViewingList
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(prefix="/voice-interviews", tags=["live view"])

CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]
# Of the built-in roles, only the admin of the organisation has it
CanAudit = Annotated[AuthContext, Depends(require_permission("settings.update"))]

REVIEW_ONLY = (
    "Requires `candidates.read`, or `candidates.review` for assigned campaigns. "
)
ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "No permission",
    404: "Not found in your organisation, or not assigned to you",
    422: "Validation failed",
}


@router.get(
    "/live",
    operation_id="list_live_interviews",
    summary="Interviews that are live now",
    description=REVIEW_ONLY + "Only interviews this person may open.",
    responses=error_responses({401: ERRORS[401], 403: ERRORS[403]}),
)
async def list_live_interviews(
    context: CanReview, session: DbSession
) -> ApiResponse[LiveInterviewList]:
    try:
        interviews = await service.list_live(session, context)
        return success(LiveViewMessage.LISTED, interviews)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{session_id}/live-view",
    operation_id="start_live_view",
    summary="Watch a live interview",
    description=(
        REVIEW_ONLY + "Nobody in the room sees the viewer, who cannot speak, write or "
        "show anything. Every viewing is on record. Confirm it every 15 seconds, or it "
        "ends after 45. On 409, `data.reason` is `turned_off`, `not_live`, "
        "`not_agreed` or `viewer_limit`."
    ),
    responses=error_responses(
        {
            **ERRORS,
            409: "Watching is not possible now. See `data.reason`",
            503: "The voice service is not available. Try again",
        }
    ),
)
async def start_live_view(
    session_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[LiveView]:
    try:
        view = await service.start(session, context, session_id)
        return success(LiveViewMessage.STARTED, view)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{session_id}/live-view/{viewing_id}/confirm",
    operation_id="confirm_live_view",
    summary="Keep watching",
    description=(
        REVIEW_ONLY + "Call it every 15 seconds. On 409 the viewing is over: leave the "
        "room. `data.reason` is `left`, `timed_out`, `interview_ended`, "
        "`no_permission` or `replaced`."
    ),
    responses=error_responses({**ERRORS, 409: "The viewing is over"}),
)
async def confirm_live_view(
    session_id: IdStr, viewing_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.confirm(session, context, session_id, viewing_id)
        return success(LiveViewMessage.CONFIRMED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{session_id}/live-view/{viewing_id}/end",
    operation_id="end_live_view",
    summary="Stop watching",
    description=REVIEW_ONLY + "Safe to repeat.",
    responses=error_responses(ERRORS),
)
async def end_live_view(
    session_id: IdStr, viewing_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.end(session, context, session_id, viewing_id)
        return success(LiveViewMessage.ENDED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{session_id}/viewings",
    operation_id="list_live_viewings",
    summary="Who watched this interview",
    description="Requires `settings.update` and access to the candidate.",
    responses=error_responses(ERRORS),
)
async def list_live_viewings(
    session_id: IdStr, context: CanAudit, session: DbSession
) -> ApiResponse[ViewingList]:
    try:
        viewings = await service.list_viewings(session, context, session_id)
        return success(LiveViewMessage.VIEWINGS, viewings)
    except Exception as exc:
        raise_api_error(exc)
