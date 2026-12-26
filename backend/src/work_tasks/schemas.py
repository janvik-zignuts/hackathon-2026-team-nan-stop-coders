from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field, field_validator

from src.attempts.constants import MAX_CODE_LENGTH, MAX_TEXT_LENGTH, AttemptState
from src.projects.schemas import ProjectFile, ProjectFiles, ProjectTask
from src.questions.constants import CodeLanguage
from src.questions.schemas import CodeTest
from src.rounds.constants import MAX_CODE_PROBLEMS, FileType, SubmitAs
from src.work_tasks.constants import MAX_FILES, MAX_LINK_LENGTH, WorkTaskMessage


def _remove_null_characters(value: str) -> str:
    # PostgreSQL cannot store them
    return value.replace("\x00", "")


def _check_link(value: str) -> str:
    value = value.strip()
    # The team opens it, so nothing but a web page
    if value and (
        not value.lower().startswith(("https://", "http://"))
        or any(char.isspace() or not char.isprintable() for char in value)
        or "." not in value.partition("://")[2].partition("/")[0]
    ):
        raise ValueError(WorkTaskMessage.LINK_NOT_VALID)
    return value


SafeText = Annotated[str, AfterValidator(_remove_null_characters)]


class CodeAnswer(BaseModel):
    """The code for one problem."""

    problem: int = Field(ge=1, le=MAX_CODE_PROBLEMS, description="From `code_tasks`")
    language: CodeLanguage
    code: SafeText = Field(default="", max_length=MAX_CODE_LENGTH)


class WorkSave(BaseModel):
    """Everything that is written so far. It replaces what was saved before."""

    text: SafeText = Field(default="", max_length=MAX_TEXT_LENGTH)
    link: Annotated[str, AfterValidator(_check_link)] = Field(
        default="", max_length=MAX_LINK_LENGTH, description="A full web address"
    )
    code_answers: list[CodeAnswer] = Field(
        default=[],
        max_length=MAX_CODE_PROBLEMS,
        description="Only with `code`: one for each problem that was started",
    )
    project_files: ProjectFiles = Field(
        default=[], description="Every file of the project, also the unchanged ones"
    )

    @field_validator("code_answers")
    @classmethod
    def _one_for_each_problem(cls, values: list[CodeAnswer]) -> list[CodeAnswer]:
        if len({row.problem for row in values}) != len(values):
            raise ValueError(WorkTaskMessage.PROBLEM_TWICE)
        return values


class WorkFileRead(BaseModel):
    id: str
    filename: str
    mime_type: str
    size: int = Field(description="In bytes")


class WorkRead(BaseModel):
    """What was handed in."""

    text: str
    link: str
    code_answers: list[CodeAnswer] = Field(
        description="By problem. Problems without code are left out"
    )
    files: list[WorkFileRead] = Field(description="Oldest first")
    project_files: list[ProjectFile]
    saved_at: datetime | None = Field(description="Null when nothing was written")


class CodeTask(BaseModel):
    """One coding problem, to write and run code. Never the hidden tests."""

    problem: int = Field(description="From 1. Send it with the code and with each run")
    title: str = Field(description="Can be empty")
    description: str = Field(
        description="Plain text. Empty: `brief` says what to write"
    )
    languages: list[CodeLanguage] = Field(description="Offer only these")
    can_run: list[CodeLanguage] = Field(
        description="The languages that can run right now. Hide the run buttons for the "
        "others: that code can still be handed in"
    )
    starter: dict[str, str] = Field(
        description="First code for each language. Show it until the "
        "problem has code in `work.code_answers`. "
        "Can be empty"
    )
    sample_tests: list[CodeTest] = Field(
        description="Examples. When empty, only own input can be run"
    )


class WorkTaskRead(BaseModel):
    attempt_id: str
    state: AttemptState
    brief: str = Field(description="Plain text. Empty after submitting")
    submit_as: list[SubmitAs] = Field(description="Show only these. Any one is enough")
    file_types: list[FileType]
    accepted_extensions: list[str] = Field(
        description="For the file picker, such as `.pdf`"
    )
    code_tasks: list[CodeTask] = Field(
        description="1 to 3 problems when `submit_as` has `code`, else empty. Run the code "
        "with `POST /candidate/attempts/{attempt_id}/run`. Empty after submitting"
    )
    project: ProjectTask | None = Field(
        description="Only when `submit_as` has `project`. Null after submitting"
    )
    attachments: list[WorkFileRead] = Field(
        description="Files that HR gives to the candidate. Download one with `GET "
        "/candidate/attempts/{attempt_id}/attachments/{file_id}/link`. Empty after "
        "submitting"
    )
    max_files: int = MAX_FILES
    work: WorkRead
    server_now: datetime
    deadline_at: datetime


class WorkSaved(BaseModel):
    saved_at: datetime
