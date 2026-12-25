from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from src.auth.dependencies import (
    DbSession,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.background_jobs import schemas as job_schemas
from src.background_jobs.constants import JobStatus
from src.campaigns import service
from src.campaigns.constants import (
    CAMPAIGN_TEMPLATES,
    ApprovalPart,
    CampaignMessage,
    CampaignSort,
    CampaignStatus,
)
from src.campaigns.schemas import (
    ApprovalCreate,
    CampaignCreate,
    CampaignListItem,
    CampaignNotice,
    CampaignProgress,
    CampaignRead,
    CampaignUpdate,
    MissingItems,
    MonitoringUpdate,
    QrCode,
    ReviewerOptions,
    ReviewersUpdate,
    RulesUpdate,
    SkillsUpdate,
    StatusUpdate,
    StepsUpdate,
    TemplateList,
    TemplateRead,
)
from src.exceptions import raise_api_error
from src.jobs.schemas import SetupJobId
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(prefix="/campaigns", tags=["campaigns"])

CanSee = Annotated[
    AuthContext,
    Depends(require_any_permission("campaigns.read", "candidates.review")),
]
CanCreate = Annotated[AuthContext, Depends(require_permission("campaigns.create"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("campaigns.update"))]
Page = Annotated[PaginationParams, Depends(pagination_params)]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = "No permission for this action"
NOT_FOUND = "Not found in your organisation, or not assigned to you"
INVALID = "Validation failed. `data.errors` lists each `field` and `error`"
CHANGED_OR_LOCKED = (
    "Someone else saved first, the campaign is closed, or it is locked because someone "
    "has started. After publishing also when the setup would become incomplete: "
    "`data.missing` then lists `{step, job_id, text}`"
)


@router.get(
    "",
    operation_id="list_campaigns",
    summary="List campaigns",
    description=(
        "Requires `campaigns.read`. People with only `candidates.review` get the campaigns "
        "they are assigned to."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            422: INVALID,
        }
    ),
)
async def list_campaigns(
    context: CanSee,
    session: DbSession,
    page: Page,
    search: Annotated[
        str | None, Query(max_length=200, description="Part of the name")
    ] = None,
    status: Annotated[
        CampaignStatus | None, Query(description="Only this status")
    ] = None,
    sort: Annotated[
        CampaignSort,
        Query(description="`end_date`: the campaign that closes first comes first"),
    ] = CampaignSort.NEWEST,
) -> ApiResponse[PaginatedData[CampaignListItem]]:
    try:
        items, total = await service.list_campaigns(
            session, context, page=page, search=search, status=status, sort=sort
        )
        return success(
            CampaignMessage.LISTED,
            PaginatedData(
                items=items, total=total, page=page.page, page_size=page.page_size
            ),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/templates",
    operation_id="list_campaign_templates",
    summary="List campaign templates",
    description=(
        "Requires `campaigns.create`. The choices for a new campaign. `steps` is only an "
        "example of its rounds: a new job starts without rounds, and AI suggests them."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
        }
    ),
)
async def list_campaign_templates(_: CanCreate) -> ApiResponse[TemplateList]:
    try:
        items = [TemplateRead.model_validate(row) for row in CAMPAIGN_TEMPLATES]
        return success(CampaignMessage.TEMPLATES_LISTED, TemplateList(items=items))
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="create_campaign",
    summary="Create a draft campaign",
    description=(
        "Requires `campaigns.create`. The draft opens today and closes in 30 days, in the "
        "organisation's timezone."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            422: INVALID,
        }
    ),
)
async def create_campaign(
    data: CampaignCreate, context: CanCreate, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.create_campaign(session, context, data.template)
        return success(
            CampaignMessage.CREATED,
            await service.read_campaign(session, context, campaign),
            status.HTTP_201_CREATED,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{campaign_id}",
    operation_id="get_campaign",
    summary="Get a campaign",
    description=(
        "Requires `campaigns.read`, or `candidates.review` for an assigned campaign. "
        "`setup` holds everything for the setup and settings screens. It is null for people "
        "without `campaigns.update`."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def get_campaign(
    campaign_id: IdStr, context: CanSee, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.get_campaign(session, context, campaign_id)
        return success(
            CampaignMessage.FETCHED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/{campaign_id}",
    operation_id="update_campaign",
    summary="Save the details and jobs",
    description=(
        "Requires `campaigns.update`. Made for saving while typing: a draft accepts "
        "incomplete values, and publishing checks them. `jobs` holds one or more jobs: send "
        "`job_id` for a job that exists, or leave it out to create one. After publishing, "
        "the values must be complete, and dates, openings and jobs can change until the "
        "campaign closes. The name can change until the first application, and the details "
        "of a job while nobody applied for it and no other campaign uses it. `setup_step` "
        "can always be saved."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Someone else saved first, the campaign is closed, someone has already "
            "applied, or another campaign uses the job",
            422: INVALID,
        }
    ),
)
async def update_campaign(
    campaign_id: IdStr, data: CampaignUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.update_campaign(session, context, campaign_id, data)
        return success(
            CampaignMessage.SAVED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{campaign_id}/suggestions",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="suggest_campaign_setup",
    summary="Get skills from AI",
    description=(
        "Requires `campaigns.update`. Prepares one job, which needs a description of 40 "
        "characters or more. Only in a draft, or for an inactive job that nobody applied "
        "for. Starts a background job that replaces the skills of that job. A skill that is "
        "suggested again keeps its rounds; rounds of the others need approval again. When "
        "a person has changed the skills, the answer is 409 with "
        "`data.needs_confirmation`: ask, then send `replace_edits=true`. In a draft it "
        "also suggests who can apply, when that is still empty or this is the only job. "
        "Rounds come next, with `POST /campaigns/{campaign_id}/rounds/suggestions`. "
        "Follow the job with "
        "`GET /background-jobs/{job_id}`, then load the campaign again. A second request "
        "while the job is unfinished returns the same job.\n\n"
        "With `prepare_all=true` one background job does everything a job still needs: "
        "skills, an online test and an AI interview with their questions. It approves "
        "and finalises them in the name of the person who asked, so nothing is left to "
        "approve. Complete parts stay as they are, and who can apply is not changed. "
        "Follow `setup.jobs[].preparation` of the campaign. `replace_edits` is ignored."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "People can already apply for this job, someone has started, it is "
            "finalised, or a person's changes would be lost",
            422: "No job was chosen, or its description is too short",
        }
    ),
)
async def suggest_campaign_setup(
    campaign_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
    replace_edits: Annotated[
        bool, Query(description="True after the person agreed to lose their changes")
    ] = False,
    prepare_all: Annotated[
        bool,
        Query(description="True to prepare the whole job until it can be published"),
    ] = False,
) -> ApiResponse[job_schemas.JobQueued]:
    try:
        if prepare_all:
            job = await service.request_preparation(
                session, context, campaign_id, job_id
            )
        else:
            job = await service.request_suggestions(
                session, context, campaign_id, job_id, replace_edits=replace_edits
            )
        return success(
            CampaignMessage.PREPARATION_STARTED
            if prepare_all
            else CampaignMessage.SUGGESTIONS_STARTED,
            job_schemas.JobQueued(job_id=job.id, status=JobStatus(job.status)),
            status.HTTP_202_ACCEPTED,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/{campaign_id}/skills",
    operation_id="save_campaign_skills",
    summary="Save all skills",
    description=(
        "Requires `campaigns.update`. Send the full list of one job. Skills keep their IDs. A removed "
        "skill also removes its questions. The shares may differ from 100 while a draft. A "
        "change removes the approval of `skills`, and of the rounds that use a changed "
        "skill. Other rounds stay approved."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CHANGED_OR_LOCKED,
            422: INVALID,
        }
    ),
)
async def save_campaign_skills(
    campaign_id: IdStr,
    data: SkillsUpdate,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.save_skills(
            session, context, campaign_id, job_id, data
        )
        return success(
            CampaignMessage.SAVED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/{campaign_id}/rules",
    operation_id="save_campaign_rules",
    summary="Save who can apply",
    description=(
        "Requires `campaigns.update`. Still possible after someone has started. A change "
        "removes the approval of `rules`, and after publishing checks all applications "
        "again. Rules only flag people. They never remove anyone."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Someone else saved first, or the campaign is closed",
            422: INVALID,
        }
    ),
)
async def save_campaign_rules(
    campaign_id: IdStr, data: RulesUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.save_rules(session, context, campaign_id, data)
        return success(
            CampaignMessage.SAVED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/{campaign_id}/steps",
    operation_id="save_campaign_steps",
    summary="Save the rounds",
    description=(
        "Requires `campaigns.update`. Send the full list of 1 to 4 rounds of one job, in "
        "order: this adds, changes, reorders and removes rounds. Send the `id` of a saved "
        "round to keep its content. A change removes the approval of `steps`; a new name, "
        "skill or topic also removes the approval of that round. A removed round loses "
        "its content."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CHANGED_OR_LOCKED,
            422: INVALID,
        }
    ),
)
async def save_campaign_steps(
    campaign_id: IdStr,
    data: StepsUpdate,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.save_steps(session, context, campaign_id, job_id, data)
        return success(
            CampaignMessage.SAVED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{campaign_id}/approvals/{part}",
    operation_id="approve_campaign_part",
    summary="Approve a part of the setup",
    description=(
        "Requires `campaigns.update`. `skills` and `steps` (the rounds, "
        "without their content) are approved for each job and need shares that total 100. "
        "Every must-have skill must be in a round. `rules` belong to all jobs, so `job_id` is ignored. The body "
        "is optional. Approving twice keeps the first approval."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CHANGED_OR_LOCKED,
            422: "Nothing to approve, the shares do not total 100, or the rounds miss a "
            "must-have skill",
        }
    ),
)
async def approve_campaign_part(
    campaign_id: IdStr,
    part: ApprovalPart,
    context: CanUpdate,
    session: DbSession,
    data: ApprovalCreate | None = None,
    job_id: SetupJobId = None,
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.approve_part(
            session,
            context,
            campaign_id,
            job_id,
            part,
            updated_at=data.updated_at if data else None,
        )
        return success(
            CampaignMessage.PART_APPROVED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/{campaign_id}/approvals/{part}",
    operation_id="reopen_campaign_part",
    summary="Open a part of the setup again",
    description=(
        "Requires `campaigns.update`. Removes the approval, so that the part can be changed "
        "and approved again."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: CHANGED_OR_LOCKED,
            422: INVALID,
        }
    ),
)
async def reopen_campaign_part(
    campaign_id: IdStr,
    part: ApprovalPart,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.reopen_part(
            session, context, campaign_id, job_id, part
        )
        return success(
            CampaignMessage.APPROVAL_REMOVED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/{campaign_id}/monitoring",
    operation_id="set_campaign_monitoring",
    summary="Choose how to check for cheating",
    description=(
        "Requires `campaigns.update`. Sets the choice for every step of every job, until the campaign "
        "closes. A change raises `notice_version`, so people who have not started must accept "
        "the new notice."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The campaign is closed, or it has no step",
            422: INVALID,
        }
    ),
)
async def set_campaign_monitoring(
    campaign_id: IdStr, data: MonitoringUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.set_monitoring(
            session, context, campaign_id, data.monitoring
        )
        return success(
            CampaignMessage.SAVED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{campaign_id}/notice",
    operation_id="get_campaign_notice",
    summary="Read what candidates will read",
    description=(
        "Requires `campaigns.update`. The exact data notice, and the monitoring notice of "
        "each step, for one job."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def get_campaign_notice(
    campaign_id: IdStr,
    context: CanUpdate,
    session: DbSession,
    job_id: SetupJobId = None,
) -> ApiResponse[CampaignNotice]:
    try:
        notice = await service.read_notice(session, context, campaign_id, job_id)
        return success(CampaignMessage.NOTICE_FETCHED, notice)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{campaign_id}/reviewer-options",
    operation_id="list_campaign_reviewer_options",
    summary="List teammates who can rate",
    description=(
        "Requires `campaigns.update`. Active teammates whose role lets them read or review "
        "candidates. Viewers are not listed."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def list_campaign_reviewer_options(
    campaign_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[ReviewerOptions]:
    try:
        items = await service.read_reviewer_options(session, context, campaign_id)
        return success(
            CampaignMessage.REVIEWER_OPTIONS_LISTED, ReviewerOptions(items=items)
        )
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/{campaign_id}/reviewers",
    operation_id="set_campaign_reviewers",
    summary="Choose who can rate candidates",
    description=(
        "Requires `campaigns.update`. Replaces the full list, in every status. Ratings that "
        "were already given are kept."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: "Someone in the list cannot rate candidates",
        }
    ),
)
async def set_campaign_reviewers(
    campaign_id: IdStr, data: ReviewersUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.set_reviewers(
            session, context, campaign_id, data.user_ids
        )
        return success(
            CampaignMessage.SAVED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{campaign_id}/missing",
    operation_id="get_campaign_missing",
    summary="See what blocks publishing",
    description=(
        "Requires `campaigns.update`. Each item names the setup screen that fixes it, and "
        "the job when it is about one. Inactive jobs are not checked."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def get_campaign_missing(
    campaign_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[MissingItems]:
    try:
        missing = await service.read_missing(session, context, campaign_id)
        return success(CampaignMessage.MISSING_LISTED, MissingItems(missing=missing))
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{campaign_id}/publish",
    operation_id="publish_campaign",
    summary="Publish a campaign",
    description=(
        "Requires `campaigns.update`. Creates the public link. Every active job must be "
        "finalised, and candidates must be able to take each of its rounds on Verviq. When something is missing, the answer is 409 and `data.missing` lists "
        "`{step, job_id, text}`."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Something is missing, or the campaign is not a draft",
            422: INVALID,
        }
    ),
)
async def publish_campaign(
    campaign_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.publish_campaign(session, context, campaign_id)
        return success(
            CampaignMessage.PUBLISHED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{campaign_id}/status",
    operation_id="change_campaign_status",
    summary="Pause, resume or close a campaign",
    description=(
        "Requires `campaigns.update`. Resuming sends a message to people with an open step. "
        "A closed campaign cannot open again: copy it."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "Not possible in the current status",
            422: INVALID,
        }
    ),
)
async def change_campaign_status(
    campaign_id: IdStr, data: StatusUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.change_status(
            session, context, campaign_id, data.status
        )
        return success(
            CampaignMessage.STATUS_CHANGED,
            await service.read_campaign(session, context, campaign),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{campaign_id}/copy",
    status_code=status.HTTP_201_CREATED,
    operation_id="copy_campaign",
    summary="Copy a campaign",
    description=(
        "Requires `campaigns.create`. Makes a draft with the same job, skills, rules, steps, "
        "questions and reviewers, and new dates. Candidates and approvals of the setup are "
        "not copied. Approved test questions stay approved."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def copy_campaign(
    campaign_id: IdStr, context: CanCreate, session: DbSession
) -> ApiResponse[CampaignRead]:
    try:
        campaign = await service.copy_campaign(session, context, campaign_id)
        return success(
            CampaignMessage.COPIED,
            await service.read_campaign(session, context, campaign),
            status.HTTP_201_CREATED,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{campaign_id}/qr",
    operation_id="get_campaign_qr",
    summary="Get the QR code",
    description=(
        "Requires `campaigns.update`. The QR code of the public link, as SVG text."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The campaign was never published",
            422: INVALID,
        }
    ),
)
async def get_campaign_qr(
    campaign_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[QrCode]:
    try:
        svg = await service.read_qr(session, context, campaign_id)
        return success(CampaignMessage.QR_FETCHED, QrCode(svg=svg))
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{campaign_id}/progress",
    operation_id="get_campaign_progress",
    summary="Get the progress counts",
    description=(
        "Requires `campaigns.read`, or `candidates.review` for an assigned campaign. Only "
        "counts, never names."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            422: INVALID,
        }
    ),
)
async def get_campaign_progress(
    campaign_id: IdStr, context: CanSee, session: DbSession
) -> ApiResponse[CampaignProgress]:
    try:
        progress = await service.read_progress(session, context, campaign_id)
        return success(CampaignMessage.PROGRESS_FETCHED, progress)
    except Exception as exc:
        raise_api_error(exc)
