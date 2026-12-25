from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status

from src.auth.dependencies import DbSession, require_any_permission
from src.auth.service import AuthContext
from src.candidate_portal.dependencies import CurrentCandidate
from src.exceptions import raise_api_error
from src.files.constants import MAX_FILE_SIZE
from src.files.schemas import FileLink
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success
from src.work_tasks import service
from src.work_tasks.constants import WorkTaskMessage
from src.work_tasks.schemas import WorkFileRead, WorkSave, WorkSaved, WorkTaskRead

router = APIRouter(tags=["work tasks"])

CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]

NO_SESSION = "No candidate session, or it has ended. Open the personal link again"
WRONG_ORIGIN = "Wrong origin"
NOT_FOUND = "Not found for this candidate"
NOT_RUNNING = "Not a work task, already submitted, or the time is over"
STORAGE_DOWN = "File storage is not set up or not available"


@router.get(
    "/candidate/attempts/{attempt_id}/work-task",
    operation_id="get_work_task",
    summary="Open a work task",
    description=(
        "Requires the candidate session. Start it first with "
        "`POST /candidate/steps/{step_id}/attempts`. The brief, what can be handed in, "
        "and what is saved so far. Submit with "
        "`POST /candidate/attempts/{attempt_id}/submit`."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            404: NOT_FOUND,
            409: "Not a work task",
            422: "Validation failed",
        }
    ),
)
async def get_work_task(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[WorkTaskRead]:
    try:
        task = await service.read_work_task(session, candidate, attempt_id)
        return success(WorkTaskMessage.FETCHED, task)
    except Exception as exc:
        raise_api_error(exc)


@router.put(
    "/candidate/attempts/{attempt_id}/work-task",
    operation_id="save_work_task",
    summary="Save text, link and code",
    description=(
        "Requires the candidate session. Send everything that is written, because it "
        "replaces what was saved. Save every few seconds while typing. Files have their "
        "own API and are not changed here. The files of a project do belong here."
        " It does not run the code: use `POST /candidate/attempts/{attempt_id}/run`."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: NOT_RUNNING,
            422: "Validation failed, or this task does not accept it",
        }
    ),
)
async def save_work_task(
    attempt_id: IdStr, body: WorkSave, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[WorkSaved]:
    try:
        saved_at = await service.save_work(session, candidate, attempt_id, body)
        return success(WorkTaskMessage.SAVED, WorkSaved(saved_at=saved_at))
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/candidate/attempts/{attempt_id}/attachments/{file_id}/link",
    operation_id="get_task_attachment_link",
    summary="Get a download link for a file of the task",
    description=(
        "Requires the candidate session. For the files in `attachments`, until the task "
        "is submitted. The link works for 5 minutes, for anyone who has it."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            404: NOT_FOUND,
            409: NOT_RUNNING,
            422: "Validation failed",
            503: STORAGE_DOWN,
        }
    ),
)
async def get_task_attachment_link(
    attempt_id: IdStr, file_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[FileLink]:
    try:
        link = await service.create_attachment_link(
            session, candidate, attempt_id, file_id
        )
        return success(WorkTaskMessage.LINK_CREATED, link)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/candidate/attempts/{attempt_id}/work-files",
    status_code=status.HTTP_201_CREATED,
    operation_id="add_work_file",
    summary="Add a file to a work task",
    description=(
        "Requires the candidate session. Send `multipart/form-data`. Up to 5 files of "
        "10 MB each, and only the types in `accepted_extensions`."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: f"{NOT_RUNNING}, or there are already 5 files",
            413: "The file is larger than 10 MB",
            415: "This type of file is not accepted",
            422: "Validation failed, or this task does not accept files",
            503: STORAGE_DOWN,
        }
    ),
)
async def add_work_file(
    attempt_id: IdStr,
    candidate: CurrentCandidate,
    session: DbSession,
    file: Annotated[UploadFile, File(description="Up to 10 MB")],
) -> ApiResponse[WorkFileRead]:
    try:
        saved = await service.add_file(
            session,
            candidate,
            attempt_id,
            filename=file.filename or "",
            # One byte more than the limit is enough to see that it is too large
            content=await file.read(MAX_FILE_SIZE + 1),
        )
        return success(WorkTaskMessage.FILE_ADDED, saved, status.HTTP_201_CREATED)
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/candidate/attempts/{attempt_id}/work-files/{file_id}",
    operation_id="remove_work_file",
    summary="Remove a file from a work task",
    description="Requires the candidate session. Only before submitting.",
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: NOT_RUNNING,
            422: "Validation failed",
        }
    ),
)
async def remove_work_file(
    attempt_id: IdStr, file_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.remove_file(session, candidate, attempt_id, file_id)
        return success(WorkTaskMessage.FILE_REMOVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/applications/{application_id}/work-files/{file_id}/link",
    operation_id="get_work_file_link",
    summary="Get a download link for a handed-in file",
    description=(
        "Requires `candidates.read` or `candidates.review`. With only "
        "`candidates.review`, works for candidates of assigned campaigns. The link "
        "works for 5 minutes, for anyone who has it."
    ),
    responses=error_responses(
        {
            401: "Not logged in, or the session has ended",
            403: "No permission",
            404: "Not found in your organisation, or not assigned to you",
            422: "Validation failed",
            503: STORAGE_DOWN,
        }
    ),
)
async def get_work_file_link(
    application_id: IdStr, file_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[FileLink]:
    try:
        link = await service.create_file_link(session, context, application_id, file_id)
        return success(WorkTaskMessage.LINK_CREATED, link)
    except Exception as exc:
        raise_api_error(exc)
