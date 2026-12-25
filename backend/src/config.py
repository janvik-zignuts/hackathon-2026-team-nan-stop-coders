from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    PROJECT_NAME: str = "Hackathon API"
    API_V1_PREFIX: str = "/api/v1"
    # Adds the /dev routes, which need no login. Never true in production
    DEBUG: bool = False

    DATABASE_URL: str
    # Signs login tokens. A short key could be guessed, so it stops startup
    SECRET_KEY: SecretStr = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = True

    # Shared with the voice agent. Empty means that every /internal request is refused
    INTERNAL_SERVICE_TOKEN: SecretStr = SecretStr("")

    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
