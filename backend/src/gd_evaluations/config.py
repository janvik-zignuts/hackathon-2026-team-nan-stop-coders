from pydantic_settings import BaseSettings, SettingsConfigDict

from src.ai.config import ai_settings


class ScoringSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # For scoring group discussions. Empty means OPEN_AI_MODEL
    GD_SCORING_MODEL: str = ""

    @property
    def model(self) -> str:
        return self.GD_SCORING_MODEL.strip() or ai_settings.OPEN_AI_MODEL


scoring_settings = ScoringSettings()
