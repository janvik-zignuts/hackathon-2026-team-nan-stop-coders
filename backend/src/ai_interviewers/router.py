from typing import Annotated

from fastapi import APIRouter, Path, status

from src.ai_interviewers import service
from src.ai_interviewers.constants import InterviewerMessage
from src.ai_interviewers.schemas import (
    InterviewerDetails,
    InterviewerList,
    InterviewerRead,
    InterviewerUpdate,
)
from src.auth.dependencies import DbSession, PlatformAdmin
from src.exceptions import raise_api_error
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(prefix="/platform/ai-interviewers", tags=["platform settings"])

InterviewerId = Annotated[IdStr, Path(description="AI interviewer ID")]

ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "Not a platform admin, or wrong origin",
    422: "Validation failed",
}
NOT_FOUND = {404: "Not found"}


@router.get(
    "",
    operation_id="list_ai_interviewers",
    summary="List AI interviewers",
    description=(
        "Platform admin only. With the draft and the published values. All "
        "organisations share them. No interview uses them yet."
    ),
    responses=error_responses(ERRORS),
)
async def list_ai_interviewers(
    _: PlatformAdmin, session: DbSession
) -> ApiResponse[InterviewerList]:
    try:
        items = await service.list_interviewers(session)
        return success(InterviewerMessage.LISTED, InterviewerList(items=items))
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_ai_interviewer",
    summary="Add an AI interviewer",
    description="Platform admin only. Starts as a draft.",
    responses=error_responses(ERRORS),
)
async def create_ai_interviewer(
    data: InterviewerDetails, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[InterviewerRead]:
    try:
        interviewer = await service.create_interviewer(session, admin.user, data)
        return success(InterviewerMessage.CREATED, interviewer, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/{interviewer_id}",
    operation_id="update_ai_interviewer",
    summary="Edit the draft of an AI interviewer",
    description="Platform admin only. The published values stay in use.",
    responses=error_responses({**ERRORS, **NOT_FOUND}),
)
async def update_ai_interviewer(
    interviewer_id: InterviewerId,
    data: InterviewerUpdate,
    admin: PlatformAdmin,
    session: DbSession,
) -> ApiResponse[InterviewerRead]:
    try:
        interviewer = await service.update_interviewer(
            session, admin.user, interviewer_id, data
        )
        return success(InterviewerMessage.UPDATED, interviewer)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{interviewer_id}/publish",
    operation_id="publish_ai_interviewer",
    summary="Publish the draft of an AI interviewer",
    description="Platform admin only. Interviews that already started must not change.",
    responses=error_responses(
        {**ERRORS, **NOT_FOUND, 409: InterviewerMessage.NOTHING_TO_PUBLISH}
    ),
)
async def publish_ai_interviewer(
    interviewer_id: InterviewerId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[InterviewerRead]:
    try:
        interviewer = await service.publish_interviewer(
            session, admin.user, interviewer_id
        )
        return success(InterviewerMessage.PUBLISHED, interviewer)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/{interviewer_id}",
    operation_id="delete_ai_interviewer",
    summary="Delete an AI interviewer",
    description="Platform admin only. Nobody can choose it any more.",
    responses=error_responses({**ERRORS, **NOT_FOUND}),
)
async def delete_ai_interviewer(
    interviewer_id: InterviewerId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.delete_interviewer(session, admin.user, interviewer_id)
        return success(InterviewerMessage.DELETED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
