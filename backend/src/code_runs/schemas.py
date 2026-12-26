from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from src.attempts.constants import MAX_CODE_LENGTH
from src.code_runs.constants import MAX_CUSTOM_INPUT, RunStatus, TestStatus
from src.questions.constants import CodeLanguage
from src.rounds.constants import MAX_CODE_PROBLEMS


def _remove_null_characters(value: str) -> str:
    # PostgreSQL cannot store them
    return value.replace("\x00", "")


SafeText = Annotated[str, AfterValidator(_remove_null_characters)]


# For the candidate


class RunRequest(BaseModel):
    problem: int = Field(
        default=1, ge=1, le=MAX_CODE_PROBLEMS, description="From `code_tasks`"
    )
    language: CodeLanguage
    code: SafeText = Field(min_length=1, max_length=MAX_CODE_LENGTH)
    custom_input: SafeText | None = Field(
        default=None,
        max_length=MAX_CUSTOM_INPUT,
        description="The candidate's own input, which can be empty text. Null: the "
        "examples are used",
    )


class RunResult(BaseModel):
    input: str
    expected: str | None = Field(description="Null for the candidate's own input")
    output: str = Field(description="What the program printed, cut when very long")
    error: str = Field(description="Error text of the program, or empty")
    status: TestStatus
    passed: bool


class RunRead(BaseModel):
    id: str
    problem: int
    status: RunStatus = Field(
        description="`running`: load again every second. `failed`: offer to run again"
    )
    message: str = Field(description="Show this to the candidate")
    compile_error: str = Field(
        description="Only for Java and C++. Then `results` is empty"
    )
    results: list[RunResult] = Field(description="Empty until the status is `done`")


# For the team


class HiddenTestResult(BaseModel):
    number: int = Field(description="From 1")
    input: str
    expected: str
    output: str
    error: str
    status: TestStatus


class CodeResult(BaseModel):
    """The hidden tests, run once after the candidate submitted."""

    passed: int
    total: int
    compile_error: str
    note: str = Field(
        description="Only for older tests: AI about the quality of the code. Else empty"
    )
    tests: list[HiddenTestResult]


class ProblemResult(CodeResult):
    """The hidden tests of one coding problem of a work task."""

    problem: int = Field(description="From 1")
    title: str = Field(description="Can be empty")
