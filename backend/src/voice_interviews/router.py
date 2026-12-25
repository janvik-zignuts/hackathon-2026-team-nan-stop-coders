from typing import Annotated

from fastapi import APIRouter, Depends

from src.auth.dependencies import DbSession, require_any_permission
from src.auth.service import AuthContext
from src.candidate_portal.dependencies import CurrentCandidate
from src.exceptions import raise_api_error
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success
from src.voice_interviews import service
from src.voice_interviews.constants import InterviewMessage
from src.voice_interviews.dependencies import require_service_token
from src.voice_interviews.schemas import (
    AnswerUpdate,
    EventCreate,
    InterviewComplete,
    LivePlan,
    PlanItemUpdate,
    QuestionCreate,
    RecordingLink,
    TranscriptRead,
    TurnCreate,
    VoiceSessionRead,
    VoiceSessionRequest,
)

# For the voice agent only. It is outside /api/v1, because the agent sends no Origin header
internal_router = APIRouter(
    prefix="/interviews/{interview_id}",
    tags=["internal"],
    dependencies=[Depends(require_service_token)],
)
candidate_router = APIRouter(prefix="/candidate", tags=["candidate interview"])
team_router = APIRouter(tags=["applications"])

CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]
NOT_LOGGED_IN = "Not logged in, or the session has ended"
NO_ACCESS = "No permission for this action"
NOT_FOUND = "Not found in your organisation, or not assigned to you"
# Registered only when DEBUG is true
dev_router = APIRouter(prefix="/dev", tags=["dev"])

NO_TOKEN = "The internal service token is missing, wrong or not configured"
NO_INTERVIEW = "The interview does not exist"
INVALID = "Validation failed"
ID_IN_USE = "The ID already belongs to another interview"
FOR_AGENT = "Voice agent only, with the internal service token. "


@internal_router.get(
    "/live-plan",
    operation_id="get_live_plan",
    summary="Get the live plan and start the interview",
    description=(
        FOR_AGENT
        + "Checks the plan, then marks the interview `live`. Repeating the call "
        "while it is live returns the plan again and keeps the first start time."
    ),
    responses=error_responses(
        {
            401: NO_TOKEN,
            404: NO_INTERVIEW,
            409: "The plan is missing or not valid (saved as a `plan_invalid` event; the "
            "status does not change), or the interview has already ended",
            422: INVALID,
        }
    ),
)
async def get_live_plan(
    interview_id: IdStr, session: DbSession
) -> ApiResponse[LivePlan]:
    try:
        plan = await service.start_interview(session, interview_id)
        return success(InterviewMessage.PLAN_FETCHED, plan)
    except Exception as exc:
        raise_api_error(exc)


@internal_router.post(
    "/questions",
    operation_id="save_interview_question",
    summary="Save a question that was asked",
    description=(
        FOR_AGENT + "Repeating a `question_id` changes nothing. The round, agent, plan "
        "item and parent question must belong to this interview."
    ),
    responses=error_responses(
        {
            400: "The round, agent, plan item or parent question is not in this interview",
            401: NO_TOKEN,
            404: NO_INTERVIEW,
            409: ID_IN_USE,
            422: INVALID,
        }
    ),
)
async def save_question(
    interview_id: IdStr, data: QuestionCreate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.save_question(session, interview_id, data)
        return success(InterviewMessage.QUESTION_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@internal_router.patch(
    "/questions/{question_id}/answer",
    operation_id="save_interview_answer",
    summary="Save the answer to a question",
    description=(
        FOR_AGENT + "Can be called again with a longer text; the newest `answered_at` "
        "wins, so a late retry of an older text changes nothing."
    ),
    responses=error_responses(
        {
            401: NO_TOKEN,
            404: "The interview does not exist, or the question is not in it",
            422: INVALID,
        }
    ),
)
async def save_answer(
    interview_id: IdStr, question_id: IdStr, data: AnswerUpdate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.save_answer(session, interview_id, question_id, data)
        return success(InterviewMessage.ANSWER_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@internal_router.patch(
    "/plan-items/{plan_item_id}",
    operation_id="update_interview_plan_item",
    summary="Mark a planned question as asked or skipped",
    description=FOR_AGENT + "Plan items exist once the live plan has been read.",
    responses=error_responses(
        {
            401: NO_TOKEN,
            404: "The interview does not exist, or the plan item is not in it",
            422: INVALID,
        }
    ),
)
async def save_plan_item(
    interview_id: IdStr, plan_item_id: IdStr, data: PlanItemUpdate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.save_plan_item(session, interview_id, plan_item_id, data)
        return success(InterviewMessage.PLAN_ITEM_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@internal_router.post(
    "/turns",
    operation_id="save_transcript_turns",
    summary="Save parts of the transcript",
    description=(
        FOR_AGENT + "Takes a list. All turns are saved, or none. Repeating a `turn_id` "
        "changes nothing."
    ),
    responses=error_responses(
        {401: NO_TOKEN, 404: NO_INTERVIEW, 409: ID_IN_USE, 422: INVALID}
    ),
)
async def save_turns(
    interview_id: IdStr, data: list[TurnCreate], session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.save_turns(session, interview_id, data)
        return success(InterviewMessage.TURNS_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@internal_router.post(
    "/events",
    operation_id="save_interview_event",
    summary="Save a guardrail or system event",
    description=FOR_AGENT + "Repeating an `event_id` changes nothing.",
    responses=error_responses(
        {401: NO_TOKEN, 404: NO_INTERVIEW, 409: ID_IN_USE, 422: INVALID}
    ),
)
async def save_event(
    interview_id: IdStr, data: EventCreate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.save_event(session, interview_id, data)
        return success(InterviewMessage.EVENT_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@internal_router.post(
    "/complete",
    operation_id="complete_interview",
    summary="End the interview",
    description=(
        FOR_AGENT
        + "The first result stays: repeating the call changes nothing. Scoring "
        "finds ended interviews by itself."
    ),
    responses=error_responses({401: NO_TOKEN, 404: NO_INTERVIEW, 422: INVALID}),
)
async def complete_interview(
    interview_id: IdStr, data: InterviewComplete, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.complete_interview(session, interview_id, data)
        return success(InterviewMessage.ENDED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/attempts/{attempt_id}/voice-session",
    operation_id="start_candidate_voice_session",
    summary="Speak with the AI interviewers, or join the call again",
    description=(
        "Requires the candidate cookie. Start the interview round first, with "
        "`POST /candidate/steps/{step_id}/attempts`. Returns what the browser needs to "
        "join the call; the token works for 10 minutes and is only needed to join. "
        "Questions that are already answered are not asked again. Calling it again "
        "returns a new token, and never a second agent for a running call. While the "
        "call runs, keep sending the heartbeat, the same as in a typed interview. When it "
        "ends normally, the round is submitted. After a lost call, the candidate can "
        "come back or go on by typing."
    ),
    responses=error_responses(
        {
            401: "No candidate session. Open the personal link again",
            403: "Wrong origin",
            404: "Not an interview of this candidate",
            409: "The interview is finished, its time is over, every question is "
            "answered, it stopped and the company must decide, or this candidate "
            "can only type",
            422: INVALID,
            503: "Voice calls are not available. Offer to type instead",
        }
    ),
)
async def start_candidate_voice_session(
    attempt_id: IdStr, candidate: CurrentCandidate, session: DbSession
) -> ApiResponse[VoiceSessionRead]:
    try:
        voice_session = await service.start_candidate_session(
            session, candidate, attempt_id
        )
        return success(InterviewMessage.VOICE_SESSION_READY, voice_session)
    except Exception as exc:
        raise_api_error(exc)


@dev_router.post(
    "/voice-session",
    operation_id="start_dev_voice_session",
    summary="Start a voice interview for development",
    description=(
        "Development only: exists only when the server runs with `DEBUG=true`, and needs no "
        "login. Without `interview_id` it starts the sample interview in a new room. With "
        "one, calling it again returns a new token for the same room and the same agent. "
        "The token works for 10 minutes, and is only needed to join."
    ),
    responses=error_responses(
        {
            403: "The request did not come from the frontend",
            404: NO_INTERVIEW,
            409: "The interview has already ended",
            422: INVALID,
            503: "LiveKit is not configured or did not accept the request",
        }
    ),
)
async def start_dev_voice_session(
    session: DbSession, data: VoiceSessionRequest | None = None
) -> ApiResponse[VoiceSessionRead]:
    try:
        if data is None or data.interview_id is None:
            voice_session = await service.start_fixture_session()
        else:
            voice_session = await service.start_voice_session(
                session, data.interview_id
            )
        return success(InterviewMessage.VOICE_SESSION_READY, voice_session)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/applications/{application_id}/attempts/{attempt_id}/transcript",
    operation_id="get_interview_transcript",
    summary="Read what was said in the voice interview",
    description=(
        "Requires `candidates.read`, or `candidates.review` for assigned campaigns. "
        "Everything the interviewers and the candidate said, in order. It holds no "
        "scores. `offset_seconds` jumps to the place in the recording. Each opening is "
        "recorded in the history."
    ),
    responses=error_responses({401: NOT_LOGGED_IN, 403: NO_ACCESS, 404: NOT_FOUND}),
)
async def get_interview_transcript(
    application_id: IdStr, attempt_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[TranscriptRead]:
    try:
        transcript = await service.read_transcript(
            session, context, application_id, attempt_id
        )
        return success(InterviewMessage.TRANSCRIPT_FETCHED, transcript)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/applications/{application_id}/attempts/{attempt_id}/calls/{call_id}/recording",
    operation_id="get_interview_recording",
    summary="Get a link to play a call",
    description=(
        "Requires `candidates.read`, or `candidates.review` for assigned campaigns. Only "
        "when `recording.status` is `ready`. The link works for 2 hours, for anyone who "
        "has it, so ask for it when the person presses play. Each opening is recorded."
    ),
    responses=error_responses(
        {
            401: NOT_LOGGED_IN,
            403: NO_ACCESS,
            404: "Not found, or this call has no recording",
            409: "The recording is not ready yet",
            503: "File storage is not available",
        }
    ),
)
async def get_interview_recording(
    application_id: IdStr,
    attempt_id: IdStr,
    call_id: IdStr,
    context: CanReview,
    session: DbSession,
) -> ApiResponse[RecordingLink]:
    try:
        link = await service.create_recording_link(
            session, context, application_id, attempt_id, call_id
        )
        return success(InterviewMessage.RECORDING_READY, link)
    except Exception as exc:
        raise_api_error(exc)
