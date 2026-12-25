from datetime import datetime

from pydantic import BaseModel, Field, SecretStr

from src.interview_stations.constants import MAX_LEVEL_DB, MIN_LEVEL_DB, StationState
from src.questions.constants import InterviewerRole
from src.voice_interviews.schemas import ConsentRead

# For the hiring team


class StationRead(BaseModel):
    role: InterviewerRole
    name: str = Field(description="Name of the AI interviewer")
    is_connected: bool = Field(description="Seen in the last 10 seconds")
    speech_db: float | None = Field(description="From the sound check")
    noise_db: float | None
    has_microphone: bool
    covered_by: InterviewerRole | None = Field(
        description="This computer speaks for it at the moment"
    )


class StationsRead(BaseModel):
    state: StationState
    is_ready: bool = Field(description="Nothing is missing, so Start is possible")
    waiting_for: list[str] = Field(
        description="Roles without a connected computer, then `microphone` and "
        "`consent`. While `paused`, this is why the interview waits"
    )
    stations: list[StationRead] = Field(description="In the order of the interviewers")
    suggested_microphone: InterviewerRole | None = Field(
        description="Best result of the sound check, or the middle computer. Null when "
        "no computer is connected"
    )


class MicrophoneChoice(BaseModel):
    role: InterviewerRole


class CoverChoice(BaseModel):
    by_role: InterviewerRole | None = Field(
        description="The computer that speaks for the lost one. Null: it speaks for "
        "itself again"
    )


class SessionStarted(BaseModel):
    session_id: str


# For the computers


class StationOpen(BaseModel):
    code: SecretStr = Field(max_length=20)


class StationClaim(StationOpen):
    role: InterviewerRole


class StationChoice(BaseModel):
    role: InterviewerRole
    name: str
    is_free: bool


class StationIntro(BaseModel):
    first_name: str = Field(description="Of the candidate")
    job_title: str
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    interviewers: list[StationChoice]


class StationStatus(BaseModel):
    """What one computer has to show and to do."""

    role: InterviewerRole
    name: str = Field(description="Name of the AI interviewer on this computer")
    first_name: str = Field(description="Of the candidate")
    job_title: str
    state: StationState
    waiting_for: list[str] = Field(description="As in `GET .../interview-stations`")
    is_microphone: bool
    plays: list[InterviewerRole] = Field(
        description="Play the sound of these interviewers and mute the others. Empty "
        "while another computer speaks for this one"
    )
    consent: ConsentRead | None = Field(
        description="Only on the microphone computer while an agreement is missing. Show "
        "it to the candidate"
    )
    server_now: datetime


class SoundCheck(BaseModel):
    """Measured on the computer itself. No sound is sent."""

    speech_db: float = Field(ge=MIN_LEVEL_DB, le=MAX_LEVEL_DB)
    noise_db: float = Field(ge=MIN_LEVEL_DB, le=MAX_LEVEL_DB)


class StationToken(BaseModel):
    session_id: str
    url: str = Field(description="LiveKit address")
    token: str = Field(description="Valid for 2 minutes, only to enter this room")
