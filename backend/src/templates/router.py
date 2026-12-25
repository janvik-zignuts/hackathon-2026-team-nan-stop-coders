from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from src.auth.dependencies import DbSession, require_permission
from src.auth.service import AuthContext
from src.campaigns import service as campaign_service
from src.exceptions import raise_api_error
from src.pagination import PaginationParams, pagination_params
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success
from src.templates import service
from src.templates.constants import ReadyMadeCode, TemplateMessage
from src.templates.schemas import (
    JobAdded,
    JobDuplicate,
    JobFromTemplate,
    TemplateCreate,
    TemplateLibrary,
    TemplateRead,
    TemplateUpdate,
)

router = APIRouter(tags=["templates"])

CanRead = Annotated[AuthContext, Depends(require_permission("templates.read"))]
CanCreate = Annotated[AuthContext, Depends(require_permission("templates.create"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("templates.update"))]
CanDelete = Annotated[AuthContext, Depends(require_permission("templates.delete"))]
CanChangeCampaign = Annotated[
    AuthContext, Depends(require_permission("campaigns.update"))
]
TemplateId = Annotated[IdStr, Path(description="A saved template")]

ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "No permission for this action",
    422: "Validation failed. `data.errors` lists each `field` and `error`",
}
NOT_FOUND = {404: "It does not exist in your organisation"}
NOT_READABLE = {409: "The saved template can no longer be used"}
CHANGED = {
    409: "Someone else saved the campaign first, it is closed, it already has 20 jobs, "
    "or the template can no longer be used"
}
NEW_JOB = (
    "The new job has its own copy of the details, skills, rounds, interviewers and "
    "questions. Nothing in it is approved yet, and it has no candidates. It is `active` in "
    "a draft campaign and `inactive` in a published one, until it is finalised and made "
    "active."
)


@router.get(
    "/templates",
    operation_id="list_job_templates",
    summary="List job templates",
    description=(
        "Requires `templates.read`. `ready_made` holds the ones by Verviq, and `items` the "
        "saved ones of the organisation, newest first. `search` looks only at the saved "
        "ones."
    ),
    responses=error_responses(ERRORS),
)
async def list_job_templates(
    context: CanRead,
    session: DbSession,
    page: Annotated[PaginationParams, Depends(pagination_params)],
    search: Annotated[
        str | None, Query(max_length=200, description="Part of the name")
    ] = None,
) -> ApiResponse[TemplateLibrary]:
    try:
        items, total = await service.list_templates(
            session, context, page=page, search=search
        )
        return success(
            TemplateMessage.LISTED,
            TemplateLibrary(
                ready_made=service.list_ready_made(),
                items=items,
                total=total,
                page=page.page,
                page_size=page.page_size,
            ),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/templates",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_job_template",
    summary="Save a job as a template",
    description=(
        "Requires `templates.create`. Keeps a copy of the whole setup of a job, without its "
        "candidates, openings, dates and rules. Later changes of the job do not change the "
        "template."
    ),
    responses=error_responses(
        {
            **ERRORS,
            **NOT_FOUND,
            409: "A part of the job is not approved yet. `data.missing` lists them",
        }
    ),
)
async def create_job_template(
    data: TemplateCreate, context: CanCreate, session: DbSession
) -> ApiResponse[TemplateRead]:
    try:
        template = await service.save_template(session, context, data)
        return success(TemplateMessage.SAVED, template, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/templates/{template_id}",
    operation_id="get_job_template",
    summary="Get a job template",
    description=(
        "Requires `templates.read`. The whole setup, to look at it before it is used."
    ),
    responses=error_responses({**ERRORS, **NOT_FOUND, **NOT_READABLE}),
)
async def get_job_template(
    template_id: Annotated[
        ReadyMadeCode | IdStr,
        Path(description="A saved template, or `campus`, `lateral` or `sales`"),
    ],
    context: CanRead,
    session: DbSession,
) -> ApiResponse[TemplateRead]:
    try:
        template = await service.read_template(session, context, template_id)
        return success(TemplateMessage.FETCHED, template)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/templates/{template_id}",
    operation_id="update_job_template",
    summary="Rename a saved template",
    description=(
        "Requires `templates.update`. To change what is in it, make a job from it, edit the "
        "job and save that one as a new template."
    ),
    responses=error_responses({**ERRORS, **NOT_FOUND, **NOT_READABLE}),
)
async def update_job_template(
    template_id: TemplateId,
    data: TemplateUpdate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[TemplateRead]:
    try:
        template = await service.rename_template(
            session, context, template_id, data.name
        )
        return success(TemplateMessage.RENAMED, template)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/templates/{template_id}",
    operation_id="delete_job_template",
    summary="Delete a saved template",
    description=(
        "Requires `templates.delete`. Jobs that were made from it do not change."
    ),
    responses=error_responses({**ERRORS, **NOT_FOUND}),
)
async def delete_job_template(
    template_id: TemplateId, context: CanDelete, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.delete_template(session, context, template_id)
        return success(TemplateMessage.DELETED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/jobs/from-template",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_job_from_template",
    summary="Add a job from a template",
    description=f"Requires `campaigns.update`. {NEW_JOB}",
    responses=error_responses({**ERRORS, **NOT_FOUND, **CHANGED}),
)
async def add_job_from_template(
    campaign_id: IdStr,
    data: JobFromTemplate,
    context: CanChangeCampaign,
    session: DbSession,
) -> ApiResponse[JobAdded]:
    try:
        campaign, job_id = await service.add_from_template(
            session, context, campaign_id, data
        )
        return success(
            TemplateMessage.JOB_ADDED,
            JobAdded(
                job_id=job_id,
                campaign=await campaign_service.read_campaign(
                    session, context, campaign
                ),
            ),
            status.HTTP_201_CREATED,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/campaigns/{campaign_id}/jobs/{job_id}/duplicate",
    status_code=status.HTTP_201_CREATED,
    operation_id="duplicate_campaign_job",
    summary="Duplicate a job",
    description=(
        "Requires `campaigns.update`. Use it to change a job that is locked because someone "
        f"applied. The title starts with `Copy of`. {NEW_JOB}"
    ),
    responses=error_responses({**ERRORS, **NOT_FOUND, **CHANGED}),
)
async def duplicate_campaign_job(
    campaign_id: IdStr,
    job_id: IdStr,
    data: JobDuplicate,
    context: CanChangeCampaign,
    session: DbSession,
) -> ApiResponse[JobAdded]:
    try:
        campaign, new_job_id = await service.duplicate_job(
            session, context, campaign_id, job_id, data
        )
        return success(
            TemplateMessage.JOB_DUPLICATED,
            JobAdded(
                job_id=new_job_id,
                campaign=await campaign_service.read_campaign(
                    session, context, campaign
                ),
            ),
            status.HTTP_201_CREATED,
        )
    except Exception as exc:
        raise_api_error(exc)
