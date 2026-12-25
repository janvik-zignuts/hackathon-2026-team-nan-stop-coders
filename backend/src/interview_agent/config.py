from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class InterviewAgentSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Shared with the voice agent. Empty means that no agent gets in
    INTERNAL_SERVICE_TOKEN: SecretStr = SecretStr("")


interview_agent_settings = InterviewAgentSettings()
