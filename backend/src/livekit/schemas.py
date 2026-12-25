from datetime import datetime

from pydantic import BaseModel

from src.livekit.constants import EgressState


class EgressReport(BaseModel):
    """What LiveKit says about one recording."""

    provider_id: str
    room: str
    state: EgressState
    key: str | None = None
    duration_ms: int | None = None
    size: int | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None


class RoomWebhook(BaseModel):
    event: str
    room: str = ""
    egress: EgressReport | None = None


class S3Target(BaseModel):
    """Private storage that LiveKit writes a recording to."""

    endpoint: str
    region: str
    bucket: str
    access_key: str
    secret: str
