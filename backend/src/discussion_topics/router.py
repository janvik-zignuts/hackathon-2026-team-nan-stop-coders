from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from src.auth.dependencies import DbSession, PlatformAdmin, require_permission
from src.auth.service import AuthContext
from src.discussion_topics import service
from src.discussion_topics.constants import Level, TopicMessage, WorkField
from src.discussion_topics.schemas import TopicCreate, TopicRead, TopicUpdate
from src.exceptions import raise_api_error
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success

router = APIRouter(prefix="/platform/discussion-topics", tags=["platform settings"])
# The same list for the teams that set up rounds. They can only read it
team_router = APIRouter(prefix="/discussion-topics", tags=["rounds"])

CanUpdate = Annotated[AuthContext, Depends(require_permission("campaigns.update"))]

TopicId = Annotated[IdStr, Path(description="Discussion topic ID")]

ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "Not a platform admin, or wrong origin",
    422: "Validation failed",
}
NOT_FOUND = {404: "Not found"}
TITLE_IN_USE = {409: TopicMessage.TITLE_IN_USE}


@router.get(
    "",
    operation_id="list_discussion_topics",
    summary="List group discussion topics",
    description=(
        "Platform admin only. Newest first. All organisations share them, and teams "
        "can choose one for a group discussion."
    ),
    responses=error_responses(ERRORS),
)
async def list_discussion_topics(
    _: PlatformAdmin,
    session: DbSession,
    page: Annotated[PaginationParams, Depends(pagination_params)],
    field: Annotated[
        WorkField | None, Query(description="Only this field of work")
    ] = None,
    level: Annotated[Level | None, Query(description="Only this level")] = None,
    search: Annotated[
        str | None,
        Query(max_length=200, description="Part of the title or description"),
    ] = None,
) -> ApiResponse[PaginatedData[TopicRead]]:
    try:
        items, total = await service.list_topics(
            session, field=field, level=level, search=search, page=page
        )
        data = PaginatedData[TopicRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(TopicMessage.LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "",
    operation_id="list_topics_for_round",
    summary="List topics for a group discussion",
    description=(
        "Requires `campaigns.update`. Newest first. Copy `title` and `description` into "
        "`topic` and `background` of the round, and save it with `PUT "
        "/rounds/{step_id}/content`. A later change of the topic does not change the round."
    ),
    responses=error_responses(
        {
            401: "Not logged in, or the session has ended",
            403: "No permission for this action",
            422: "Validation failed",
        }
    ),
)
async def list_topics_for_round(
    _: CanUpdate,
    session: DbSession,
    page: Annotated[PaginationParams, Depends(pagination_params)],
    field: Annotated[
        WorkField | None, Query(description="Only this field of work")
    ] = None,
    level: Annotated[Level | None, Query(description="Only this level")] = None,
    search: Annotated[
        str | None,
        Query(max_length=200, description="Part of the title or description"),
    ] = None,
) -> ApiResponse[PaginatedData[TopicRead]]:
    try:
        items, total = await service.list_topics(
            session, field=field, level=level, search=search, page=page
        )
        data = PaginatedData[TopicRead](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(TopicMessage.LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_discussion_topic",
    summary="Add a group discussion topic",
    description="Platform admin only.",
    responses=error_responses({**ERRORS, **TITLE_IN_USE}),
)
async def create_discussion_topic(
    data: TopicCreate, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[TopicRead]:
    try:
        topic = await service.create_topic(session, admin.user, data)
        return success(TopicMessage.CREATED, topic, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/{topic_id}",
    operation_id="update_discussion_topic",
    summary="Edit a group discussion topic",
    description="Platform admin only.",
    responses=error_responses({**ERRORS, **NOT_FOUND, **TITLE_IN_USE}),
)
async def update_discussion_topic(
    topic_id: TopicId, data: TopicUpdate, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[TopicRead]:
    try:
        topic = await service.update_topic(session, admin.user, topic_id, data)
        return success(TopicMessage.UPDATED, topic)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/{topic_id}",
    operation_id="delete_discussion_topic",
    summary="Delete a group discussion topic",
    description="Platform admin only. Old discussions can still show it.",
    responses=error_responses({**ERRORS, **NOT_FOUND}),
)
async def delete_discussion_topic(
    topic_id: TopicId, admin: PlatformAdmin, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.delete_topic(session, admin.user, topic_id)
        return success(TopicMessage.DELETED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
