from fastapi import APIRouter, status

from src.auth.dependencies import DbSession
from src.candidate_portal.dependencies import CurrentCandidate
from src.code_runs import service
from src.code_runs.constants import CodeRunMessage
from src.code_runs.schemas import RunRead, RunRequest
from src.exceptions import raise_api_error
from src.schemas import ApiResponse, IdStr, error_responses, success

router = APIRouter(prefix="/candidate", tags=["code runs"])

NO_SESSION = "No candidate session, or it has ended. Open the personal link again"
WRONG_ORIGIN = "Wrong origin"
NOT_FOUND = "Not found for this candidate"


@router.post(
    "/attempts/{attempt_id}/run",
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="run_code",
    summary="Run the code of a work task",
    description=(
        "Requires the candidate session. Runs the code of one `problem` with its "
        "examples, or with `custom_input`, in a closed sandbox without internet. Then load "
        "`GET /candidate/attempts/{attempt_id}/runs/{run_id}` every second. It does not "
        "save the code: use `PUT /candidate/attempts/{attempt_id}/work-task` for that. One run "
        "at a time, and 200 for one task. The hidden tests run after submitting. Code in "
        "an online test is never run."
    ),
    responses=error_responses(
        {
            401: NO_SESSION,
            403: WRONG_ORIGIN,
            404: NOT_FOUND,
            409: "Not a work task, already submitted, the time is over, the last run is not "
            "finished, or all runs are used",
            422: "Validation failed, the task does not ask for code or does not have the "
            "problem or the language, or it has no examples and `custom_input` is null",
            503: "Code cannot be run right now. Show the message",
        }
    ),
)
async def run_code(
    attempt_id: IdStr, body: RunRequest, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[RunRead]:
    try:
        run = await service.start_run(session, candidate, attempt_id, body)
        return success(CodeRunMessage.STARTED, run, status.HTTP_202_ACCEPTED)
    except Exception as exc:
        raise_api_error(exc)


@router.get(
    "/attempts/{attempt_id}/runs/{run_id}",
    operation_id="get_code_run",
    summary="Load the result of a run",
    description="Requires the candidate session. Load it until `status` is not "
    "`running`.",
    responses=error_responses(
        {401: NO_SESSION, 404: NOT_FOUND, 422: "Validation failed"}
    ),
)
async def get_code_run(
    attempt_id: IdStr, run_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[RunRead]:
    try:
        run = await service.read_run(session, candidate, attempt_id, run_id)
        return success(CodeRunMessage.FETCHED, run)
    except Exception as exc:
        raise_api_error(exc)
