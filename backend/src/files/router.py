from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status

from src.auth.dependencies import ActiveUser, DbSession
from src.exceptions import raise_api_error
from src.files import service
from src.files.constants import MAX_FILE_SIZE, FileKind, FileMessage
from src.files.schemas import FileLink, FileRead
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(prefix="/files", tags=["files"])

NOT_LOGGED_IN = "Not logged in, or the session has ended"
STORAGE_DOWN = "File storage is not set up or not available"


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    operation_id="upload_file",
    summary="Upload a file",
    description=(
        "Send `multipart/form-data`. Requires `campaigns.create` or `campaigns.update` "
        "for a `job_description` or a `task_file`, and `candidates.create` or `candidates.update` for a "
        "`resume`. A `submission` is refused here: candidates hand it in themselves. "
        "Only PDF and DOCX, up to 10 MB. A `task_file` can also be XLSX, CSV, PNG, JPG or "
        "WEBP. Put its `id` in `content.attachments` of a work task. The file is stored privately. Use "
        "the returned `id` in other APIs."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission for this kind of file, or wrong origin",
            413: "The file is larger than 10 MB",
            415: "Not a type that this kind accepts, or the content does not fit the name",
            422: "Validation failed",
            503: STORAGE_DOWN,
        }
    ),
)
async def upload_file(
    context: ActiveUser,
    session: DbSession,
    kind: Annotated[FileKind, Form(description="What the file is")],
    file: Annotated[UploadFile, File(description="Up to 10 MB")],
) -> ApiResponse[FileRead]:
    try:
        saved = await service.upload_file(
            session,
            context,
            kind=kind,
            filename=file.filename or "",
            # One byte more than the limit is enough to see that it is too large
            content=await file.read(MAX_FILE_SIZE + 1),
        )
        return success(
            FileMessage.UPLOADED,
            FileRead.model_validate(saved),
            status.HTTP_201_CREATED,
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/{file_id}/link",
    operation_id="get_file_link",
    summary="Get a download link",
    description=(
        "Requires `campaigns.read` for a `job_description` or a `task_file`, and `candidates.read` for a "
        "`resume` or a `submission`. The link works for 5 minutes, for anyone who has it. Ask for a new "
        "one each time."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: "No permission for this kind of file",
            404: "Not found in your organisation",
            422: "Validation failed",
            503: STORAGE_DOWN,
        }
    ),
)
async def get_file_link(
    file_id: IdStr, context: ActiveUser, session: DbSession
) -> ApiResponse[FileLink]:
    try:
        link = await service.create_link(session, context, file_id)
        return success(FileMessage.LINK_CREATED, link)
    except Exception as exc:
        raise_api_error(exc)
