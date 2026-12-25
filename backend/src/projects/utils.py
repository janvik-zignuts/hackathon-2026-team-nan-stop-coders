"""What goes into a sandbox, and what the results of the tests mean."""

import json
import re
from collections.abc import Collection, Mapping, Sequence
from typing import Any
from xml.etree import ElementTree

from src.e2b.config import e2b_settings
from src.projects.constants import KITS, MAX_ERROR, MAX_OUTPUT, MAX_RESULTS, ProjectKit
from src.projects.schemas import KitRead, ProjectFile

COLOURS = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def can_run() -> bool:
    return e2b_settings.has_kits


def read_kit(kit: ProjectKit) -> KitRead:
    about = KITS[kit]
    return KitRead(kit=kit, name=about.name, includes=about.includes, rules=about.rules)


def find_locked(kit: ProjectKit, paths: Collection[str]) -> str | None:
    """The first file that would replace one of the kit."""
    return next(
        (path for path in paths if re.search(KITS[kit].locked_files, path)), None
    )


def as_files(rows: Sequence[Mapping[str, Any]] | None) -> dict[str, str]:
    """Content by path, from the saved form."""
    return {row["path"]: row["content"] for row in rows or []}


def is_same_project(new: Mapping[str, Any], old: Mapping[str, Any]) -> bool:
    """Whether a check of the hidden tests of one also counts for the other."""
    return all(
        new.get(name) == old.get(name)
        for name in ("kit", "starter_files", "hidden_tests", "solution")
    )


def add_hidden_tests(
    kit: ProjectKit, files: Mapping[str, str], hidden_tests: Mapping[str, str]
) -> dict[str, str]:
    """The project with only the hidden tests, so own tests change nothing."""
    own = {
        path: content
        for path, content in files.items()
        if not re.search(KITS[kit].test_files, path)
    }
    return {**own, **hidden_tests}


def list_changed(
    starter: Mapping[str, str], files: Mapping[str, str]
) -> list[ProjectFile]:
    """What the candidate made, without the files they left as they were."""
    return [
        ProjectFile(path=path, content=content)
        for path, content in files.items()
        if content.strip() and content != starter.get(path)
    ]


def shorten(text: str, limit: int) -> str:
    text = COLOURS.sub("", text.replace("\x00", "")).strip()
    return text if len(text) <= limit else f"{text[:limit]}…"


def shorten_log(text: str) -> str:
    # The end of a log says what went wrong
    text = COLOURS.sub("", text.replace("\x00", "")).strip()
    return text if len(text) <= MAX_OUTPUT else f"…{text[-MAX_OUTPUT:]}"


def _build_result(name: str, passed: bool, error: str = "") -> dict[str, Any]:
    return {
        "name": shorten(name, 300),
        "passed": passed,
        "error": "" if passed else shorten(error, MAX_ERROR),
    }


def read_report(kit: ProjectKit, report: str) -> list[dict[str, Any]]:
    """One line for each test. Empty when the report cannot be read.

    A test file that could not be loaded counts as one test that failed. The report comes
    from a computer where the code of the candidate ran, so nothing in it is trusted.
    """
    try:
        rows = (
            _read_pytest(report) if kit == ProjectKit.PYTHON else _read_vitest(report)
        )
    except (ValueError, TypeError, AttributeError, ElementTree.ParseError):
        return []
    return rows[:MAX_RESULTS]


def _read_vitest(report: str) -> list[dict[str, Any]]:
    rows = []
    for file in json.loads(report).get("testResults") or []:
        tests = file.get("assertionResults") or []
        rows += [
            _build_result(
                str(test.get("fullName") or test.get("title") or "Test").strip(),
                test.get("status") == "passed",
                "\n".join(map(str, test.get("failureMessages") or [])),
            )
            for test in tests
        ]
        if not tests:
            name = str(file.get("name") or "").rpartition("/")[2]
            rows.append(_build_result(name, False, str(file.get("message") or "")))
    return rows


def _read_pytest(report: str) -> list[dict[str, Any]]:
    # Entities can make a small file grow without end, and pytest writes none
    if "<!DOCTYPE" in report or "<!ENTITY" in report:
        return []
    rows = []
    for test in ElementTree.fromstring(report).iter("testcase"):
        problem = next(
            (node for node in test if node.tag in ("failure", "error", "skipped")), None
        )
        error = "" if problem is None else problem.text or problem.get("message") or ""
        rows.append(_build_result(test.get("name") or "Test", problem is None, error))
    return rows


def count_passed(results: Sequence[Mapping[str, Any]]) -> int:
    return sum(bool(result["passed"]) for result in results)


def count_total(results: Sequence[Mapping[str, Any]], test_count: int | None) -> int:
    """A file that did not load hides how many tests it has, so the known number counts."""
    return max(len(results), test_count or 0)
