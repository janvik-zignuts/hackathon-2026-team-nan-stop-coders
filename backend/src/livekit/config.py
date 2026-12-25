from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class LiveKitSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Empty means that voice calls cannot start, so the app still runs without LiveKit
    LIVEKIT_URL: str = ""
    LIVEKIT_API_KEY: str = ""
    LIVEKIT_API_SECRET: SecretStr = SecretStr("")
    # The voice agent registers with this name, so it joins only the rooms we send it to
    LIVEKIT_AGENT_NAME: str = "verviq-interviewer"


livekit_settings = LiveKitSettings()
