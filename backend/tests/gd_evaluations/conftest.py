"""Tests that need a database run only with TEST_DATABASE_URL, on a migrated database
made for tests:

    DATABASE_URL=$TEST_DATABASE_URL alembic upgrade head

The .env file points at a real database and holds real keys, so both are replaced before
the app is imported.
"""

import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
APP_ENVIRONMENT = {
    "DATABASE_URL": TEST_DATABASE_URL or "postgresql+asyncpg://none@127.0.0.1:1/none",
    "SECRET_KEY": "only-for-tests-0123456789-0123456789",
    "DEBUG": "true",
    "FRONTEND_URL": "http://localhost:3000",
}
with patch.dict(os.environ, APP_ENVIRONMENT):
    import src.main  # noqa: F401
    from src.config import settings

if TEST_DATABASE_URL:
    assert settings.DATABASE_URL == TEST_DATABASE_URL
    assert "test" in TEST_DATABASE_URL.rpartition("/")[2]

MIGRATION = (
    Path(__file__).parents[2]
    / "alembic"
    / "versions"
    / "b8e5d2a9f473_add_discussion_scores.py"
)


@pytest.fixture(scope="session")
def rubric() -> SimpleNamespace:
    """The first version, from the migration that saves it."""
    spec = importlib.util.spec_from_file_location("scores_migration", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return SimpleNamespace(
        competencies=module.COMPETENCIES, not_scored=module.NOT_SCORED, version=1
    )
