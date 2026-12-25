"""Tests and opens the projects of candidates in a sandbox at E2B."""

import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from src.attempts.models import Attempt
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns.models import CampaignStep
from src.candidates.models import Application
from src.code_runs.constants import MAX_TRIES
from src.database import async_session_factory
from src.e2b import client as e2b_client
from src.e2b.exceptions import E2BError
from src.models import generate_id
from src.projects import service, utils
from src.projects.constants import (
    KITS,
    LOG_FILE,
    MAX_REPORT_LENGTH,
    PREVIEW_KINDS,
    PREVIEW_LIFETIME,
    PREVIEW_START_SECONDS,
    PROJECT_FOLDER,
    START_SECONDS,
    TEST_SECONDS,
    ProjectKit,
    ProjectMessage,
    RunKind,
)
from src.projects.models import ProjectRun
from src.work_tasks.models import WorkSubmission


@dataclass
class TestOutcome:
    __test__ = False

    results: list[dict[str, Any]] = field(default_factory=list)
    # Only when there are no results
    output: str = ""


@dataclass
class Preview:
    sandbox_id: str | None = None
    url: str | None = None
    output: str = ""


def _place(files: Mapping[str, str]) -> dict[str, str]:
    return {f"{PROJECT_FOLDER}/{path}": content for path, content in files.items()}


async def run_tests(kit: ProjectKit, files: Mapping[str, str]) -> TestOutcome:
    """Run every test of a project. Raises `E2BError` when E2B does not work."""
    about = KITS[kit]
    # A new name each time, so the project cannot write it in advance
    report = f"/tmp/report-{generate_id()}"
    command = about.test_command.format(report=report)
    limited = (
        f"timeout -k 2 {TEST_SECONDS} bash -c {shlex.quote(command)} "
        "2>&1 | tail -c 20000; exit ${PIPESTATUS[0]}"
    )
    async with e2b_client.open_sandbox(
        about.template, START_SECONDS + TEST_SECONDS
    ) as sandbox:
        await sandbox.write_all(_place(files))
        answer = await sandbox.run(
            limited, folder=PROJECT_FOLDER, seconds=TEST_SECONDS + 10
        )
        if answer is None or answer.exit_code in (124, 137):
            return TestOutcome(output=ProjectMessage.TOO_SLOW)
        size = await sandbox.run(
            f"stat -c %s {report}", folder=PROJECT_FOLDER, seconds=10
        )
        text = None
        if size and size.exit_code == 0 and int(size.stdout) <= MAX_REPORT_LENGTH:
            text = await sandbox.read(report)
    results = utils.read_report(kit, text or "")
    return TestOutcome(
        results, "" if results else utils.shorten_log(answer.stdout + answer.stderr)
    )


async def open_preview(
    kit: ProjectKit,
    files: Mapping[str, str],
    *,
    sandbox_id: str | None = None,
    old_paths: Sequence[str] = (),
) -> Preview:
    """Start the program of a project, or update the one that is already open."""
    about = KITS[kit]
    lifetime = int(PREVIEW_LIFETIME.total_seconds())
    sandbox = (
        await e2b_client.find_sandbox(sandbox_id, lifetime) if sandbox_id else None
    )
    is_new = sandbox is None
    if sandbox is None:
        sandbox = await e2b_client.create_sandbox(
            about.template, lifetime, is_public=True
        )
    try:
        if removed := set(old_paths) - files.keys():
            names = " ".join(shlex.quote(path) for path in sorted(removed))
            await sandbox.run(f"rm -f -- {names}", folder=PROJECT_FOLDER, seconds=10)
        await sandbox.write_all(_place(files))
        if is_new:
            await sandbox.run(
                f"setsid nohup bash -c {shlex.quote(about.start_command)} "
                f"> {LOG_FILE} 2>&1 < /dev/null &",
                folder=PROJECT_FOLDER,
                seconds=10,
            )
        wait = PREVIEW_START_SECONDS if is_new else PREVIEW_START_SECONDS // 3
        # Any answer is enough, also an error page of the program itself
        ready = await sandbox.run(
            f"for _ in $(seq {wait * 2}); do curl -s -m 5 -o /dev/null "
            f"http://localhost:{about.port}/ && exit 0; sleep 0.5; done; "
            f"tail -c 8000 {LOG_FILE}; exit 1",
            folder=PROJECT_FOLDER,
            seconds=wait * 3,
        )
    except Exception:
        if is_new:
            await e2b_client.remove_sandbox(sandbox.id)
        raise
    if ready is not None and ready.exit_code == 0:
        return Preview(sandbox.id, sandbox.find_url(about.port))
    # The next try starts with a new computer
    await e2b_client.remove_sandbox(sandbox.id)
    return Preview(output=utils.shorten_log(ready.stdout if ready else ""))


async def run_project(job: BackgroundJob) -> None:
    """Test or open what is saved, while someone waits."""
    async with async_session_factory() as session:
        row = (
            await session.execute(
                select(ProjectRun, CampaignStep.content, WorkSubmission.project_files)
                .join(Attempt, Attempt.id == ProjectRun.attempt_id)
                .join(CampaignStep, CampaignStep.id == Attempt.step_id)
                .join(Application, Application.id == Attempt.application_id)
                .join(WorkSubmission, WorkSubmission.attempt_id == Attempt.id)
                .where(
                    ProjectRun.id == job.subject_id,
                    ProjectRun.finished_at.is_(None),
                    ProjectRun.deleted_at.is_(None),
                    Attempt.deleted_at.is_(None),
                    WorkSubmission.deleted_at.is_(None),
                    Application.organisation_id == job.organisation_id,
                    Application.deleted_at.is_(None),
                    Application.withdrawn_at.is_(None),
                )
            )
        ).one_or_none()
        if row is None:
            return
        run, content, saved = row
        project = content.get("project")
        if not project or not saved:
            return
        is_preview = run.kind in PREVIEW_KINDS
        earlier = (
            await service.find_open_preview(session, run.attempt_id, RunKind(run.kind))
            if is_preview
            else None
        )
    kit, files = ProjectKit(project["kit"]), utils.as_files(saved)
    outcome, preview = TestOutcome(), Preview()
    tries = 0
    while True:
        tries += 1
        try:
            if is_preview:
                preview = await open_preview(
                    kit,
                    files,
                    sandbox_id=earlier.sandbox_id if earlier else None,
                    old_paths=(earlier.paths or []) if earlier else [],
                )
            else:
                outcome = await run_tests(kit, files)
        except E2BError as exc:
            if not exc.can_retry or tries >= MAX_TRIES:
                # The normal delay of a job is too long while someone waits
                raise JobFailedError(exc.code) from exc
        else:
            break

    async with async_session_factory() as session:
        saved_run = await session.scalar(
            select(ProjectRun)
            .where(ProjectRun.id == run.id, ProjectRun.deleted_at.is_(None))
            .with_for_update()
        )
        if saved_run is not None:
            now = datetime.now(UTC)
            saved_run.finished_at = now
            saved_run.mark_updated(None)
            if is_preview:
                saved_run.output = preview.output
                saved_run.sandbox_id = preview.sandbox_id
                saved_run.url = preview.url
                if preview.sandbox_id:
                    saved_run.paths = list(files)
                    saved_run.expires_at = now + PREVIEW_LIFETIME
            else:
                saved_run.results = outcome.results
                saved_run.output = outcome.output
            await session.commit()
    if saved_run is None and preview.sandbox_id:
        # The person's data was removed in the meantime
        await e2b_client.remove_sandbox(preview.sandbox_id)


async def close_preview(attempt_id: str) -> None:
    """After submitting, so that the next candidate can open one."""
    async with async_session_factory() as session:
        run = await service.find_open_preview(session, attempt_id, RunKind.PREVIEW)
        if run is None or run.sandbox_id is None:
            return
        sandbox_id = run.sandbox_id
        run.expires_at = datetime.now(UTC)
        run.mark_updated(None)
        await session.commit()
    await e2b_client.remove_sandbox(sandbox_id)
