from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request

from src.auth.dependencies import DbSession, require_any_permission
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.livekit.constants import LiveKitMessage
from src.recordings import service
from src.recordings.constants import RecordingMessage
from src.recordings.schemas import PlaybackLink, RecordingList
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(tags=["interview recordings"])
webhook_router = APIRouter(tags=["interview recordings"])

CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]
ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "Needs `candidates.read` or `candidates.review`",
    404: "Not found in your organisation, or not assigned to you",
    422: "Validation failed",
}


@router.get(
    "/applications/{application_id}/recordings",
    operation_id="list_interview_recordings",
    summary="Recordings of a candidate's voice interviews",
    description=(
        "Requires `candidates.read`, or `candidates.review` for assigned campaigns. "
        "The list is empty when nothing was recorded. A failed recording is listed "
        "with its `error_code`."
    ),
    responses=error_responses(ERRORS),
)
async def list_interview_recordings(
    application_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[RecordingList]:
    try:
        recordings = await service.list_recordings(session, context, application_id)
        return success(RecordingMessage.LISTED, recordings)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/applications/{application_id}/recordings/{recording_id}/link",
    operation_id="create_recording_link",
    summary="Get a private link to play a recording",
    description=(
        "Requires `candidates.read`, or `candidates.review` for assigned campaigns. "
        "The link stops working after a few minutes, so ask for a new one each time. "
        "Each call is written to the audit log."
    ),
    responses=error_responses({**ERRORS, 409: RecordingMessage.NOT_READY}),
)
async def create_recording_link(
    application_id: IdStr,
    recording_id: IdStr,
    context: CanReview,
    session: DbSession,
) -> ApiResponse[PlaybackLink]:
    try:
        link = await service.create_playback_link(
            session, context, application_id, recording_id
        )
        return success(RecordingMessage.LINK, link)
    except Exception as exc:
        raise_api_error(exc)


@webhook_router.post(
    "/livekit/webhooks",
    operation_id="receive_livekit_webhook",
    summary="Receive events from LiveKit",
    description=(
        "Only for LiveKit, never for the frontend. The signed token in "
        "`Authorization` is the only credential, and it covers the exact body. Uses "
        "the egress events; others are accepted and ignored."
    ),
    responses=error_responses({401: LiveKitMessage.WEBHOOK_NOT_VALID}),
)
async def receive_livekit_webhook(
    request: Request,
    session: DbSession,
    authorization: Annotated[str, Header(description="Made by LiveKit")] = "",
) -> ApiResponse[EmptyData]:
    try:
        await service.handle_webhook(session, await request.body(), authorization)
        return success(RecordingMessage.WEBHOOK_HANDLED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
