from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DeepgramSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # The same key as the voice agent. Only used when SPEAKER_ANALYSIS=deepgram
    DEEPGRAM_API_KEY: SecretStr = SecretStr("")
    DEEPGRAM_DIARIZATION_MODEL: str = "nova-3"


deepgram_settings = DeepgramSettings()
