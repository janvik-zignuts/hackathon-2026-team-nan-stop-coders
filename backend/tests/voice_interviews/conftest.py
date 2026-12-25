"""These tests need TEST_DATABASE_URL, on a database made for tests.

The .env file points at a real database, so its address is replaced before the app is
imported. Without TEST_DATABASE_URL, the address leads nowhere.
"""

import os
from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
FRONTEND_URL = "http://localhost:3000"
APP_ENVIRONMENT = {
    "DATABASE_URL": TEST_DATABASE_URL or "postgresql+asyncpg://none@127.0.0.1:1/none",
    "SECRET_KEY": "only-for-tests-0123456789-0123456789",
    "DEBUG": "true",
    "FRONTEND_URL": FRONTEND_URL,
}
with patch.dict(os.environ, APP_ENVIRONMENT):
    from src.auth.dependencies import get_context
    from src.auth.models import AppUser
    from src.auth.service import AuthContext
    from src.candidates.models import Application, Candidate
    from src.config import settings
    from src.database import get_db
    from src.jobs.models import Job, JobSkill
    from src.main import app
    from src.models import Base, generate_id
    from src.organisations.models import Organisation

assert settings.DATABASE_URL == APP_ENVIRONMENT["DATABASE_URL"]


def check(response: Response, status: int) -> dict[str, Any]:
    """Every answer has the shared wrapper, and its status matches the HTTP status."""
    body = response.json()
    assert response.status_code == status, body
    assert set(body) == {"status_code", "message", "data"}
    assert body["status_code"] == status
    return body["data"]


@dataclass
class Env:
    client: AsyncClient
    session: AsyncSession
    context: AuthContext
    application_id: str

    @property
    def path(self) -> str:
        return f"/api/v1/applications/{self.application_id}/voice-invitation"

    def change_access(self, **values: Any) -> None:
        self.context = replace(self.context, **values)

    async def invite(self) -> dict[str, Any]:
        now = datetime.now(UTC)
        body = {
            "starts_at": (now - timedelta(minutes=5)).isoformat(),
            "ends_at": (now + timedelta(hours=1)).isoformat(),
        }
        return check(await self.client.post(self.path, json=body), 200)

    async def read_link(self) -> dict[str, Any]:
        response = await self.client.get(f"{self.path}/link")
        assert response.headers["cache-control"] == "no-store"
        return check(response, 200)

    async def open(self, **credential: str) -> Response:
        return await self.client.post(
            "/api/v1/public/interview-invitations/open", json=credential
        )


async def add_application(session: AsyncSession, organisation: Organisation) -> str:
    """Someone without a campaign, for a job with one skill."""
    job = Job(id=generate_id(), organisation_id=organisation.id, title="Engineer")
    person = Candidate(
        id=generate_id(),
        organisation_id=organisation.id,
        email=f"{generate_id()}@example.com",
        name="Asha",
    )
    session.add_all([job, person])
    await session.flush()
    application = Application(
        id=generate_id(),
        organisation_id=organisation.id,
        type="NORMAL",
        job_id=job.id,
        candidate_id=person.id,
        name="Asha",
        stage="interview",
    )
    skill = JobSkill(organisation_id=organisation.id, job_id=job.id, name="Python")
    session.add_all([application, skill])
    await session.commit()
    return application.id


@pytest.fixture
async def env() -> AsyncIterator[Env]:
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    if "test" not in (make_url(TEST_DATABASE_URL).database or ""):
        pytest.fail("TEST_DATABASE_URL must name a database with 'test' in its name")

    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_db() -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

    async with factory() as session:
        user = AppUser(
            id=generate_id(),
            name="Hiring manager",
            email=f"{generate_id()}@example.com",
            password_hash="not-used",
        )
        organisation = Organisation(
            id=generate_id(),
            name="Test",
            slug=generate_id(),
            industry="Software",
            status="active",
        )
        session.add_all([user, organisation])
        await session.flush()
        application_id = await add_application(session, organisation)
        context = AuthContext(
            user=user,
            organisation=organisation,
            permissions=["candidates.read", "candidates.update"],
        )
        app.dependency_overrides[get_db] = override_db
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(
            transport=transport,
            base_url="http://test",
            headers={"Origin": FRONTEND_URL},
        ) as client:
            env = Env(client, session, context, application_id)
            app.dependency_overrides[get_context] = lambda: env.context
            yield env
        app.dependency_overrides.clear()
    await engine.dispose()
