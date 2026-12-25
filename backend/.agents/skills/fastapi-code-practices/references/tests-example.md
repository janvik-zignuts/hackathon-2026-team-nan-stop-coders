# Tests example

Use this only when the developer explicitly asks for tests. Otherwise do not write or run any. It covers the module in [worked-example.md](worked-example.md).

- Call the app through `httpx.AsyncClient` with `ASGITransport`, and replace external services with `app.dependency_overrides`. Never contact a real provider.
- Use a separate test database, never the shared or actual one.
- For each protected endpoint, cover: no login, no permission, another organisation's record and a soft-deleted record.

`ASGITransport` does not run `lifespan`. SQLite keeps this example short; use PostgreSQL in the project. A real project also needs `tests/organisations/`, covering inactive and soft-deleted users, memberships and organisations.

```python
# tests/candidates/test_router.py
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.candidates import service
from src.candidates.models import Candidate
from src.config import settings
from src.database import Base, get_session
from src.main import app
from src.models import new_id
from src.organisations.models import Membership, Organisation, RolePermission, User

pytestmark = pytest.mark.anyio

BODY = {"name": "Asha", "email": "asha@example.com"}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def env(tmp_path) -> AsyncIterator[SimpleNamespace]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/test.db")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    user, org_a, org_b, org_c = (new_id() for _ in range(4))

    # Admin in A and B; in C, a member whose role has no permissions
    rows = [User(id=user, is_active=True)]
    for org, role in ((org_a, "admin"), (org_b, "admin"), (org_c, "viewer")):
        rows.append(Organisation(id=org, name="Org"))
        rows.append(
            Membership(organisation_id=org, user_id=user, role=role, is_active=True)
        )
        rows += [
            RolePermission(
                organisation_id=org, role="admin", permission=f"candidates:{action}"
            )
            for action in ("read", "create", "delete")
        ]
    for row in rows:
        row.mark_created(None)
    async with factory() as session:
        session.add_all(rows)
        await session.commit()

    async def override_session():
        async with factory() as session:
            yield session

    token = jwt.encode(
        {"sub": user, "exp": datetime.now(UTC) + timedelta(minutes=5)},
        settings.JWT_SECRET.get_secret_value(),
        algorithm="HS256",
    )

    def headers(org: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}", "X-Organisation-Id": org}

    app.dependency_overrides[get_session] = override_session
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield SimpleNamespace(
            client=client,
            factory=factory,
            user=user,
            a=headers(org_a),
            b=headers(org_b),
            c=headers(org_c),
        )
    app.dependency_overrides.clear()
    await engine.dispose()


def check(response, status: int) -> dict:
    body = response.json()
    assert response.status_code == status, body
    assert set(body) == {"status_code", "message", "data"}
    assert body["status_code"] == status
    assert isinstance(body["data"], dict)
    return body["data"]


async def test_create_read_and_list(env) -> None:
    data = check(
        await env.client.post("/api/v1/candidates", json=BODY, headers=env.a), 201
    )
    assert len(data["id"]) == 36
    url = f"/api/v1/candidates/{data['id'].upper()}"
    assert check(await env.client.get(url, headers=env.a), 200) == data
    listed = check(await env.client.get("/api/v1/candidates", headers=env.a), 200)
    assert listed == {"items": [data], "total": 1}


async def test_soft_delete(env) -> None:
    data = check(
        await env.client.post("/api/v1/candidates", json=BODY, headers=env.a), 201
    )
    url = f"/api/v1/candidates/{data['id']}"
    assert check(await env.client.delete(url, headers=env.a), 200) == {}
    check(await env.client.get(url, headers=env.a), 404)
    check(await env.client.delete(url, headers=env.a), 404)
    listed = check(await env.client.get("/api/v1/candidates", headers=env.a), 200)
    assert listed == {"items": [], "total": 0}
    async with env.factory() as session:
        row = await session.get(Candidate, data["id"])
    assert row.deleted_at == row.updated_at
    assert row.created_by == row.updated_by == row.deleted_by == env.user
    # The email can be used again
    check(await env.client.post("/api/v1/candidates", json=BODY, headers=env.a), 201)


async def test_other_organisation_cannot_read(env) -> None:
    data = check(
        await env.client.post("/api/v1/candidates", json=BODY, headers=env.a), 201
    )
    check(await env.client.get(f"/api/v1/candidates/{data['id']}", headers=env.b), 404)


async def test_access_is_checked(env) -> None:
    check(await env.client.get("/api/v1/candidates"), 401)
    check(await env.client.get("/api/v1/candidates", headers=env.c), 403)
    outsider = env.a | {"X-Organisation-Id": new_id()}
    check(await env.client.get("/api/v1/candidates", headers=outsider), 403)


async def test_known_errors(env) -> None:
    check(await env.client.post("/api/v1/candidates", json=BODY, headers=env.a), 201)
    check(await env.client.post("/api/v1/candidates", json=BODY, headers=env.a), 409)
    bad = {"name": "Asha", "email": "private-value"}
    response = await env.client.post("/api/v1/candidates", json=bad, headers=env.a)
    check(response, 422)
    assert "private-value" not in response.text
    check(await env.client.get("/api/v1/candidates/not-an-id", headers=env.a), 422)
    check(await env.client.get("/no-such-route"), 404)


async def test_unexpected_errors_are_safe(env, monkeypatch, caplog) -> None:
    secret = "private-" + "value"

    async def fail(*args, **kwargs):
        raise RuntimeError(secret)

    monkeypatch.setattr(service, "list_candidates", fail)
    response = await env.client.get("/api/v1/candidates", headers=env.a)
    correlation_id = check(response, 500)["correlation_id"]
    assert correlation_id in caplog.text
    assert secret not in response.text + caplog.text


async def test_failure_before_the_endpoint_body(env) -> None:
    def broken_session():
        raise RuntimeError("private-value")

    app.dependency_overrides[get_session] = broken_session
    response = await env.client.get("/api/v1/candidates", headers=env.a)
    check(response, 500)
    assert "private-value" not in response.text
```
