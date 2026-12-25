import re
from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    model_validator,
)

from src.code_runs.constants import RunStatus
from src.projects.constants import (
    KITS,
    MAX_FILE_LENGTH,
    MAX_HIDDEN_FILES,
    MAX_PATH_LENGTH,
    MAX_PROJECT_FILES,
    MAX_PROJECT_LENGTH,
    ProjectKit,
    ProjectMessage,
)

# Folders and names without spaces. No part can start with a dot, so never `..`
PATH = re.compile(r"[\w-][\w.-]*(/[\w-][\w.-]*)*", re.ASCII)


def _check_path(value: str) -> str:
    value = value.strip()
    if not PATH.fullmatch(value):
        raise ValueError(ProjectMessage.PATH_NOT_VALID)
    return value


def _remove_null_characters(value: str) -> str:
    # PostgreSQL cannot store them
    return value.replace("\x00", "")


class ProjectFile(BaseModel):
    path: Annotated[
        str,
        StringConstraints(max_length=MAX_PATH_LENGTH),
        AfterValidator(_check_path),
    ] = Field(description="From the main folder", examples=["src/App.jsx"])
    content: Annotated[
        str,
        StringConstraints(max_length=MAX_FILE_LENGTH),
        AfterValidator(_remove_null_characters),
    ]


def _check_files(files: list[ProjectFile]) -> list[ProjectFile]:
    # `App.jsx` and `app.jsx` are the same file on many computers
    if len({file.path.casefold() for file in files}) != len(files):
        raise ValueError(ProjectMessage.SAME_PATH)
    if sum(len(file.content) for file in files) > MAX_PROJECT_LENGTH:
        raise ValueError(ProjectMessage.TOO_LARGE)
    return files


ProjectFiles = Annotated[
    list[ProjectFile],
    Field(max_length=MAX_PROJECT_FILES),
    AfterValidator(_check_files),
]


class ProjectContent(BaseModel):
    """What HR prepares for a project."""

    kit: ProjectKit
    starter_files: ProjectFiles = Field(
        description="What the candidate starts with, also the tests they may see"
    )
    hidden_tests: Annotated[ProjectFiles, Field(max_length=MAX_HIDDEN_FILES)] = Field(
        description="Added after submitting. Never shown to the candidate"
    )
    solution: ProjectFiles = Field(
        default=[],
        description="One right answer, for the team. Never shown to the candidate",
    )
    test_count: int | None = Field(
        default=None,
        description="Set by the server: how many hidden tests a right solution passed. "
        "Null: not checked, or the check failed. What you send is ignored",
    )
    check_problems: list[str] = Field(
        default=[],
        description="Set by the server: what the last check found. Empty when it was "
        "fine, or when the files changed after it. What you send is ignored",
    )

    @model_validator(mode="after")
    def _check(self) -> Self:
        kit = KITS[self.kit]
        for file in [*self.starter_files, *self.hidden_tests, *self.solution]:
            if re.search(kit.locked_files, file.path):
                raise ValueError(ProjectMessage.LOCKED.format(path=file.path))
        if self.hidden_tests and not any(
            re.search(kit.test_files, file.path) for file in self.hidden_tests
        ):
            raise ValueError(ProjectMessage.NO_TEST_FILE)
        return self


class KitRead(BaseModel):
    kit: ProjectKit
    name: str
    includes: str = Field(description="What is installed", examples=["React and Vite"])
    rules: str = Field(description="Which files it expects")


class KitList(BaseModel):
    items: list[KitRead]
    can_run: bool = Field(
        description="False while projects cannot run here. Do not offer them then"
    )


class TestResult(BaseModel):
    __test__ = False

    name: str
    passed: bool
    error: str = Field(description="Empty when it passed")


class ProjectRunRead(BaseModel):
    id: str
    status: RunStatus = Field(
        description="`running`: load again every second. `failed`: offer to try again"
    )
    message: str = Field(description="Show this")
    results: list[TestResult] = Field(description="Only for tests")
    output: str = Field(
        description="What the program printed, when it did not start or the tests did "
        "not run"
    )
    url: str | None = Field(
        description="Only for a preview: show it in a frame. It ends at `expires_at`"
    )
    expires_at: datetime | None = Field(
        description="Start the preview again before this to keep it open"
    )


class ProjectResult(BaseModel):
    """The hidden tests, run once after the candidate submitted."""

    passed: int
    total: int
    tests: list[TestResult]
    output: str


# For the candidate


class ProjectTask(BaseModel):
    kit: KitRead
    starter_files: list[ProjectFile] = Field(
        description="Show these while `work.project_files` is empty"
    )
    can_run: bool = Field(description="False: hide the buttons for tests and preview")


# What the AI returns


class SuggestedProjectFile(BaseModel):
    path: str
    content: str


class SuggestedProject(BaseModel):
    kit: ProjectKit
    starter_files: list[SuggestedProjectFile]
    hidden_tests: list[SuggestedProjectFile]
    solution: list[SuggestedProjectFile]
