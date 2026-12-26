from typing import Annotated

from fastapi import APIRouter, Depends, Response

from src.auth.dependencies import (
    DbSession,
    PlatformAdmin,
    require_any_permission,
    require_permission,
)
from src.auth.service import AuthContext
from src.candidate_portal.dependencies import CurrentCandidate, limit_requests
from src.exceptions import raise_api_error
from src.proctoring.schemas import ScanCheck
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success
from src.voice_interviews import service
from src.voice_interviews.constants import (
    OPEN_LIMIT,
    SESSION_LIMIT,
    ExportFormat,
    VoiceMessage,
)
from src.voice_interviews.dependencies import CurrentVoiceCandidate
from src.voice_interviews.schemas import (
    BrowserEvents,
    ConsentCreate,
    ErrorList,
    EvaluationResult,
    EventList,
    EventRead,
    EventReview,
    InterviewInfo,
    InvitationCreate,
    InvitationCreated,
    InvitationEmailResult,
    InvitationLinkResult,
    InvitationOpen,
    InvitationResult,
    JoinDetails,
    SessionList,
    SessionState,
    TranscriptExport,
    TranscriptRead,
)
from src.voice_interviews.utils import set_interview_cookie

public_router = APIRouter(prefix="/public", tags=["voice interview"])
candidate_router = APIRouter(
    prefix="/candidate/voice-interview", tags=["voice interview"]
)
team_router = APIRouter(tags=["voice interview results"])
platform_router = APIRouter(prefix="/platform", tags=["voice interview errors"])

CanReview = Annotated[
    AuthContext, Depends(require_any_permission("candidates.read", "candidates.review"))
]
CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]

NO_CANDIDATE = "No candidate session, or the invitation was withdrawn"
WRONG_ORIGIN = "The request did not come from the frontend"
CANDIDATE_ONLY = "Requires the candidate cookie. "
REVIEW_ONLY = (
    "Requires `candidates.read`, or `candidates.review` for assigned campaigns. "
)
TEAM_ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "No permission",
    404: "Not found in your organisation, or not assigned to you",
    422: "Validation failed",
}
CANDIDATE_ERRORS = {401: NO_CANDIDATE, 403: WRONG_ORIGIN, 422: "Validation failed"}


# The candidate


@public_router.post(
    "/interview-invitations/open",
    operation_id="open_interview_invitation",
    summary="Open an interview with a link or a code",
    description=(
        "Public: the token or the code is the only credential. Sets the interview "
        "cookie for 7 days. For people who have the link of their invitation; the "
        "personal page uses `POST /candidate/voice-interview/open`. When it is refused, "
        "`data.reason` is `not_found`, `revoked`, `expired` or `in_person`: that "
        "interview takes place at the company, and its code is only for the team."
    ),
    dependencies=[Depends(limit_requests(OPEN_LIMIT))],
    responses=error_responses(
        {
            401: "The person or the company is no longer active",
            403: WRONG_ORIGIN,
            404: "Unknown, withdrawn or expired invitation, or one in person",
            422: "Validation failed",
            429: "Too many tries from this network in the last hour",
        }
    ),
)
async def open_interview_invitation(
    data: InvitationOpen, session: DbSession, response: Response
) -> ApiResponse[EmptyData]:
    try:
        invitation_id = await service.open_invitation(
            session,
            token=data.token.get_secret_value() if data.token else None,
            code=data.code.get_secret_value() if data.code else None,
        )
        set_interview_cookie(response, invitation_id)
        return success(VoiceMessage.OPENED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/open",
    operation_id="open_own_voice_interview",
    summary="Start the voice interview from the personal page",
    description=(
        "Requires the candidate session of the personal page, not the interview "
        "cookie. Finds the open interview round of this person and sets the interview "
        "cookie for 7 days, so no link or code is needed. Call it when `next_step` has "
        "`interview_mode` = `voice`, then show the interview page. It starts nothing "
        "and uses no credit. Safe to repeat, also to go on with a started interview."
    ),
    dependencies=[Depends(limit_requests(SESSION_LIMIT))],
    responses=error_responses(
        {
            401: "No candidate session",
            403: WRONG_ORIGIN,
            404: "The time has passed or the interview was withdrawn. `data.reason` is "
            "`expired` or `revoked`",
            409: "Not possible now. `data.reason` is `text_only`, `not_open`, "
            "`not_ready`, `stopped`, `finished` or `topic_not_found`",
            429: "Too many requests from this network in the last hour",
        }
    ),
)
async def open_own_voice_interview(
    candidate: CurrentCandidate, session: DbSession, response: Response
) -> ApiResponse[EmptyData]:
    try:
        invitation_id = await service.open_from_portal(session, candidate)
        set_interview_cookie(response, invitation_id)
        return success(VoiceMessage.OPENED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.get(
    "",
    operation_id="get_voice_interview",
    summary="Everything to show before the interview",
    description=(
        CANDIDATE_ONLY + "Times, interviewers, notices and what will really be "
        "recorded. Use `server_now` for every countdown, not the clock of the computer."
    ),
    responses=error_responses({401: NO_CANDIDATE}),
)
async def get_voice_interview(
    candidate: CurrentVoiceCandidate, session: DbSession
) -> ApiResponse[InterviewInfo]:
    try:
        return success(VoiceMessage.FETCHED, await service.get_info(session, candidate))
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/consent",
    operation_id="accept_voice_interview_consent",
    summary="Agree to the AI interview and its required recording",
    description=(
        CANDIDATE_ONLY + "Nothing starts and nothing is recorded before this. "
        "Camera and voice are always recorded, so without this there is no interview. It "
        "also accepts the data notice and the monitoring notice that `consent` showed. "
        "Accepting twice changes nothing."
    ),
    responses=error_responses(
        {**CANDIDATE_ERRORS, 409: "A notice has a newer version"}
    ),
)
async def accept_voice_interview_consent(
    data: ConsentCreate, candidate: CurrentVoiceCandidate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.accept_consent(session, candidate, data)
        return success(VoiceMessage.CONSENT_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/session",
    operation_id="join_voice_interview",
    summary="Join the interview, or join again",
    description=(
        CANDIDATE_ONLY + "Starts the interview on the first call and uses one "
        "interview credit. Later calls return the same room, so use it again after a "
        "lost connection or a reload. The token is short-lived and only opens this "
        "room. On 409, `data.reason` is `consent_needed`, `too_early`, `not_open`, "
        "`finished`, `stopped`, `text_only`, `started_in_writing`, `in_person` or a "
        "reason of the campaign step. On 503, `data.reason` can be "
        "`recording_unavailable`: the interview cannot be recorded now, so it does not "
        "start and uses no credit. When the recording fails after joining, the call ends "
        "and `GET .../session` shows `end_reason` = `recording_failed`: let them join "
        "again."
    ),
    dependencies=[Depends(limit_requests(SESSION_LIMIT))],
    responses=error_responses(
        {
            **CANDIDATE_ERRORS,
            409: "The interview cannot start now. See `data.reason`",
            429: "Too many requests from this network in the last hour",
            503: "The voice service or its recording is not available. Try again",
        }
    ),
)
async def join_voice_interview(
    candidate: CurrentVoiceCandidate, session: DbSession
) -> ApiResponse[JoinDetails]:
    try:
        return success(VoiceMessage.READY, await service.join(session, candidate))
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/scan/check",
    operation_id="check_voice_interview_scan",
    summary="Check whether the interviewer is on the way",
    description=(
        CANDIDATE_ONLY + "Call it every 5 seconds while joining returned `scan`, until "
        "`is_interviewer_sent` is true. It also sends the interviewer when the scan "
        "takes too long, so do not join again for that."
    ),
    responses=error_responses({**CANDIDATE_ERRORS, 404: "No interview is going on"}),
)
async def check_voice_interview_scan(
    candidate: CurrentVoiceCandidate, session: DbSession
) -> ApiResponse[ScanCheck]:
    try:
        check = await service.check_scan(session, candidate)
        return success(VoiceMessage.SCAN_CHECKED, check)
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.get(
    "/session",
    operation_id="get_voice_interview_session",
    summary="Restore the interview after a reload",
    description=(
        CANDIDATE_ONLY + "Questions so far, the chat and whether the answers are "
        "handed in. It never contains marks, expected points or an assessment."
    ),
    responses=error_responses({401: NO_CANDIDATE}),
)
async def get_voice_interview_session(
    candidate: CurrentVoiceCandidate, session: DbSession
) -> ApiResponse[SessionState]:
    try:
        state = await service.read_state(session, candidate)
        return success(VoiceMessage.FETCHED, state)
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/events",
    operation_id="add_voice_interview_events",
    summary="Save what the page noticed",
    description=(
        CANDIDATE_ONLY + "Leaving the page, lost connections and devices. Each event "
        "has an ID from the page, so a repeated send adds nothing. Events never change "
        "a mark; a person looks at them. Ignored when no interview is running."
    ),
    responses=error_responses(CANDIDATE_ERRORS),
)
async def add_voice_interview_events(
    data: BrowserEvents, candidate: CurrentVoiceCandidate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.save_browser_events(session, candidate, data)
        return success(VoiceMessage.EVENTS_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@candidate_router.post(
    "/end",
    operation_id="end_voice_interview",
    summary="Leave the interview for good",
    description=(
        CANDIDATE_ONLY + "Hands in the answers so far. During a call, send "
        "`candidate.end_requested` in the room first, so the interviewers can save the "
        "last answer; use this when that gets no reaction. Safe to repeat."
    ),
    responses=error_responses({**CANDIDATE_ERRORS, 404: "No interview was started"}),
)
async def end_voice_interview(
    candidate: CurrentVoiceCandidate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.end_by_candidate(session, candidate)
        return success(VoiceMessage.ENDED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


# The hiring team


@team_router.post(
    "/applications/{application_id}/voice-invitation",
    operation_id="create_voice_invitation",
    summary="Change the voice interview of a candidate",
    description=(
        "Requires `candidates.update`. Only to change the extra questions, the camera "
        "checks or the place of one person in an interview round, or the topic and the "
        "camera checks of one person in a group discussion round: "
        "the invitation itself is made when the interview time is set, and the candidate "
        "starts from the personal page. It is also needed once when the round leaves "
        "the topic of the discussion to a choice for each person. Everything that is "
        "left out goes back to what the round says, and an earlier link stops working. "
        "The time and the minutes of the round are used, and it is always recorded. "
        "Returns the link and the code; `GET .../voice-invitation/link` returns them "
        "again. `send_email` emails the candidate now. For `place: in_person`, the code "
        "is only for the team: type it on each computer. Only the voice is recorded. "
        "Camera checks are always off."
    ),
    responses=error_responses(
        {
            **TEAM_ERRORS,
            409: "Not possible now. `data.reason` says why. `no_round`: the person is "
            "in no interview round. `time_needed`: offer a time first. For a "
            "discussion: `topic_needed`, `topic_not_found`, `only_a_topic` (it has no "
            "questions). For an interview: `not_a_discussion` (it has no topic). In "
            "person: `too_many_interviewers` (more than 3), `discussion_not_possible`, "
            "`proctoring_not_possible`",
        }
    ),
)
async def create_voice_invitation(
    application_id: IdStr,
    data: InvitationCreate,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[InvitationCreated]:
    try:
        created = await service.create_invitation(
            session, context, application_id, data
        )
        return success(VoiceMessage.INVITED, created)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/applications/{application_id}/voice-invitation",
    operation_id="get_voice_invitation",
    summary="The current invitation of a candidate",
    description=(
        REVIEW_ONLY + "`invitation` is null when there is none. `code` is only filled "
        "in for `in_person` and for people with `candidates.update`. Never cached."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def get_voice_invitation(
    application_id: IdStr, context: CanReview, session: DbSession, response: Response
) -> ApiResponse[InvitationResult]:
    try:
        response.headers["Cache-Control"] = "no-store"
        result = await service.read_invitation(session, context, application_id)
        return success(VoiceMessage.INVITATIONS_FETCHED, result)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/applications/{application_id}/voice-invitation/link",
    operation_id="get_voice_invitation_link",
    summary="The link and the code of the current invitation again",
    description=(
        "Requires `candidates.update`, because whoever has the link can take the "
        "interview. The same values that creating the invitation returned, as often as "
        "needed. When they are not available, the status is still 200, `link` is null "
        "and `unavailable_reason` says why. Never cached: do not store the answer."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def get_voice_invitation_link(
    application_id: IdStr, context: CanUpdate, session: DbSession, response: Response
) -> ApiResponse[InvitationLinkResult]:
    try:
        response.headers["Cache-Control"] = "no-store"
        result = await service.read_invitation_link(session, context, application_id)
        return success(VoiceMessage.LINK_FETCHED, result)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/applications/{application_id}/voice-invitation/email",
    operation_id="email_voice_invitation",
    summary="Email the current invitation, or send it again",
    description=(
        "Requires `candidates.update`. In person: time, address and room, never the "
        "code. Virtual: time, link and code. The same email is sent at most once a "
        "minute; then `email_queued` is false. See it in `GET /messages`."
    ),
    responses=error_responses(
        {
            **TEAM_ERRORS,
            409: "`data.reason` is `no_invitation`, `time_passed` or `not_recoverable`",
        }
    ),
)
async def email_voice_invitation(
    application_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[InvitationEmailResult]:
    try:
        result = await service.send_invitation_email(session, context, application_id)
        return success(
            VoiceMessage.EMAIL_QUEUED
            if result.email_queued
            else VoiceMessage.EMAIL_REPEATED,
            result,
        )
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/applications/{application_id}/voice-invitation/revoke",
    operation_id="revoke_voice_invitation",
    summary="Withdraw an invitation",
    description="Requires `candidates.update`. The link and the code stop working.",
    responses=error_responses({**TEAM_ERRORS, 409: "The interview is going on"}),
)
async def revoke_voice_invitation(
    application_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.revoke_invitation(session, context, application_id)
        return success(VoiceMessage.REVOKED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/applications/{application_id}/voice-interviews",
    operation_id="list_voice_interviews",
    summary="Voice interviews of a candidate",
    description=(
        REVIEW_ONLY + "`status` and `end_reason` tell a finished interview apart from "
        "one that broke off."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def list_voice_interviews(
    application_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[SessionList]:
    try:
        sessions = await service.list_sessions(session, context, application_id)
        return success(VoiceMessage.FETCHED, sessions)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/voice-interviews/{session_id}/transcript",
    operation_id="get_voice_transcript",
    summary="Questions, answers, transcript and chat",
    description=REVIEW_ONLY + "Each call is written to the audit log.",
    responses=error_responses(TEAM_ERRORS),
)
async def get_voice_transcript(
    session_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[TranscriptRead]:
    try:
        transcript = await service.read_transcript(session, context, session_id)
        return success(VoiceMessage.TRANSCRIPT, transcript)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/voice-interviews/{session_id}/transcript/export",
    operation_id="export_voice_transcript",
    summary="Save the transcript as a file",
    description=(
        REVIEW_ONLY + "Returns the file inside the usual JSON response; the browser "
        "saves it. `text` is for reading, `json` holds everything with times and places "
        "in the recording. Both hold typed messages and what happened. Each export is "
        "written to the audit log."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def export_voice_transcript(
    session_id: IdStr,
    context: CanReview,
    session: DbSession,
    format: ExportFormat = ExportFormat.TEXT,
) -> ApiResponse[TranscriptExport]:
    try:
        export = await service.export_transcript(session, context, session_id, format)
        return success(VoiceMessage.EXPORTED, export)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/voice-interviews/{session_id}/events",
    operation_id="list_voice_events",
    summary="What happened during the interview",
    description=(
        REVIEW_ONLY + "Only events of type `integrity` can be reviewed. They are notes "
        "for a person, not proof of anything, and they never change a mark."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def list_voice_events(
    session_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[EventList]:
    try:
        events = await service.list_events(session, context, session_id)
        return success(VoiceMessage.EVENTS, events)
    except Exception as exc:
        raise_api_error(exc)


@team_router.put(
    "/voice-interviews/{session_id}/events/{event_id}/review",
    operation_id="review_voice_event",
    summary="Save what a person concluded about an event",
    description=REVIEW_ONLY + "Changes no mark and no stage.",
    responses=error_responses(TEAM_ERRORS),
)
async def review_voice_event(
    session_id: IdStr,
    event_id: IdStr,
    data: EventReview,
    context: CanReview,
    session: DbSession,
) -> ApiResponse[EventRead]:
    try:
        event = await service.review_event(session, context, session_id, event_id, data)
        return success(VoiceMessage.EVENT_REVIEWED, event)
    except Exception as exc:
        raise_api_error(exc)


@team_router.get(
    "/voice-interviews/{session_id}/evaluation",
    operation_id="get_voice_evaluation",
    summary="Assessment of the interview",
    description=(
        REVIEW_ONLY + "Made after the interview by a separate job. Poll while `status` "
        "is `processing`. It gives levels with exact quotes, not a hiring advice."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def get_voice_evaluation(
    session_id: IdStr, context: CanReview, session: DbSession
) -> ApiResponse[EvaluationResult]:
    try:
        result = await service.read_evaluation(session, context, session_id)
        return success(VoiceMessage.EVALUATION, result)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/voice-interviews/{session_id}/evaluation",
    operation_id="request_voice_evaluation",
    summary="Assess the interview again",
    description=(
        "Requires `candidates.update`. For an assessment that failed, or for the "
        "answers of an interview that broke off."
    ),
    responses=error_responses({**TEAM_ERRORS, 409: VoiceMessage.NOT_ENDED}),
    status_code=202,
)
async def request_voice_evaluation(
    session_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[EvaluationResult]:
    try:
        result = await service.request_evaluation(session, context, session_id)
        return success(VoiceMessage.EVALUATION, result, 202)
    except Exception as exc:
        raise_api_error(exc)


@platform_router.get(
    "/voice-interviews/{session_id}/errors",
    operation_id="list_voice_errors",
    summary="Technical errors of an interview",
    description=(
        "Only for platform admins. Error types and code locations, never what the "
        "candidate said."
    ),
    responses=error_responses(TEAM_ERRORS),
)
async def list_voice_errors(
    session_id: IdStr, _: PlatformAdmin, session: DbSession
) -> ApiResponse[ErrorList]:
    try:
        return success(
            VoiceMessage.ERRORS, await service.list_errors(session, session_id)
        )
    except Exception as exc:
        raise_api_error(exc)
