from datetime import datetime

from pydantic import BaseModel, Field

from src.live_view.constants import EndReason


class LiveInterview(BaseModel):
    session_id: str
    application_id: str
    candidate_name: str
    job_title: str
    started_at: datetime | None
    is_in_discussion: bool = Field(description="The group discussion is going on")
    is_proctored: bool
    watched_by: list[str] = Field(description="Names of the people who watch now")


class LiveInterviewList(BaseModel):
    items: list[LiveInterview]


class LiveView(BaseModel):
    viewing_id: str
    url: str = Field(description="LiveKit address")
    token: str = Field(
        description="Valid for 2 minutes, only for this room, and only for watching"
    )
    confirm_every_seconds: int
    has_camera: bool = Field(
        description="False: there is only sound, because neither a video recording nor "
        "camera checks need the camera"
    )
    is_in_discussion: bool
    started_at: datetime | None
    ends_at: datetime = Field(
        description="Without pauses. The timer in the room, every 10 seconds, is exact"
    )


class ViewingRead(BaseModel):
    id: str
    user_name: str
    started_at: datetime
    ended_at: datetime | None = Field(description="Null while they watch")
    end_reason: EndReason | None


class ViewingList(BaseModel):
    items: list[ViewingRead]
