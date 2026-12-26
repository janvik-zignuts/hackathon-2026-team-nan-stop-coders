from datetime import datetime
from typing import Annotated, Self
from zoneinfo import ZoneInfo

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    Field,
    model_validator,
)

from src.messages.constants import MessageStatus, MessageTemplate


def _check_time_zone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (KeyError, ValueError) as exc:
        raise ValueError("Must be a timezone such as Asia/Kolkata.") from exc
    return value


TimeZoneName = Annotated[
    str,
    Field(min_length=1, max_length=64, examples=["Asia/Kolkata"]),
    AfterValidator(_check_time_zone),
]


class MessageRead(BaseModel):
    id: str
    application_id: str
    campaign_id: str | None = Field(
        description="Null for a person who was added without a campaign"
    )
    candidate_name: str
    template: MessageTemplate
    to_email: str = Field(description="Empty after the person's data was deleted")
    subject: str
    body: str = Field(
        description="Plain text. `[personal link]`, `[interview link]` and "
        "`[interview code]` stand where the email had the real ones"
    )
    status: MessageStatus = Field(
        description="`queued` waits for the worker. `simulated` means that email is not "
        "set up, so nothing was sent. All except `sent` can be sent again"
    )
    created_at: datetime
    sent_at: datetime | None = Field(description="When the email service accepted it")


class PersonalLink(BaseModel):
    url: str = Field(
        description="Opens this person's page. It is shown once and cannot be read "
        "again. Share it only with this person"
    )
    expires_at: datetime


class MessagePreviewRequest(BaseModel):
    template: MessageTemplate
    starts_at: AwareDatetime | None = Field(
        default=None,
        description="Interview time, for `interview_invite` and `new_time`",
    )
    ends_at: AwareDatetime | None = Field(default=None, description="End of that time")
    time_zone: TimeZoneName | None = Field(
        default=None, description="Timezone the candidate reads the times in"
    )

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValueError("The end must be after the start.")
        return self


class MessagePreview(BaseModel):
    subject: str
    body: str = Field(
        description="Can be edited and sent back. While an in-person invitation is "
        "active, `interview_invite` and `new_time` show the text with the time and "
        "place, because that is what is sent. Keep `[personal link]`; if it is "
        "removed from a message that needs the link, the link is added at the end"
    )
