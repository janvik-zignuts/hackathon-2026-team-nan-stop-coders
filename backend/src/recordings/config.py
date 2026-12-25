from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RecordingSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # false turns recording off everywhere, whatever an invitation says
    RECORDING_ENABLED: bool = False
    RECORDING_AUDIO_KBPS: int = Field(default=32, ge=16, le=128)
    RECORDING_VIDEO_HEIGHT: int = Field(default=360, ge=240, le=1080)
    RECORDING_VIDEO_KBPS: int = Field(default=900, ge=200, le=5000)
    # For organisations that have not chosen their own
    RECORDING_RETENTION_DAYS: int = Field(default=30, ge=1, le=365)
    FFMPEG_PATH: str = "ffmpeg"
    # Looks for a second voice after the interview. deepgram costs money for each call
    SPEAKER_ANALYSIS: Literal["off", "deepgram"] = "off"


recording_settings = RecordingSettings()
