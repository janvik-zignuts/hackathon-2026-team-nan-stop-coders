import logging
import uuid
from typing import Any, NoReturn

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.constants import ResponseMessage

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base for domain exceptions. Services raise these; they never import HTTP types."""

    status_code = status.HTTP_400_BAD_REQUEST
    message = ResponseMessage.INTERNAL_ERROR

    def __init__(
        self, message: str | None = None, *, data: dict[str, Any] | None = None
    ) -> None:
        super().__init__(message or self.message)
        if message:
            self.message = message
        # Safe details for the frontend, returned in `data`
        self.data = data or {}


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    message = ResponseMessage.NOT_FOUND


class PermissionDeniedError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    message = ResponseMessage.FORBIDDEN


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    message = ResponseMessage.UNAUTHORIZED


class ExternalServiceError(AppError):
    """A provider call failed. `code` is safe to save and show; it holds no personal data."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    message = ResponseMessage.SERVICE_UNAVAILABLE

    def __init__(self, code: str, *, can_retry: bool) -> None:
        super().__init__()
        self.code = code
        self.can_retry = can_retry


def _envelope(status_code: int, message: str, data: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"status_code": status_code, "message": message, "data": data or {}},
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return _envelope(exc.status_code, exc.message, exc.data)


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    return _envelope(exc.status_code, str(exc.detail))


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [{"field": ".".join(str(p) for p in e["loc"]), "error": e["msg"]} for e in exc.errors()]
    return _envelope(status.HTTP_422_UNPROCESSABLE_ENTITY, ResponseMessage.VALIDATION_FAILED, {"errors": errors})


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    correlation_id = str(uuid.uuid4())
    logger.exception("Unhandled error [%s]", correlation_id)
    return _envelope(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        ResponseMessage.INTERNAL_ERROR,
        {"correlation_id": correlation_id},
    )


def raise_api_error(exc: Exception) -> NoReturn:
    """Re-raise a caught exception so a registered handler can format the response."""
    raise exc
