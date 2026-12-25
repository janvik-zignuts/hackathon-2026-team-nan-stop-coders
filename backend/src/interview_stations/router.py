from typing import Annotated

from fastapi import APIRouter, Depends, Response

from src.auth.dependencies import DbSession, require_permission
from src.auth.service import AuthContext
from src.candidate_portal.dependencies import limit_requests
from src.exceptions import raise_api_error
from src.interview_stations import service
from src.interview_stations.constants import OPEN_LIMIT, StationMessage
from src.interview_stations.dependencies import Station
from src.interview_stations.schemas import (
    CoverChoice,
    MicrophoneChoice,
    SessionStarted,
    SoundCheck,
    StationClaim,
    StationIntro,
    StationOpen,
    StationsRead,
    StationStatus,
    StationToken,
)
from src.interview_stations.utils import set_station_cookie
from src.questions.constants import InterviewerRole
from src.schemas import ApiResponse, EmptyData, IdStr, error_responses, success
from src.voice_interviews.schemas import ConsentCreate

team_router = APIRouter(
    prefix="/applications/{application_id}/interview-stations",
    tags=["in-person interview"],
)
public_router = APIRouter(
    prefix="/public/interview-stations", tags=["in-person interview"]
)
station_router = APIRouter(prefix="/interview-station", tags=["in-person interview"])

CanUpdate = Annotated[AuthContext, Depends(require_permission("candidates.update"))]

TEAM_ONLY = "Requires `candidates.update`. "
COOKIE_ONLY = "Requires the station cookie, not a login. "
NO_STATION = "The computer was disconnected, or the invitation was withdrawn"
WRONG_ORIGIN = "The request did not come from the frontend"
NOT_IN_PERSON = "`no_invitation`, `not_in_person`, `too_many_interviewers`"
TEAM_ERRORS = {
    401: "Not logged in, or the session has ended",
    403: "No permission",
    404: "Not found in your organisation",
    422: "Validation failed",
}
CODE_ERRORS = {
    401: "The person or the company is no longer active",
    403: WRONG_ORIGIN,
    404: "`data.reason` is `not_found`, `revoked` or `expired`",
    422: "Validation failed",
    429: "Too many tries from this network in the last hour",
}
STATION_ERRORS = {401: NO_STATION, 403: WRONG_ORIGIN, 422: "Validation failed"}


# The hiring team


@team_router.get(
    "",
    operation_id="get_interview_stations",
    summary="Status of the computers of an in-person interview",
    description=(
        TEAM_ONLY + "Ask every 3 seconds while the page is open. `state` is `setup`, "
        "`live`, `paused` or `finished`."
    ),
    responses=error_responses({**TEAM_ERRORS, 409: f"`data.reason`: {NOT_IN_PERSON}"}),
)
async def get_interview_stations(
    application_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[StationsRead]:
    try:
        stations = await service.read_stations(session, context, application_id)
        return success(StationMessage.FETCHED, stations)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/microphone",
    operation_id="choose_interview_microphone",
    summary="Choose the one live microphone",
    description=(
        TEAM_ONLY + "Before Start it changes at once. During the interview it changes "
        "as soon as nobody speaks, so `has_microphone` follows a moment later."
    ),
    responses=error_responses(
        {
            **TEAM_ERRORS,
            409: f"`data.reason`: `station_missing`, `unknown_role`, `finished`, "
            f"{NOT_IN_PERSON}",
            503: "The voice service is not available. Try again",
        }
    ),
)
async def choose_interview_microphone(
    application_id: IdStr,
    data: MicrophoneChoice,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[StationsRead]:
    try:
        stations, is_later = await service.choose_station_microphone(
            session, context, application_id, data.role
        )
        return success(
            StationMessage.MICROPHONE_MOVING
            if is_later
            else StationMessage.MICROPHONE_CHOSEN,
            stations,
        )
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/start",
    operation_id="start_in_person_interview",
    summary="Start the in-person interview",
    description=(
        TEAM_ONLY
        + "Uses one interview credit and sends the interviewers. Possible from "
        "the start time. Then each computer asks for its token. Safe to repeat, also "
        "after 503: it uses no second credit."
    ),
    responses=error_responses(
        {
            **TEAM_ERRORS,
            409: "`data.reason`: `stations_missing`, `microphone_needed`, "
            "`consent_needed`, `no_credits`, `too_early`, `not_open`, `finished`, "
            f"`stopped`, `text_only`, {NOT_IN_PERSON}, or a reason of the campaign step",
            503: "The voice service is not available. Try again",
        }
    ),
)
async def start_in_person_interview(
    application_id: IdStr, context: CanUpdate, session: DbSession
) -> ApiResponse[SessionStarted]:
    try:
        started = await service.start(session, context, application_id)
        return success(StationMessage.STARTED, started)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/{role}/disconnect",
    operation_id="disconnect_interview_station",
    summary="Disconnect a computer",
    description=(
        TEAM_ONLY
        + "Its page stops, and another computer can take the interviewer with "
        "the code. During the interview, the interviewers and the time wait for it."
    ),
    responses=error_responses(
        {
            **TEAM_ERRORS,
            409: f"`data.reason`: `station_missing`, {NOT_IN_PERSON}",
            503: "The voice service is not available. Try again",
        }
    ),
)
async def disconnect_interview_station(
    application_id: IdStr,
    role: InterviewerRole,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[StationsRead]:
    try:
        stations = await service.disconnect(session, context, application_id, role)
        return success(StationMessage.DISCONNECTED, stations)
    except Exception as exc:
        raise_api_error(exc)


@team_router.post(
    "/{role}/cover",
    operation_id="cover_interview_station",
    summary="Let another computer speak for a lost one",
    description=(
        TEAM_ONLY
        + "`by_role` is a connected computer; it then plays both interviewers. "
        "Send null to end this."
    ),
    responses=error_responses(
        {
            **TEAM_ERRORS,
            409: "`data.reason`: `cover_not_possible`, `unknown_role`, `finished`, "
            f"{NOT_IN_PERSON}",
            503: "The voice service is not available. Try again",
        }
    ),
)
async def cover_interview_station(
    application_id: IdStr,
    role: InterviewerRole,
    data: CoverChoice,
    context: CanUpdate,
    session: DbSession,
) -> ApiResponse[StationsRead]:
    try:
        stations = await service.cover(
            session, context, application_id, role, data.by_role
        )
        return success(
            StationMessage.COVERED if data.by_role else StationMessage.COVER_ENDED,
            stations,
        )
    except Exception as exc:
        raise_api_error(exc)


# The computers


@public_router.post(
    "/open",
    operation_id="open_interview_station",
    summary="Open an in-person interview with the room code",
    description=(
        "Public: the code is the only credential, and only the hiring team has it. "
        "Possible from 30 minutes before the start. Shows which interviewers still need "
        "a computer."
    ),
    dependencies=[Depends(limit_requests(OPEN_LIMIT))],
    responses=error_responses(
        {
            **CODE_ERRORS,
            409: "`data.reason`: `too_early`, `not_in_person`, `finished`, "
            "`too_many_interviewers`",
        }
    ),
)
async def open_interview_station(
    data: StationOpen, session: DbSession
) -> ApiResponse[StationIntro]:
    try:
        intro = await service.open_code(session, data.code.get_secret_value())
        return success(StationMessage.OPENED, intro)
    except Exception as exc:
        raise_api_error(exc)


@public_router.post(
    "/claim",
    operation_id="claim_interview_station",
    summary="Connect this computer to one interviewer",
    description=(
        "Public: needs the room code. Sets the station cookie for 24 hours. After Start "
        "it only works for an interviewer whose computer the team has disconnected or "
        "covered. Then send the heartbeat every 3 seconds."
    ),
    dependencies=[Depends(limit_requests(OPEN_LIMIT))],
    responses=error_responses(
        {
            **CODE_ERRORS,
            409: "`data.reason`: `role_taken`, `unknown_role`, `too_early`, "
            "`not_in_person`, `finished`, `too_many_interviewers`",
        }
    ),
)
async def claim_interview_station(
    data: StationClaim, session: DbSession, response: Response
) -> ApiResponse[EmptyData]:
    try:
        station_id = await service.claim(
            session, data.code.get_secret_value(), data.role
        )
        set_station_cookie(response, station_id)
        return success(StationMessage.CLAIMED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@station_router.post(
    "/heartbeat",
    operation_id="send_station_heartbeat",
    summary="Stay connected and get the state",
    description=(
        COOKIE_ONLY + "Send it every 3 seconds, before and during the interview. After "
        "10 seconds without it, the team sees the computer as lost. When `state` becomes "
        "`live` or `paused`, ask for a token and join the room."
    ),
    responses=error_responses({401: NO_STATION, 403: WRONG_ORIGIN}),
)
async def send_station_heartbeat(
    station: Station, session: DbSession
) -> ApiResponse[StationStatus]:
    try:
        status = await service.note_heartbeat(session, station)
        return success(StationMessage.ALIVE, status)
    except Exception as exc:
        raise_api_error(exc)


@station_router.post(
    "/sound-check",
    operation_id="save_station_sound_check",
    summary="Save the result of the sound check",
    description=(
        COOKIE_ONLY + "All computers measure the same sentence of the candidate for "
        "about 5 seconds and send two levels in decibels. No sound is sent. A new check "
        "replaces the old one."
    ),
    responses=error_responses(STATION_ERRORS),
)
async def save_station_sound_check(
    data: SoundCheck, station: Station, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.save_sound_check(session, station, data)
        return success(StationMessage.CHECKED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@station_router.post(
    "/consent",
    operation_id="accept_station_consent",
    summary="The candidate agrees to the AI interview and its recording",
    description=(
        COOKIE_ONLY
        + "Only on the microphone computer, with the texts from `consent` of "
        "the heartbeat. The same fields as `POST /candidate/voice-interview/consent`."
    ),
    responses=error_responses(
        {
            **STATION_ERRORS,
            409: "`data.reason` is `not_microphone` or `consent_changed`, or the "
            "monitoring notice has a newer version",
        }
    ),
)
async def accept_station_consent(
    data: ConsentCreate, station: Station, session: DbSession
) -> ApiResponse[EmptyData]:
    try:
        await service.accept_consent(session, station, data)
        return success(StationMessage.CONSENT_SAVED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)


@station_router.post(
    "/token",
    operation_id="create_station_token",
    summary="Join the interview room, or join again",
    description=(
        COOKIE_ONLY
        + "After Start. Ask for a new one before every join: the token says "
        "whether this computer may use its microphone."
    ),
    responses=error_responses(
        {
            401: NO_STATION,
            403: WRONG_ORIGIN,
            409: "`data.reason`: `not_started`, `finished`",
            503: "The voice service is not available. Try again",
        }
    ),
)
async def create_station_token(
    station: Station, session: DbSession, response: Response
) -> ApiResponse[StationToken]:
    try:
        response.headers["Cache-Control"] = "no-store"
        token = await service.create_token(session, station)
        return success(StationMessage.READY, token)
    except Exception as exc:
        raise_api_error(exc)
