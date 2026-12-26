"""The small judge: which command to run, and whether an output is right."""

from typing import Any

from src.code_runs.constants import (
    BASIC_LANGUAGES,
    ERROR_FILE,
    INPUT_FILE,
    KILLED_CODE,
    MAX_ERROR_BYTES,
    MAX_FILE_KB,
    MAX_OUTPUT_BYTES,
    MAX_SHOWN,
    TOO_SLOW_CODE,
    Program,
    TestStatus,
)
from src.e2b.config import e2b_settings
from src.questions.constants import CodeLanguage
from src.rounds.constants import SubmitAs


def can_run(language: str) -> bool:
    if language in BASIC_LANGUAGES:
        return e2b_settings.is_configured
    return e2b_settings.has_kits


def list_problems(content: dict[str, Any]) -> list[dict[str, Any]]:
    """The coding problems of a work task, in order. Problem 1 is the first one.

    Empty when the task does not ask for code, or when only its brief says what to write.
    """
    if SubmitAs.CODE not in content.get("submit_as", []):
        return []
    if problems := content.get("code_tasks"):
        return list(problems)
    # Saved when a task could have only one
    old = content.get("code_task")
    return [{"title": "", "description": "", **old}] if old else []


def find_problem(content: dict[str, Any], number: int) -> dict[str, Any] | None:
    """One problem by its number. Empty when only the brief says what to write."""
    if SubmitAs.CODE not in content.get("submit_as", []):
        return None
    problems = list_problems(content) or [{}]
    return problems[number - 1] if 1 <= number <= len(problems) else None


def list_languages(problem: dict[str, Any]) -> list[CodeLanguage]:
    """The languages of a problem. HR can leave the choice open."""
    starter = problem.get("starter")
    return [language for language in CodeLanguage if not starter or language in starter]


def list_hidden_tests(content: dict[str, Any]) -> dict[int, list[dict[str, Any]]]:
    """The hidden tests by the number of their problem. Problems without any are left out."""
    return {
        number: problem["hidden_tests"]
        for number, problem in enumerate(list_problems(content), start=1)
        if problem.get("hidden_tests")
    }


def build_command(program: Program) -> str:
    """Run the program once, with limits. Only fixed text, nothing from a candidate."""
    return (
        f"ulimit -f {MAX_FILE_KB}; "
        f"timeout -k 1 {program.seconds} {program.command} "
        f"< {INPUT_FILE} 2> {ERROR_FILE} | head -c {MAX_OUTPUT_BYTES}; "
        "code=${PIPESTATUS[0]}; "
        f"head -c {MAX_ERROR_BYTES} {ERROR_FILE} >&2; "
        "exit $code"
    )


def shorten(text: str) -> str:
    text = text.replace("\x00", "")
    return text if len(text) <= MAX_SHOWN else f"{text[:MAX_SHOWN]}…"


def _normalise(text: str) -> list[str]:
    # Spaces at the end of a line, and empty lines at the end, do not matter
    return [line.rstrip() for line in text.rstrip().splitlines()]


def find_status(exit_code: int, output: str, expected: str | None) -> TestStatus:
    if exit_code in (TOO_SLOW_CODE, KILLED_CODE):
        return TestStatus.TOO_SLOW
    if exit_code != 0:
        return TestStatus.CRASHED
    if expected is None:
        return TestStatus.FINISHED
    if _normalise(output) == _normalise(expected):
        return TestStatus.PASSED
    return TestStatus.WRONG_OUTPUT
