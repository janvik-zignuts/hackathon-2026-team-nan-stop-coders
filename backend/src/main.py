import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.ai_interviewers.router import router as ai_interviewers_router
from src.analytics.router import router as analytics_router
from src.attempts.router import router as attempts_router
from src.auth.dependencies import verify_origin
from src.auth.exceptions import SessionEndedError, session_ended_handler
from src.auth.router import router as auth_router
from src.background_jobs.router import router as background_jobs_router
from src.billing.router import owner_router as billing_router
from src.billing.router import platform_router as platform_billing_router
from src.billing.router import public_router as plans_router
from src.campaigns.router import router as campaigns_router
from src.candidate_portal.router import candidate_router, public_router, team_router
from src.candidates.router import router as candidates_router
from src.code_runs.router import router as code_runs_router
from src.config import settings
from src.constants import ResponseMessage
from src.database import check_database_connection, engine
from src.direct_candidates.router import router as direct_candidates_router
from src.discussion_topics.router import router as discussion_topics_router
from src.discussion_topics.router import team_router as team_topics_router
from src.email import client as email_client
from src.exceptions import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from src.files.router import router as files_router
from src.gd_evaluations.router import router as gd_evaluations_router
from src.group_discussions.router import router as group_discussions_router
from src.interview_agent.router import router as interview_agent_router
from src.interview_stations.router import public_router as stations_public_router
from src.interview_stations.router import station_router
from src.interview_stations.router import team_router as stations_team_router
from src.interviews.router import router as interviews_router
from src.jobs.router import router as jobs_router
from src.live_view.router import router as live_view_router
from src.livekit import client as livekit_client
from src.messages.router import router as messages_router
from src.organisations.router import router as organisations_router
from src.payments.router import router as payments_router
from src.payments.router import webhook_router
from src.platform_admin.router import router as platform_admin_router
from src.proctoring.router import internal_router as proctor_worker_router
from src.proctoring.router import router as proctoring_router
from src.projects.router import router as projects_router
from src.questions.router import router as questions_router
from src.razorpay import client as razorpay_client
from src.recordings.router import router as recordings_router
from src.recordings.router import webhook_router as livekit_webhook_router
from src.redis import client as redis_client
from src.reports.router import router as reports_router
from src.reviews.router import router as reviews_router
from src.rounds.router import router as rounds_router
from src.schemas import ApiResponse
from src.templates.router import router as templates_router
from src.voice_interviews.router import candidate_router as voice_candidate_router
from src.voice_interviews.router import platform_router as voice_platform_router
from src.voice_interviews.router import public_router as voice_public_router
from src.voice_interviews.router import team_router as voice_team_router
from src.work_tasks.router import router as work_tasks_router

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await email_client.close()
    await razorpay_client.close()
    await livekit_client.close()
    await redis_client.close()
    await engine.dispose()


app = FastAPI(title=settings.PROJECT_NAME, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(SessionEndedError, session_ended_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


@app.get(
    "/health",
    tags=["health"],
    operation_id="health_check",
    summary="Health check",
    description=(
        "No login needed. Checks the application and its database connection, and "
        "returns 503 when the database cannot be reached."
    ),
)
async def health_check(response: Response) -> ApiResponse[dict]:
    try:
        await check_database_connection()
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ApiResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            message=ResponseMessage.INTERNAL_ERROR,
            data={"database": "unavailable"},
        )
    return ApiResponse(
        status_code=status.HTTP_200_OK,
        message=ResponseMessage.HEALTH_OK,
        data={"database": "ok"},
    )


# Every domain router is included here, so all of them get the prefix and the origin check
api_v1 = APIRouter(prefix=settings.API_V1_PREFIX, dependencies=[Depends(verify_origin)])
api_v1.include_router(auth_router)
api_v1.include_router(organisations_router)
api_v1.include_router(plans_router)
api_v1.include_router(billing_router)
api_v1.include_router(payments_router)
api_v1.include_router(platform_admin_router)
api_v1.include_router(platform_billing_router)
api_v1.include_router(ai_interviewers_router)
api_v1.include_router(discussion_topics_router)
api_v1.include_router(team_topics_router)
api_v1.include_router(group_discussions_router)
api_v1.include_router(gd_evaluations_router)
api_v1.include_router(analytics_router)
api_v1.include_router(files_router)
api_v1.include_router(work_tasks_router)
api_v1.include_router(code_runs_router)
api_v1.include_router(projects_router)
api_v1.include_router(background_jobs_router)
api_v1.include_router(campaigns_router)
api_v1.include_router(rounds_router)
api_v1.include_router(jobs_router)
api_v1.include_router(templates_router)
api_v1.include_router(questions_router)
api_v1.include_router(candidates_router)
api_v1.include_router(direct_candidates_router)
api_v1.include_router(reports_router)
api_v1.include_router(reviews_router)
api_v1.include_router(messages_router)
api_v1.include_router(team_router)
api_v1.include_router(public_router)
api_v1.include_router(candidate_router)
api_v1.include_router(attempts_router)
api_v1.include_router(interviews_router)
api_v1.include_router(voice_public_router)
api_v1.include_router(voice_candidate_router)
api_v1.include_router(voice_team_router)
api_v1.include_router(voice_platform_router)
api_v1.include_router(stations_team_router)
api_v1.include_router(stations_public_router)
api_v1.include_router(station_router)
api_v1.include_router(recordings_router)
api_v1.include_router(proctoring_router)
api_v1.include_router(live_view_router)
app.include_router(api_v1)
# Razorpay sends no Origin header. Its signature proves who sent it
app.include_router(webhook_router, prefix=settings.API_V1_PREFIX)
# Neither do LiveKit, which signs its events, and our voice agent, which has a token
app.include_router(livekit_webhook_router, prefix=settings.API_V1_PREFIX)
app.include_router(interview_agent_router, prefix=settings.API_V1_PREFIX)
app.include_router(proctor_worker_router, prefix=settings.API_V1_PREFIX)
