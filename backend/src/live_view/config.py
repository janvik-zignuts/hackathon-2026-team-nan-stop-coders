from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LiveViewSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # People of the hiring team who can watch one interview at the same time. 0: nobody,
    # and candidates are not told about it
    LIVE_VIEW_MAX_VIEWERS: int = Field(default=1, ge=0, le=5)


live_view_settings = LiveViewSettings()
