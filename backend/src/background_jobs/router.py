from fastapi import APIRouter

from src.auth.dependencies import ActiveUser, DbSession
from src.background_jobs import service
from src.background_jobs.constants import JobMessage
from src.background_jobs.schemas import JobRead
from src.exceptions import raise_api_error
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(prefix="/background-jobs", tags=["background jobs"])


@router.get(
    "/{job_id}",
    operation_id="get_background_job",
    summary="Get the status of a background job",
    description=(
        "For any active member of the organisation that started it. Shows only the "
        "progress; read the result from the module's own API. Ask again every few "
        "seconds until the status is `done` or `failed`."
    ),
    responses=error_responses(
        {
            401: "Not logged in, or the session has ended",
            403: "The account or organisation is not active, or a platform admin asked",
            404: "Not found in your organisation",
            422: "Validation failed",
        }
    ),
)
async def get_background_job(
    job_id: IdStr, context: ActiveUser, session: DbSession
) -> ApiResponse[JobRead]:
    try:
        job = await service.get_job(session, context, job_id)
        return success(JobMessage.FETCHED, JobRead.model_validate(job))
    except Exception as exc:
        raise_api_error(exc)
