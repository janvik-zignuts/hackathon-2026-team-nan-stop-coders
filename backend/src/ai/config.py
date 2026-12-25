from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AISettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Empty means that AI tasks fail with a clear code, so the app still runs without it
    OPEN_AI_API_KEY: SecretStr = SecretStr("")
    OPEN_AI_MODEL: str = "gpt-6.2-sol"


ai_settings = AISettings()
