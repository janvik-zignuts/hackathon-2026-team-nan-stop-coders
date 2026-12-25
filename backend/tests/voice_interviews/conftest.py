"""Tests that need a database run only with TEST_DATABASE_URL, on a database made for tests.

The .env file points at a real database, so its address is replaced before the app is
imported. Without TEST_DATABASE_URL, the address leads nowhere.
"""

import json
import os
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy import make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
APP_ENVIRONMENT = {
    "DATABASE_URL": TEST_DATABASE_URL or "postgresql+asyncpg://none@127.0.0.1:1/none",
    "SECRET_KEY": "only-for-tests-0123456789-0123456789",
    "DEBUG": "true",
    "FRONTEND_URL": "http://localhost:3000",
}
with patch.dict(os.environ, APP_ENVIRONMENT):
    from src.config import settings
    from src.database import get_db
    from src.livekit.config import livekit_settings
    from src.main import app
    from src.models import Base, generate_id
    from src.organisations.models import Organisation
    from src.voice_interviews.models import Interview

assert settings.DATABASE_URL == APP_ENVIRONMENT["DATABASE_URL"]

SERVICE_TOKEN = "test-service-token"
FIXTURE = (
    Path(__file__).parents[2] / "voice_agent" / "fixtures" / "sample_live_plan.json"
)


def check(response: Response, status: int) -> dict[str, Any]:
    """Every answer has the shared wrapper, and its status matches the HTTP status."""
    body = response.json()
    assert response.status_code == status, body
    assert set(body) == {"status_code", "message", "data"}
    assert body["status_code"] == status
    assert isinstance(body["data"], dict)
    return body["data"]


@pytest.fixture(autouse=True)
def _settings(monkeypatch: pytest.MonkeyPatch) -> None:
    # Nothing here may come from .env, so no test can reach a real service
    monkeypatch.setattr(settings, "INTERNAL_SERVICE_TOKEN", SecretStr(SERVICE_TOKEN))
    monkeypatch.setattr(livekit_settings, "LIVEKIT_URL", "")
    monkeypatch.setattr(livekit_settings, "LIVEKIT_API_KEY", "")
    monkeypatch.setattr(livekit_settings, "LIVEKIT_API_SECRET", SecretStr(""))


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """The app without a database."""
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


@dataclass
class Env:
    client: AsyncClient
    factory: async_sessionmaker[AsyncSession]
    organisation_id: str

    async def add_interview(
        self,
        change_plan: Callable[[dict[str, Any]], None] | None = None,
        **values: Any,
    ) -> str:
        """Save an interview with the sample plan, and return its ID."""
        interview_id = generate_id()
        plan = sample_plan(interview_id)
        if change_plan is not None:
            change_plan(plan)
        fields = {"live_plan": plan, "candidate_email": "secret@example.com"} | values
        async with self.factory() as session:
            session.add(
                Interview(
                    id=interview_id, organisation_id=self.organisation_id, **fields
                )
            )
            await session.commit()
        return interview_id

    async def add_live_interview(self) -> str:
        interview_id = await self.add_interview()
        check(
            await self.client.get(f"/internal/interviews/{interview_id}/live-plan"), 200
        )
        return interview_id


def sample_plan(interview_id: str) -> dict[str, Any]:
    return json.loads(FIXTURE.read_text()) | {"interview_id": interview_id}


@pytest.fixture
async def env(client: AsyncClient) -> AsyncIterator[Env]:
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
        organisation = Organisation(name="Test", slug=generate_id())
        session.add(organisation)
        await session.commit()

    app.dependency_overrides[get_db] = override_db
    client.headers["Authorization"] = f"Bearer {SERVICE_TOKEN}"
    yield Env(client, factory, organisation.id)
    app.dependency_overrides.clear()
    await engine.dispose()
