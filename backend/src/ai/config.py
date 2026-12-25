from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class AISettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "demo" makes no AI call: suggestions come from prepared templates, and written
    # answers wait for a person. The screens show that results are simulated
    AI_PROVIDER: Literal["openai", "demo"] = "openai"

    # Empty means that AI tasks fail with a clear code, so the app still runs without it
    OPEN_AI_API_KEY: SecretStr = SecretStr("")
    OPEN_AI_MODEL: str = "gpt-6.2-sol"
    # For reading resumes and job descriptions. Empty means OPEN_AI_MODEL
    EXTRACTION_OPEN_AI_MODEL: str = ""

    @property
    def extraction_model(self) -> str:
        return self.EXTRACTION_OPEN_AI_MODEL.strip() or self.OPEN_AI_MODEL


ai_settings = AISettings()
