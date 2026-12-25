from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.jobs import service
from src.jobs.constants import SEARCH_MAX_LENGTH, JobOutcome, JobStatus
from src.jobs.schemas import JobCreate, JobListItem, JobRead, JobUpdate
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(prefix="/jobs", tags=["jobs"])

# There is no permission of its own for jobs yet: they are part of the hiring setup
CanSee = Annotated[
    AuthContext,
    Depends(require_any_permission("campaigns.read", "candidates.read")),
]
CanCreate = Annotated[AuthContext, Depends(require_permission("campaigns.create"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("campaigns.update"))]
Page = Annotated[PaginationParams, Depends(pagination_params)]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = "No permission for this action"
NOT_FOUND = "The job does not exist in your organisation"
INVALID = "Validation failed. `data.errors` lists each `field` and `error`"
LOCKED = (
    "The details cannot change: a campaign uses the job (change them there), or "
    "someone has applied. Status, openings and skills can still change"
)


@router.get(
    "",
    operation_id="list_jobs",
    summary="List jobs",
    description=(
        "Requires `campaigns.read` or `candidates.read`. Every job of the organisation, "
        "whether made in a campaign or on its own, newest first. Use it to choose the "
        "job when adding people without a campaign."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_jobs(
    context: CanSee,
    session: DbSession,
    page: Page,
    search: Annotated[
        str | None,
        Query(max_length=SEARCH_MAX_LENGTH, description="Part of the title"),
    ] = None,
    status: Annotated[JobStatus | None, Query(description="Only this status")] = None,
) -> ApiResponse[PaginatedData[JobListItem]]:
    try:
        items, total = await service.list_jobs(
            session, context, page=page, search=search, status=status
        )
        return success(
            JobOutcome.LISTED,
            PaginatedData(
                items=items, total=total, page=page.page, page_size=page.page_size
            ),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_job",
    summary="Create a job without a campaign",
    description=(
        "Requires `campaigns.create`. The skills are matched against the resumes of "
        "people added to this job without a campaign. A campaign that later uses the "
        "job keeps its own skills."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def create_job(
    data: JobCreate, context: CanCreate, session: DbSession
) -> ApiResponse[JobRead]:
    try:
        job = await service.create_job(session, context, data)
        return success(JobOutcome.CREATED, job, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{job_id}",
    operation_id="get_job",
    summary="Get a job",
    description="Requires `campaigns.read` or `candidates.read`.",
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_job(
    job_id: IdStr, context: CanSee, session: DbSession
) -> ApiResponse[JobRead]:
    try:
        return success(
            JobOutcome.FETCHED, await service.get_job(session, context, job_id)
        )
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/{job_id}",
    operation_id="update_job",
    summary="Change a job",
    description=(
        "Requires `campaigns.update`. Send only what changed; `skills`, when sent, "
        "replaces the list. `closed`: nobody new can be added to the job."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: LOCKED,
            422: INVALID,
        }
    ),
)
async def update_job(
    job_id: IdStr, data: JobUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[JobRead]:
    try:
        job = await service.update_job(session, context, job_id, data)
        return success(JobOutcome.UPDATED, job)
    except Exception as exc:
        raise_api_error(exc)
