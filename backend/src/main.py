import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.config import settings
from src.constants import ResponseMessage
from src.database import check_database_connection, engine
from src.exceptions import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from src.schemas import ApiResponse

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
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
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


@app.get("/health", tags=["health"], operation_id="health_check", summary="Health check")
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


# Domain routers are included here under settings.API_V1_PREFIX once the first module exists, e.g.:
# from src.auth.router import router as auth_router
# app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
