"""Settings of the proctor worker, read from the same .env as the API."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    LIVEKIT_URL: str = ""
    LIVEKIT_API_KEY: str = ""
    LIVEKIT_API_SECRET: SecretStr = SecretStr("")
    REDIS_URL: SecretStr = SecretStr("")
    BACKEND_INTERNAL_URL: str = "http://localhost:8000"
    INTERNAL_SERVICE_TOKEN: SecretStr = SecretStr("")

    # Interviews that one process watches at the same time
    PROCTOR_MAX_SESSIONS_PER_WORKER: int = Field(default=4, ge=1, le=50)
    # Pictures that are looked at each second
    PROCTOR_FPS: float = Field(default=3, gt=0, le=10)
    # The search for people and devices costs most, so it can run on every second or
    # third of these pictures
    PROCTOR_OBJECTS_EVERY: int = Field(default=2, ge=1, le=10)
    # The same kind of event is not noted again within this time
    PROCTOR_COOLDOWN_S: float = Field(default=30, ge=0)
    # Processor threads for one search
    PROCTOR_DETECTOR_THREADS: int = Field(default=2, ge=1, le=16)
    PROCTOR_MODELS_DIR: Path = Path("proctor_worker/models")


@lru_cache
def get_settings() -> WorkerSettings:
    return WorkerSettings()
