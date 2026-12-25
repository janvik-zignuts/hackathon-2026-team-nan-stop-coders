# Worked example

A `candidates` module written to the rules in `SKILL.md`, with the shared helpers it needs. Reuse the project's own helpers where they exist, and adapt names, permissions and table names to the project.

Illustrative choices, not Verviq decisions: the `X-Organisation-Id` header, the permission names and the membership tables.

Contents: settings and database, IDs and audit fields, responses, errors, login and permissions, the candidates module, the health check, the app.

This is reference code. Do not run or write tests for it unless the developer asks.

## Settings and database

```python
# src/config.py
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: SecretStr
    JWT_SECRET: SecretStr


settings = Settings()
```

```python
# src/database.py
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.config import settings

# hide_parameters keeps candidate data out of SQL error messages
engine = create_async_engine(
    settings.DATABASE_URL.get_secret_value(), pool_pre_ping=True, hide_parameters=True
)
SessionFactory = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_session() -> AsyncIterator[AsyncSession]:
    # Closes on success, failure and cancellation; uncommitted work is rolled back
    async with SessionFactory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
```

```bash
# .env.example
DATABASE_URL=
JWT_SECRET=
```

## IDs and audit fields

```python
# src/models.py
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

ID_LENGTH = 36


def new_id() -> str:
    return str(uuid4())


class RecordMixin:
    """ID and audit columns for every application table."""

    id: Mapped[str] = mapped_column(String(ID_LENGTH), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Null only for system actions with no authenticated user
    created_by: Mapped[str | None] = mapped_column(String(ID_LENGTH))
    updated_by: Mapped[str | None] = mapped_column(String(ID_LENGTH))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by: Mapped[str | None] = mapped_column(String(ID_LENGTH))

    def mark_created(self, actor_id: str | None) -> None:
        self.created_at = self.updated_at = datetime.now(UTC)
        self.created_by = self.updated_by = actor_id

    def mark_updated(self, actor_id: str | None) -> None:
        self.updated_at = datetime.now(UTC)
        self.updated_by = actor_id

    def mark_deleted(self, actor_id: str | None) -> None:
        self.mark_updated(actor_id)
        self.deleted_at = self.updated_at
        self.deleted_by = actor_id
```

## Responses

```python
# src/constants.py
from dataclasses import dataclass


@dataclass(frozen=True)
class Outcome:
    """One status and message, used for both the HTTP status and the body."""

    status_code: int
    message: str


class HealthOutcome:
    HEALTHY = Outcome(200, "The application and database are available.")


class ErrorOutcome:
    BAD_REQUEST = Outcome(400, "The request could not be processed.")
    NOT_AUTHENTICATED = Outcome(401, "Please sign in to continue.")
    FORBIDDEN = Outcome(403, "You do not have permission to do this.")
    VALIDATION = Outcome(422, "Some of the submitted values are not valid.")
    UNAVAILABLE = Outcome(503, "The service is temporarily unavailable.")
    UNEXPECTED = Outcome(500, "Something went wrong. Please try again.")
```

```python
# src/schemas.py
from typing import Annotated, Any, Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, WithJsonSchema

from src.constants import Outcome

DataT = TypeVar("DataT", bound=BaseModel)


def _normalise_id(value: Any) -> str:
    try:
        return str(UUID(str(value)))
    except ValueError:
        raise ValueError("must be a valid UUID") from None


IdStr = Annotated[
    str,
    BeforeValidator(_normalise_id),
    WithJsonSchema({"type": "string", "format": "uuid"}),
]


class EmptyData(BaseModel):
    pass


class ItemsData(BaseModel, Generic[DataT]):
    items: list[DataT]
    total: int


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorData(BaseModel):
    code: str
    errors: list[ErrorDetail] = []
    correlation_id: str | None = None


class ApiResponse(BaseModel, Generic[DataT]):
    status_code: int
    message: str
    data: DataT


def success(outcome: Outcome, data: DataT) -> ApiResponse[DataT]:
    return ApiResponse(
        status_code=outcome.status_code, message=outcome.message, data=data
    )
```

## Errors

```python
# src/exceptions.py
import logging
import traceback
from collections.abc import Mapping
from http import HTTPStatus
from typing import NoReturn
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.constants import ErrorOutcome, Outcome
from src.schemas import ApiResponse, ErrorData, ErrorDetail

logger = logging.getLogger(__name__)


class AppError(Exception):
    outcome = ErrorOutcome.BAD_REQUEST
    code = "bad_request"


class NotAuthenticated(AppError):
    outcome = ErrorOutcome.NOT_AUTHENTICATED
    code = "not_authenticated"


class PermissionDenied(AppError):
    outcome = ErrorOutcome.FORBIDDEN
    code = "permission_denied"


class UnexpectedError(AppError):
    outcome = ErrorOutcome.UNEXPECTED
    code = "unexpected_error"


def raise_api_error(exc: Exception) -> NoReturn:
    """The one call made by every endpoint's except block."""
    if isinstance(exc, AppError | HTTPException):
        raise exc
    raise UnexpectedError from exc


def _respond(
    outcome: Outcome, data: ErrorData, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    body = ApiResponse(
        status_code=outcome.status_code, message=outcome.message, data=data
    )
    return JSONResponse(body.model_dump(), outcome.status_code, headers=headers)


def _respond_unexpected(request: Request, exc: BaseException) -> JSONResponse:
    correlation_id = str(uuid4())
    # Log the type and code location only: exception text can hold candidate data
    logger.error(
        "Unexpected error correlation_id=%s method=%s type=%s\n%s",
        correlation_id,
        request.method,
        type(exc).__name__,
        "".join(traceback.format_tb(exc.__traceback__)),
    )
    data = ErrorData(code=UnexpectedError.code, correlation_id=correlation_id)
    return _respond(ErrorOutcome.UNEXPECTED, data)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        if isinstance(exc, UnexpectedError):
            return _respond_unexpected(request, exc.__cause__ or exc)
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if isinstance(exc, NotAuthenticated)
            else None
        )
        return _respond(exc.outcome, ErrorData(code=exc.code), headers)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        status = HTTPStatus(exc.status_code)
        outcome = Outcome(status.value, f"{status.phrase}.")
        return _respond(outcome, ErrorData(code=status.name.lower()), exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Leave out the submitted value, which may be sensitive
        errors = [
            ErrorDetail(field=".".join(map(str, e["loc"])), message=e["msg"])
            for e in exc.errors()
        ]
        data = ErrorData(code="validation_error", errors=errors)
        return _respond(ErrorOutcome.VALIDATION, data)

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        # Covers failures outside an endpoint body, such as in a dependency
        return _respond_unexpected(request, exc)
```

After the last handler runs, Starlette raises the exception again, so the server also logs it with its text. Configure the server's logger to redact it, or to skip it because it is already logged here.

## Login and permissions

```python
# src/organisations/models.py
from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.models import ID_LENGTH, RecordMixin


class User(RecordMixin, Base):
    __tablename__ = "app_user"

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Organisation(RecordMixin, Base):
    __tablename__ = "organisation"

    name: Mapped[str] = mapped_column(String(200))


class Membership(RecordMixin, Base):
    __tablename__ = "membership"

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True
    )
    role: Mapped[str] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class RolePermission(RecordMixin, Base):
    __tablename__ = "role_permission"

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), index=True
    )
    role: Mapped[str] = mapped_column(String(50))
    permission: Mapped[str] = mapped_column(String(100))
```

```python
# src/organisations/service.py
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.organisations.models import Membership, Organisation, RolePermission, User


async def has_permission(
    session: AsyncSession, *, user_id: str, organisation_id: str, permission: str
) -> bool:
    query = (
        select(Membership.id)
        .join(User, User.id == Membership.user_id)
        .join(Organisation, Organisation.id == Membership.organisation_id)
        .join(
            RolePermission,
            (RolePermission.role == Membership.role)
            & (RolePermission.organisation_id == Membership.organisation_id),
        )
        .where(
            Membership.user_id == user_id,
            Membership.organisation_id == organisation_id,
            Membership.is_active,
            User.is_active,
            RolePermission.permission == permission,
            Membership.deleted_at.is_(None),
            User.deleted_at.is_(None),
            Organisation.deleted_at.is_(None),
            RolePermission.deleted_at.is_(None),
        )
        .limit(1)
    )
    return await session.scalar(query) is not None
```

```python
# src/organisations/dependencies.py
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.config import settings
from src.database import SessionDep
from src.exceptions import NotAuthenticated, PermissionDenied
from src.organisations import service
from src.schemas import IdStr

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class RequestContext:
    """Verified user and organisation. Never built from client input alone."""

    user_id: str
    organisation_id: str


async def get_current_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    if credentials is None:
        raise NotAuthenticated
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError as exc:
        raise NotAuthenticated from exc
    return claims["sub"]


def require_permission(permission: str) -> Callable[..., Awaitable[RequestContext]]:
    async def check(
        user_id: Annotated[str, Depends(get_current_user_id)],
        organisation_id: Annotated[IdStr, Header(alias="X-Organisation-Id")],
        session: SessionDep,
    ) -> RequestContext:
        allowed = await service.has_permission(
            session,
            user_id=user_id,
            organisation_id=organisation_id,
            permission=permission,
        )
        if not allowed:
            raise PermissionDenied
        return RequestContext(user_id=user_id, organisation_id=organisation_id)

    return check
```

## The candidates module

```python
# src/candidates/constants.py
from enum import StrEnum

from src.constants import Outcome


class CandidateSort(StrEnum):
    """The only sort values the API accepts."""

    NEWEST = "newest"
    NAME = "name"


class CandidateOutcome:
    CREATED = Outcome(201, "Candidate created.")
    FETCHED = Outcome(200, "Candidate fetched.")
    LISTED = Outcome(200, "Candidates fetched.")
    DELETED = Outcome(200, "Candidate deleted.")
    NOT_FOUND = Outcome(404, "Candidate not found.")
    EMAIL_TAKEN = Outcome(409, "A candidate with this email already exists.")
```

```python
# src/candidates/exceptions.py
from src.candidates.constants import CandidateOutcome
from src.exceptions import AppError


class CandidateNotFound(AppError):
    outcome = CandidateOutcome.NOT_FOUND
    code = "candidate_not_found"


class CandidateEmailTaken(AppError):
    outcome = CandidateOutcome.EMAIL_TAKEN
    code = "candidate_email_taken"
```

```python
# src/candidates/models.py
from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.models import ID_LENGTH, RecordMixin

ACTIVE = text("deleted_at IS NULL")


class Candidate(RecordMixin, Base):
    __tablename__ = "candidate"
    __table_args__ = (
        # Unique among active rows only, so a deleted candidate's email can be reused
        Index(
            "candidate_active_email_key",
            "organisation_id",
            "email",
            unique=True,
            postgresql_where=ACTIVE,
            sqlite_where=ACTIVE,
        ),
        # Matches the default list query
        Index("candidate_organisation_created_idx", "organisation_id", "created_at"),
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id")
    )
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320))
```

```python
# src/candidates/schemas.py
from pydantic import BaseModel, ConfigDict, Field


class CandidateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    # Use EmailStr if the project has pydantic[email]
    email: str = Field(max_length=320, pattern=r"^[^@\s]+@[^@\s]+$")


class CandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
```

```python
# src/candidates/service.py
from collections.abc import Sequence
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.candidates.constants import CandidateSort
from src.candidates.exceptions import CandidateEmailTaken, CandidateNotFound
from src.candidates.models import Candidate
from src.candidates.schemas import CandidateCreate
from src.organisations.dependencies import RequestContext


def _visible(ctx: RequestContext) -> Select[Any]:
    """Start every normal query here: this organisation, not deleted."""
    return select(Candidate).where(
        Candidate.organisation_id == ctx.organisation_id,
        Candidate.deleted_at.is_(None),
    )


async def get_candidate(
    session: AsyncSession, ctx: RequestContext, candidate_id: str
) -> Candidate:
    candidate = await session.scalar(_visible(ctx).where(Candidate.id == candidate_id))
    if candidate is None:
        raise CandidateNotFound
    return candidate


async def list_candidates(
    session: AsyncSession,
    ctx: RequestContext,
    *,
    search: str | None,
    sort: CandidateSort,
    limit: int,
    offset: int,
) -> tuple[Sequence[Candidate], int]:
    query = _visible(ctx)
    if search:
        query = query.where(Candidate.name.icontains(search, autoescape=True))
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    order = (
        Candidate.name.asc()
        if sort is CandidateSort.NAME
        else Candidate.created_at.desc()
    )
    # The ID keeps the order stable between pages
    page = query.order_by(order, Candidate.id).limit(limit).offset(offset)
    return (await session.scalars(page)).all(), total or 0


async def create_candidate(
    session: AsyncSession, ctx: RequestContext, data: CandidateCreate
) -> Candidate:
    candidate = Candidate(
        organisation_id=ctx.organisation_id,
        name=data.name,
        email=data.email.lower(),
    )
    candidate.mark_created(ctx.user_id)
    session.add(candidate)
    try:
        await session.commit()
    except IntegrityError as exc:
        # The active-email index is the only constraint valid input can violate here
        await session.rollback()
        raise CandidateEmailTaken from exc
    return candidate


async def delete_candidate(
    session: AsyncSession, ctx: RequestContext, candidate_id: str
) -> None:
    candidate = await get_candidate(session, ctx, candidate_id)
    candidate.mark_deleted(ctx.user_id)
    await session.commit()
```

```python
# src/candidates/dependencies.py
from typing import Annotated

from fastapi import Depends

from src.organisations.dependencies import RequestContext, require_permission

CanRead = Annotated[RequestContext, Depends(require_permission("candidates:read"))]
CanCreate = Annotated[RequestContext, Depends(require_permission("candidates:create"))]
CanDelete = Annotated[RequestContext, Depends(require_permission("candidates:delete"))]
```

```python
# src/candidates/router.py
from typing import Annotated

from fastapi import APIRouter, Query

from src.candidates import service
from src.candidates.constants import CandidateOutcome, CandidateSort
from src.candidates.dependencies import CanCreate, CanDelete, CanRead
from src.candidates.schemas import CandidateCreate, CandidateRead
from src.database import SessionDep
from src.exceptions import raise_api_error
from src.schemas import ApiResponse, EmptyData, IdStr, ItemsData, success

router = APIRouter(prefix="/candidates", tags=["candidates"])


@router.get("", operation_id="list_candidates", summary="List candidates")
async def list_candidates(
    ctx: CanRead,
    session: SessionDep,
    search: Annotated[str | None, Query(max_length=100)] = None,
    sort: CandidateSort = CandidateSort.NEWEST,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApiResponse[ItemsData[CandidateRead]]:
    try:
        rows, total = await service.list_candidates(
            session, ctx, search=search, sort=sort, limit=limit, offset=offset
        )
        items = [CandidateRead.model_validate(row) for row in rows]
        return success(
            CandidateOutcome.LISTED, ItemsData[CandidateRead](items=items, total=total)
        )
    except Exception as exc:
        raise_api_error(exc)


@router.post(
    "",
    status_code=CandidateOutcome.CREATED.status_code,
    operation_id="create_candidate",
    summary="Create a candidate",
)
async def create_candidate(
    data: CandidateCreate, ctx: CanCreate, session: SessionDep
) -> ApiResponse[CandidateRead]:
    try:
        candidate = await service.create_candidate(session, ctx, data)
        return success(
            CandidateOutcome.CREATED, CandidateRead.model_validate(candidate)
        )
    except Exception as exc:
        raise_api_error(exc)


@router.get("/{candidate_id}", operation_id="get_candidate", summary="Get a candidate")
async def get_candidate(
    candidate_id: IdStr, ctx: CanRead, session: SessionDep
) -> ApiResponse[CandidateRead]:
    try:
        candidate = await service.get_candidate(session, ctx, candidate_id)
        return success(
            CandidateOutcome.FETCHED, CandidateRead.model_validate(candidate)
        )
    except Exception as exc:
        raise_api_error(exc)


@router.delete(
    "/{candidate_id}", operation_id="delete_candidate", summary="Delete a candidate"
)
async def delete_candidate(
    candidate_id: IdStr, ctx: CanDelete, session: SessionDep
) -> ApiResponse[EmptyData]:
    try:
        await service.delete_candidate(session, ctx, candidate_id)
        return success(CandidateOutcome.DELETED, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
```

## The health check

```python
# src/health/exceptions.py
from src.constants import ErrorOutcome
from src.exceptions import AppError


class DatabaseUnavailable(AppError):
    outcome = ErrorOutcome.UNAVAILABLE
    code = "database_unavailable"
```

```python
# src/health/service.py
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.health.exceptions import DatabaseUnavailable


async def check_database(session: AsyncSession) -> None:
    try:
        await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError) as exc:
        raise DatabaseUnavailable from exc
```

```python
# src/health/router.py
from fastapi import APIRouter

from src.constants import HealthOutcome
from src.database import SessionDep
from src.exceptions import raise_api_error
from src.health import service
from src.schemas import ApiResponse, EmptyData, success

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", operation_id="get_health", summary="Check application and database")
async def get_health(session: SessionDep) -> ApiResponse[EmptyData]:
    try:
        await service.check_database(session)
        return success(HealthOutcome.HEALTHY, EmptyData())
    except Exception as exc:
        raise_api_error(exc)
```

## The app

```python
# src/main.py
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, FastAPI

from src.candidates.router import router as candidates_router
from src.database import engine
from src.exceptions import register_exception_handlers
from src.health.router import router as health_router
from src.schemas import ApiResponse, ErrorData


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    await engine.dispose()  # once, at shutdown


# Makes OpenAPI show the real error format, including for 422
error_responses: dict[int | str, dict[str, Any]] = {
    status: {"model": ApiResponse[ErrorData]} for status in (401, 403, 422, 500)
}

app = FastAPI(lifespan=lifespan, responses=error_responses)
app.include_router(health_router)

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(candidates_router)
app.include_router(api_v1)

register_exception_handlers(app)
```
