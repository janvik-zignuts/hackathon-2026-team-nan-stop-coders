from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from src.discussion_topics.constants import (
    DEFAULT_MINUTES,
    Level,
    TopicOwner,
    WorkField,
)
from voice_agent.contract import TopicCategory

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=5, max_length=200)
]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=3000)]
Minutes = Annotated[int, Field(ge=5, le=60)]


class TopicCreate(BaseModel):
    title: Title = Field(examples=["Should every job allow remote work?"])
    description: Description = Field(default="", description="Background for the group")
    field: WorkField | None = Field(
        default=None, description="Null: fits every field of work"
    )
    category: TopicCategory | None = None
    level: Level = Level.MEDIUM
    minutes: Minutes = DEFAULT_MINUTES


class TopicUpdate(BaseModel):
    """Send only what changes."""

    title: Title | None = None
    description: Description | None = None
    field: WorkField | None = Field(
        default=None, description="Null: fits every field of work"
    )
    category: TopicCategory | None = None
    level: Level | None = None
    minutes: Minutes | None = None

    @field_validator("title", "description", "level", "minutes", mode="before")
    @classmethod
    def _not_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Must not be null.")
        return value


class TopicRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    field: WorkField | None = Field(description="Null: fits every field of work")
    category: TopicCategory | None
    level: Level
    minutes: int
    created_at: datetime


class AvailableTopic(TopicRead):
    """A topic that one organisation can use."""

    owner: TopicOwner = Field(description="Only `own` topics can be changed")
