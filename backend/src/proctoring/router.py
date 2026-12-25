from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime

from proctor_worker.contract import (
    EventBatch,
    ProctoringConfig,
    StateAnswer,
    StateReport,
)
from src.auth.dependencies import DbSession, require_any_permission
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.interview_agent.dependencies import require_service_token
from src.proctoring import service
from src.proctoring.constants import ProctoringMessage
from src.proctoring.schemas import (
    IntegrityReview,
    IntegritySummary,
    ProctoringOptions,
    Timeline,
    TimelineItem,
)
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(tags=["proctoring"])
internal_router = APIRouter(
    prefix="/internal/interviews",
    tags=["internal: proctor worker"],
    dependencies=[Depends(require_service_token)],
)

CanSetUp = Annotated[
    AuthContext,
    Depends(require_any_permission("candidates.update", "campaigns.update")),
]
CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]

REVIEW_ONLY = (
    "Requires `candidates.read`, or `candidates.review` for assigned campaigns. "
)
TEAM_ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "No permission",
    404: "Not found in your organisation, or not assigned to you",
    422: "Validation failed",
}
INTERNAL = (
    "Only for the proctor worker, with the service token. Never for the frontend. "
)
INTERNAL_ERRORS = {
    401: "The service token is missing or wrong",
    404: "Unknown interview, or it is not proctored",
    422: "Validation failed",
}


@router.get(
    "/proctoring/options",
    operation_id="get_proctoring_options",
    summary="Read whether interviews can be proctored",
    description=(
        'For the box "Enable proctoring". Requires `candidates.update` or '
        "`campaigns.update`."
    ),
    responses=error_responses(
        {401: "Not logged in, or the session has ended", 403: "No permission"}
    ),
)
async def get_proctoring_options(context: CanSetUp) -> ApiResponse[ProctoringOptions]:
    try:
        return success(ProctoringMessage.OPTIONS, service.get_options())
    except Exception as exc:
        raise_api_error(exc)


# The hiring team


@router.get(
    "/voice-interviews/{session_id}/integrity",
    operation_id="get_integrity_summary",
    summary="What was noticed during an interview, in numbers",
    description=(
        REVIEW_ONLY + "`is_review_suggested` only asks someone to look. Nothing here "
        "changes a mark or a stage."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def get_integrity_summary(
    session_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[IntegritySummary]:
    try:
        summary = await service.read_summary(session, context, session_id)
        return success(ProctoringMessage.SUMMARY, summary)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/voice-interviews/{session_id}/integrity/timeline",
    operation_id="get_integrity_timeline",
    summary="Everything that was noticed, in order, with pictures",
    description=(
        REVIEW_ONLY + "Camera and page events together. Links work for 5 minutes. "
        "During a live interview, ask every 5 seconds with `changed_after` set to the "
        "last `server_now`, and replace items with the same `id`. A call without "
        "`changed_after` is written to the audit log."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def get_integrity_timeline(
    session_id: IdStr,
    context: CanReview,
    session: DbSession,
    changed_after: AwareDatetime | None = None,
) -> ApiResponse[Timeline]:
    try:
        timeline = await service.read_timeline(
            session, context, session_id, changed_after
        )
        return success(ProctoringMessage.TIMELINE, timeline)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/voice-interviews/{session_id}/integrity/{event_id}/review",
    operation_id="review_integrity_event",
    summary="Confirm or dismiss something that was noticed",
    description=(
        REVIEW_ONLY + "For items of the timeline with `can_review`. Written to the "
        "audit log. Changes no mark and no stage."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def review_integrity_event(
    session_id: IdStr,
    event_id: IdStr,
    data: IntegrityReview,
    context: CanReview,
    session: DbSession,
) -> ApiResponse[TimelineItem]:
    try:
        item = await service.review(session, context, session_id, event_id, data)
        return success(ProctoringMessage.REVIEWED, item)
    except Exception as exc:
        raise_api_error(exc)


# The proctor worker


@internal_router.get(
    "/{interview_id}/proctoring-config",
    operation_id="get_proctoring_config",
    summary="What to check in an interview",
    description=INTERNAL + "When `is_running` is false, the worker does not join.",
    responses=error_responses(INTERNAL_ERRORS),
)
async def get_proctoring_config(
    interview_id: IdStr, session: DbSession
) -> ApiResponse[ProctoringConfig]:
    try:
        config = await service.read_config(session, interview_id)
        return success(ProctoringMessage.CONFIG, config)
    except Exception as exc:
        raise_api_error(exc)


@internal_router.post(
    "/{interview_id}/proctoring-events",
    operation_id="save_proctoring_events",
    summary="Save what was noticed",
    description=(
        INTERNAL + "Up to 50 events. The worker makes every ID, so sending a batch "
        "again is safe. An event with a picture gets a job that uploads it."
    ),
    responses=error_responses(INTERNAL_ERRORS),
)
async def save_proctoring_events(
    interview_id: IdStr, data: EventBatch, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.save_events(session, interview_id, data)
        return success(ProctoringMessage.EVENTS_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@internal_router.post(
    "/{interview_id}/proctoring-state",
    operation_id="save_proctoring_state",
    summary="Report how the checks go",
    description=(
        INTERNAL + "Every 5 seconds, with totals. The result of the scan sends the "
        "interviewer. When `is_running` is false, the worker leaves the room."
    ),
    responses=error_responses(INTERNAL_ERRORS),
)
async def save_proctoring_state(
    interview_id: IdStr, data: StateReport, session: DbSession
) -> ApiResponse[StateAnswer]:
    try:
        answer = await service.save_state(session, interview_id, data)
        return success(ProctoringMessage.STATE_SAVED, answer)
    except Exception as exc:
        raise_api_error(exc)
