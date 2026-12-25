from pydantic_settings import BaseSettings, SettingsConfigDict


class ProctoringServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Practice interviews are never proctored, which saves LiveKit minutes
    PROCTORING_HIRING_ONLY: bool = True


proctoring_settings = ProctoringServiceSettings()
