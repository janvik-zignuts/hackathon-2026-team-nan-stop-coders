from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile, status

from src.auth.dependencies import DbSession, require_permission
from src.auth.service import AuthContext
from src.candidates.constants import CandidateType, Stage
from src.direct_candidates import service
from src.direct_candidates.constants import (
    MAX_READINGS_AT_ONCE,
    SEARCH_MAX_LENGTH,
    DirectMessage,
    ListSort,
)
from src.direct_candidates.schemas import (
    BulkCreate,
    BulkResult,
    CandidateAdded,
    CandidateCreate,
    CandidateListItem,
    CandidateRead,
    CandidateUpdate,
    ImportCheck,
    ImportRequest,
    ImportResult,
    InterviewFromTemplate,
    ReadingList,
    ReadingPreview,
    ReadingQueued,
    ReadingRead,
)
from src.exceptions import raise_api_error
from src.pagination import PaginatedData, PaginationParams, pagination_params
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(tags=["direct candidates"])

CanRead = Annotated[AuthContext, Depends(require_permission("candidates.read"))]
CanCreate = Annotated[AuthContext, Depends(require_permission("candidates.create"))]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]
Page = Annotated[PaginationParams, Depends(pagination_params)]

NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_PERMISSION = "No permission for this action"
INVALID = "Validation failed. `data.errors` lists each `field` and `error`"
NOT_FOUND = "Not found in your organisation"
IN_PROGRESS = (
    "The person already has an application in progress: `message` says for which "
    "job, and `data.application_id` is that application"
)
NO_MESSAGE = " Nothing is sent to the person: invite them later from the profile."


@router.post(
    "/resume-readings",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="start_resume_reading",
    summary="Upload a resume and read it",
    description=(
        "Requires `candidates.create`. Send `multipart/form-data` with one `file`: PDF or "
        "DOCX, up to 10 MB. The file is saved and read in the background, and nobody is "
        "added yet. Poll `GET /resume-readings/{reading_id}` until `status` is no longer "
        "`waiting`, then fill the form with `fields`. Send several requests for several "
        "resumes."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            413: "Larger than 10 MB",
            415: "Not a PDF or DOCX file",
            422: INVALID,
        }
    ),
)
async def start_resume_reading(
    context: CanCreate,
    session: DbSession,
    file: Annotated[UploadFile, File(description="PDF or DOCX, up to 10 MB")],
) -> ApiResponse[ReadingQueued]:
    try:
        queued = await service.start_reading(session, context, file)
        return success(DirectMessage.READING_STARTED, queued, status.HTTP_202_ACCEPTED)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/resume-readings",
    operation_id="list_resume_readings",
    summary="Get several resume readings at once",
    description=(
        "Requires `candidates.create`. For a screen with many resumes: repeat `ids`, "
        "such as `?ids=…&ids=…`, up to 50. Poll while any is `waiting`. IDs that are "
        "not found are left out."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_resume_readings(
    context: CanCreate,
    session: DbSession,
    ids: Annotated[
        list[IdStr],
        Query(
            min_length=1,
            max_length=MAX_READINGS_AT_ONCE,
            description="`reading_id` of each resume",
        ),
    ],
) -> ApiResponse[ReadingList]:
    try:
        readings = await service.list_readings(session, context, ids)
        return success(DirectMessage.READINGS_FETCHED, readings)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/resume-readings/{reading_id}/preview",
    operation_id="preview_resume_reading",
    summary="Show a resume before the person is added",
    description=(
        "Requires `candidates.create`. A PDF comes as a link that opens in the browser, "
        "for an iframe; it works for 5 minutes, so ask again when it ends. A DOCX "
        "cannot be shown by the browser, so its text comes instead. Each preview is "
        "recorded in the history."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def preview_resume_reading(
    reading_id: IdStr, context: CanCreate, session: DbSession
) -> ApiResponse[ReadingPreview]:
    try:
        preview = await service.preview_reading(session, context, reading_id)
        return success(DirectMessage.PREVIEW_READY, preview)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/resume-readings/{reading_id}",
    operation_id="get_resume_reading",
    summary="Get what was read from a resume",
    description="Requires `candidates.create`.",
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_resume_reading(
    reading_id: IdStr, context: CanCreate, session: DbSession
) -> ApiResponse[ReadingRead]:
    try:
        reading = await service.get_reading(session, context, reading_id)
        return success(DirectMessage.READING_FETCHED, reading)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_direct_candidate",
    summary="Add one person to a job without a campaign",
    description=(
        "Requires `candidates.create`. Needs a resume (`resume_reading_id`) or a "
        "LinkedIn or portfolio link, at least one skill and `consent: true`. A person "
        "has one application in progress in the organisation, from any channel. "
        "`interview` schedules the voice interview in the same step and also requires "
        "`candidates.update`. `send_email` sends one email: that they were added or, "
        "with `interview`, when and where the interview is. Without both, nothing is "
        "sent. When the interview is refused, the person is not added either."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: "The resume reading was not found",
            409: f"{IN_PROGRESS}; or the resume is still being read, or already used; "
            "or the interview is not possible: `data.reason` as in "
            "`POST /applications/{id}/voice-invitation`",
            422: f"{INVALID}. Also when the job is missing or closed",
        }
    ),
)
async def add_direct_candidate(
    data: CandidateCreate, context: CanCreate, session: DbSession
) -> ApiResponse[CandidateAdded]:
    try:
        candidate = await service.add_candidate(session, context, data)
        return success(DirectMessage.ADDED, candidate, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates/bulk",
    operation_id="add_direct_candidates",
    summary="Add several people to one job",
    description=(
        "Requires `candidates.create`. For several resumes read for one job. Each item "
        "has the same rules as adding one person. The answer is 200 even if some were "
        "not added: check `added` and `problem` of each item." + NO_MESSAGE
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            422: f"{INVALID}. Also when the job is missing or closed",
        }
    ),
)
async def add_direct_candidates(
    data: BulkCreate, context: CanCreate, session: DbSession
) -> ApiResponse[BulkResult]:
    try:
        result = await service.add_bulk(session, context, data)
        return success(DirectMessage.BULK_DONE, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates/imports/check",
    operation_id="check_candidate_import",
    summary="Check a list before adding it",
    description=(
        "Requires `candidates.create`. Read the CSV or Excel file in the browser, and "
        "send its rows as text. Each row names its job by title. Saves nothing. "
        "Problems: `Needs name`, `Needs email`, `Needs job`, `Job not found`, `Job is "
        "closed`, `Already added` (in progress anywhere in the organisation), `Same "
        "email twice`, and `Could not read ...`."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def check_candidate_import(
    data: ImportRequest, context: CanCreate, session: DbSession
) -> ApiResponse[ImportCheck]:
    try:
        result = await service.check_import(session, context, data)
        return success(DirectMessage.ROWS_CHECKED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates/imports/confirm",
    operation_id="confirm_candidate_import",
    summary="Add the ready rows of a list",
    description=(
        "Requires `candidates.create`. Send the same rows as to the check. The rows are "
        "checked again, and only the ready ones are added; `skipped_rows` says why the "
        "others were not." + NO_MESSAGE
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def confirm_candidate_import(
    data: ImportRequest, context: CanCreate, session: DbSession
) -> ApiResponse[ImportResult]:
    try:
        result = await service.confirm_import(session, context, data)
        return success(DirectMessage.IMPORTED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/candidates",
    operation_id="list_all_candidates",
    summary="List candidates of every job and channel",
    description=(
        "Requires `candidates.read`. People added directly and through campaigns. By "
        "default only those in progress; `include_closed` adds selected, rejected and "
        "withdrawn ones."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_PERMISSION, 422: INVALID}),
)
async def list_all_candidates(
    context: CanRead,
    session: DbSession,
    page: Page,
    search: Annotated[
        str | None,
        Query(max_length=SEARCH_MAX_LENGTH, description="Part of the name or email"),
    ] = None,
    job_id: Annotated[IdStr | None, Query(description="Only this job")] = None,
    campaign_id: Annotated[
        IdStr | None, Query(description="Only this campaign")
    ] = None,
    type: Annotated[
        CandidateType | None,
        Query(description="`NORMAL`: added directly. `CAMPAIGN`: through a campaign"),
    ] = None,
    stage: Annotated[Stage | None, Query(description="Only this stage")] = None,
    include_closed: Annotated[
        bool, Query(description="Also selected, rejected and withdrawn")
    ] = False,
    sort: Annotated[
        ListSort, Query(description="`newest` or `name`")
    ] = ListSort.NEWEST,
) -> ApiResponse[PaginatedData[CandidateListItem]]:
    try:
        items, total = await service.list_candidates(
            session,
            context,
            page=page,
            search=search,
            job_id=job_id,
            campaign_id=campaign_id,
            candidate_type=type,
            stage=stage,
            include_closed=include_closed,
            sort=sort,
        )
        return success(
            DirectMessage.LISTED,
            PaginatedData(
                items=items, total=total, page=page.page, page_size=page.page_size
            ),
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/candidates/{application_id}",
    operation_id="get_candidate_profile",
    summary="Get a candidate's profile",
    description=(
        "Requires `candidates.read`. `application_id` comes from the list. For people "
        "from a campaign the extra details are empty. The resume and its match are at "
        "`GET /applications/{application_id}/resume` and `.../resume/link`."
    ),
    responses=error_responses(
        {401: NOT_LOGGED_IN, 403: NO_PERMISSION, 404: NOT_FOUND, 422: INVALID}
    ),
)
async def get_candidate_profile(
    application_id: IdStr, context: CanRead, session: DbSession
) -> ApiResponse[CandidateRead]:
    try:
        candidate = await service.get_candidate(session, context, application_id)
        return success(DirectMessage.FETCHED, candidate)
    except Exception as exc:
        raise_api_error(exc)


@router.patch(
    "/candidates/{application_id}",
    operation_id="update_direct_candidate",
    summary="Change a candidate added without a campaign",
    description=(
        "Requires `candidates.update`. Send only what changed. The job can change only "
        "before any test or interview, and the resume is then matched again. A new "
        "email means the invite must be sent again."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: NOT_FOUND,
            409: "The person came through a campaign, the job can no longer change, "
            "or another candidate has the email",
            422: f"{INVALID}. Also when the new job is missing or closed",
        }
    ),
)
async def update_direct_candidate(
    application_id: IdStr, data: CandidateUpdate, context: CanUpdate, session: DbSession
) -> ApiResponse[CandidateRead]:
    try:
        candidate = await service.update_candidate(
            session, context, application_id, data
        )
        return success(DirectMessage.UPDATED, candidate)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidates/{application_id}/interview",
    operation_id="prepare_direct_interview",
    summary="Give a direct candidate an AI interview",
    description=(
        "Requires `candidates.update`. For someone added without a campaign. Copies the "
        "AI interview of a template with its questions and skills, and approves it in "
        "your name, so show the questions first (`GET /templates/{template_id}`). People "
        "of the same job and template get the same questions. Nothing is sent yet: next, "
        "offer a time with `POST /applications/{application_id}/decisions` and "
        "`move_forward`. It cannot be changed afterwards."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_PERMISSION,
            404: "The candidate or the template was not found in your organisation",
            409: "Came through a campaign, is already decided, or already has one",
            422: "The template has no AI interview with questions",
        }
    ),
)
async def prepare_direct_interview(
    application_id: IdStr,
    data: InterviewFromTemplate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[CandidateRead]:
    try:
        candidate = await service.prepare_interview(
            session, context, application_id, data.template_id
        )
        return success(DirectMessage.INTERVIEW_PREPARED, candidate)
    except Exception as exc:
        raise_api_error(exc)
