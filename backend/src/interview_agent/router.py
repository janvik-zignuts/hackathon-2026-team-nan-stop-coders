from fastapi import APIRouter, Depends

from src.auth.dependencies import DbSession
from src.exceptions import raise_api_error
from src.interview_agent import service
from src.interview_agent.constants import AgentMessage
from src.interview_agent.dependencies import require_service_token
from src.interview_agent.schemas import RecordingState, RecordResult
from src.schemas import ApiResponse, IdStr, error_responses, success
from voice_agent import contract as live_contract

router = APIRouter(
    prefix="/internal/interviews",
    tags=["internal: voice agent"],
    dependencies=[Depends(require_service_token)],
)

ERRORS = {
    401: "The service token is missing or wrong",
    404: "Unknown interview",
    422: "Breaks the live contract",
}
INTERNAL = "Only for the voice agent, with the service token. Never for the frontend. "


@router.post(
    "/{interview_id}/claim",
    operation_id="claim_interview",
    summary="Take over an interview",
    description=(
        INTERNAL + "Returns the plan and the last saved state. Each claim raises "
        "`epoch`; only the newest epoch may change the state. On 409, `data.reason` is "
        "`ended` or `taken`."
    ),
    responses=error_responses({**ERRORS, 409: "It ended, or another agent runs it"}),
)
async def claim_interview(
    interview_id: IdStr, data: live_contract.ClaimRequest, session: DbSession
) -> ApiResponse[live_contract.ClaimResult]:
    try:
        result = await service.claim(session, interview_id, data)
        return success(AgentMessage.CLAIMED, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{interview_id}/heartbeat",
    operation_id="send_interview_heartbeat",
    summary="Keep the interview",
    description=INTERNAL + "When `is_owner` is false, the agent must stop at once.",
    responses=error_responses(ERRORS),
)
async def send_interview_heartbeat(
    interview_id: IdStr, data: live_contract.Heartbeat, session: DbSession
) -> ApiResponse[live_contract.HeartbeatResult]:
    try:
        result = await service.note_heartbeat(session, interview_id, data)
        return success(AgentMessage.ALIVE, result)
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{interview_id}/records",
    operation_id="save_interview_records",
    summary="Save what happened",
    description=(
        INTERNAL + "Up to 50 records in their order. The agent makes every ID, so "
        "sending a batch again is safe. Each record has its own outcome: `saved`, "
        "`retry`, `refused` or `stale`."
    ),
    responses=error_responses(ERRORS),
)
async def save_interview_records(
    interview_id: IdStr, data: live_contract.RecordBatch, session: DbSession
) -> ApiResponse[RecordResult]:
    try:
        outcomes = await service.save_records(session, interview_id, data)
        return success(AgentMessage.SAVED, RecordResult(outcomes=outcomes))
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{interview_id}/recording",
    operation_id="start_interview_recording",
    summary="Start the recording",
    description=(
        INTERNAL + "Call it when the candidate is in the room. When it cannot start "
        "and nothing was recorded before, the interview stops: the next heartbeat says "
        "`is_owner` false, and the candidate can join again. Calling it again starts a new part only when the earlier one "
        "broke off."
    ),
    responses=error_responses(ERRORS),
)
async def start_interview_recording(
    interview_id: IdStr, session: DbSession
) -> ApiResponse[RecordingState]:
    try:
        state = await service.start_recording(session, interview_id)
        return success(AgentMessage.RECORDING, RecordingState(recording=state))
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "/{interview_id}/microphone",
    operation_id="move_interview_microphone",
    summary="Choose the next microphone of an in-person interview",
    description=(
        INTERNAL + "When the current microphone has been gone for 10 seconds, or when "
        "nobody speaks and the team asked for another one. LiveKit then lets only that "
        "computer speak. `role` is null when no microphone is left."
    ),
    responses=error_responses(
        {**ERRORS, 503: "LiveKit is not available. Asking again is safe"}
    ),
)
async def move_interview_microphone(
    interview_id: IdStr, data: live_contract.MicrophoneRequest, session: DbSession
) -> ApiResponse[live_contract.MicrophoneResult]:
    try:
        result = await service.move_microphone(session, interview_id, data)
        return success(AgentMessage.MICROPHONE, result)
    except Exception as exc:
        raise_api_error(exc)
