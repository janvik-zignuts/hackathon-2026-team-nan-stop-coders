from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from src.auth.dependencies import (
    DbSession,
    PlatformAdmin,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.discussion_topics import service
from src.discussion_topics.constants import (
    Level,
    TopicMessage,
    TopicOwner,
    WorkField,
)
from src.discussion_topics.schemas import (
    AvailableTopic,
    TopicCreate,
    TopicRead,
    TopicUpdate,
)
from src.exceptions import raise_api_error
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success
from voice_agent.contract import TopicCategory

router = APIRouter(prefix="/platform/discussion-topics", tags=["platform settings"])
team_router = APIRouter(prefix="/discussion-topics", tags=["group discussions"])

CanRead = Annotated[
    AuthContext,
    Depends(
        require_any_permission(
            "group_discussions.read", "campaigns.read", "campaigns.update"
        )
    ),
]
CanCreate = Annotated[
    AuthContext, Depends(require_permission("group_discussions.create"))
]
CanManage = Annotated[
    AuthContext, Depends(require_permission("group_discussions.manage"))
]

TopicId = Annotated[IdStr, Path(description="Discussion topic ID")]

ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "Not a platform admin, or wrong origin",
    422: "Validation failed",
}
TEAM_ERRORS = {**ERRORS, 403: "No permission, or wrong origin"}
NOT_FOUND = {404: "Not found"}
TITLE_IN_USE = {409: TopicMessage.TITLE_IN_USE}


@router.get(
    "",
    operation_id="list_discussion_topics",
    summary="List group discussion topics",
    description=(
        "Platform admin only. Newest first. All organisations share these topics, and "
        "teams can choose one for a group discussion. Topics that an organisation "
        "wrote itself are private and not in the list."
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


# For the hiring team of one organisation


@team_router.get(
    "",
    operation_id="list_available_discussion_topics",
    summary="List the topics my organisation can use",
    description=(
        "Requires `group_discussions.read`, `campaigns.read` or `campaigns.update`. The "
        "organisation's own topics first, then those of Verviq. Only `owner=own` can be "
        "changed. For a round of the kind `group_discussion`, copy `title` and "
        "`description` into its content. For the discussion of an AI interview, send "
        "`topic_id`."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def list_available_discussion_topics(
    context: CanRead,
    session: DbSession,
    page: Annotated[PaginationParams, Depends(pagination_params)],
    owner: Annotated[
        TopicOwner | None, Query(description="Only topics of this owner")
    ] = None,
    category: Annotated[
        TopicCategory | None, Query(description="Only this category")
    ] = None,
    field: Annotated[
        WorkField | None, Query(description="Only this field of work")
    ] = None,
    level: Annotated[Level | None, Query(description="Only this level")] = None,
    search: Annotated[
        str | None,
        Query(max_length=200, description="Part of the title or description"),
    ] = None,
) -> ApiResponse[PaginatedData[AvailableTopic]]:
    try:
        items, total = await service.list_available(
            session,
            context.organisation_id,
            owner=owner,
            category=category,
            field=field,
            level=level,
            search=search,
            page=page,
        )
        data = PaginatedData[AvailableTopic](
            items=items, total=total, page=page.page, page_size=page.page_size
        )
        return success(TopicMessage.LISTED, data)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_own_discussion_topic",
    summary="Add a topic for my organisation",
    description=(
        "Requires `group_discussions.create`. Only this organisation sees it. Its title "
        "may be the same as one of Verviq's."
    ),
    responses=error_responses({**TEAM_ERRORS, **TITLE_IN_USE}),
)
async def create_own_discussion_topic(
    data: TopicCreate, context: CanCreate, session: DbSession
) -> ApiResponse[AvailableTopic]:
    try:
        topic = await service.create_topic(
            session, context.user, data, organisation_id=context.organisation_id
        )
        return success(TopicMessage.CREATED, topic, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@team_router.patch(
    "/{topic_id}",
    operation_id="update_own_discussion_topic",
    summary="Edit a topic of my organisation",
    description=(
        "Requires `group_discussions.manage`. 404 for a topic of Verviq. Invitations "
        "that were sent already keep the old text."
    ),
    responses=error_responses({**TEAM_ERRORS, **NOT_FOUND, **TITLE_IN_USE}),
)
async def update_own_discussion_topic(
    topic_id: TopicId, data: TopicUpdate, context: CanManage, session: DbSession
) -> ApiResponse[AvailableTopic]:
    try:
        topic = await service.update_topic(
            session,
            context.user,
            topic_id,
            data,
            organisation_id=context.organisation_id,
        )
        return success(TopicMessage.UPDATED, topic)
    except Exception as exc:
        raise_api_error(exc)


@team_router.delete(
    "/{topic_id}",
    operation_id="delete_own_discussion_topic",
    summary="Delete a topic of my organisation",
    description=(
        "Requires `group_discussions.manage`. 404 for a topic of Verviq. A round that "
        "uses it asks for another topic at the next invitation."
    ),
    responses=error_responses({**TEAM_ERRORS, **NOT_FOUND}),
)
async def delete_own_discussion_topic(
    topic_id: TopicId, context: CanManage, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.delete_topic(
            session, context.user, topic_id, organisation_id=context.organisation_id
        )
        return success(TopicMessage.DELETED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
