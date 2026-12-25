from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from src.ai_interviewers.constants import Language, Voice
from src.questions.constants import InterviewerRole

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Instructions = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=10, max_length=5000)
]


class InterviewerDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: Name = Field(description="Name candidates see", examples=["Asha"])
    role: InterviewerRole
    voice: Voice
    language: Language = Language.ENGLISH_INDIA
    instructions: Instructions = Field(
        description="How to run the interview. Candidates never see it"
    )


class InterviewerUpdate(BaseModel):
    """Send only what changes. It changes the draft until you publish it."""

    name: Name | None = None
    role: InterviewerRole | None = None
    voice: Voice | None = None
    language: Language | None = None
    instructions: Instructions | None = None

    @field_validator("*", mode="before")
    @classmethod
    def _not_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Must not be null.")
        return value


class InterviewerRead(BaseModel):
    id: str
    draft: InterviewerDetails = Field(description="The values you edit and preview")
    published: InterviewerDetails | None = Field(
        description="The values in use; null when it was never published"
    )
    has_changes: bool = Field(description="True: the draft is not published yet")
    version: int = Field(description="0 when it was never published")
    published_at: datetime | None
    updated_at: datetime


class InterviewerList(BaseModel):
    items: list[InterviewerRead]
