import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import AsyncEngine, async_engine_from_config

from alembic import context
from src.ai import models as ai_models  # noqa: F401
from src.ai_interviewers import models as ai_interviewers_models  # noqa: F401
from src.attempts import models as attempts_models  # noqa: F401
from src.audit import models as audit_models  # noqa: F401
from src.auth import models as auth_models  # noqa: F401
from src.background_jobs import models as background_jobs_models  # noqa: F401
from src.billing import models as billing_models  # noqa: F401
from src.campaigns import models as campaigns_models  # noqa: F401
from src.candidate_portal import models as candidate_portal_models  # noqa: F401
from src.candidates import models as candidates_models  # noqa: F401
from src.code_runs import models as code_run_models  # noqa: F401
from src.config import settings
from src.direct_candidates import models as direct_candidates_models  # noqa: F401
from src.discussion_topics import models as discussion_topics_models  # noqa: F401
from src.files import models as files_models  # noqa: F401
from src.gd_evaluations import models as gd_evaluations_models  # noqa: F401
from src.interview_stations import models as interview_stations_models  # noqa: F401
from src.interviews import models as interviews_models  # noqa: F401
from src.jobs import models as jobs_models  # noqa: F401
from src.live_view import models as live_view_models  # noqa: F401
from src.messages import models as messages_models  # noqa: F401
from src.models import Base
from src.organisations import models as organisations_models  # noqa: F401
from src.proctoring import models as proctoring_models  # noqa: F401
from src.projects import models as projects_models  # noqa: F401
from src.questions import models as questions_models  # noqa: F401
from src.recordings import models as recordings_models  # noqa: F401
from src.reports import models as reports_models  # noqa: F401
from src.reviews import models as reviews_models  # noqa: F401
from src.templates import models as templates_models  # noqa: F401
from src.voice_interviews import models as voice_interviews_models  # noqa: F401
from src.work_tasks import models as work_tasks_models  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# A new domain needs its models imported above, or Alembic cannot see its tables
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable: AsyncEngine = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
