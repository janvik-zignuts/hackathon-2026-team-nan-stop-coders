from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class StorageSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Empty means that uploads return 503, so the app still runs without Backblaze
    B2_ENDPOINT: str = ""
    B2_REGION: str = ""
    B2_KEY_ID: str = ""
    B2_APPLICATION_KEY: SecretStr = SecretStr("")
    B2_BUCKET: str = ""

    @property
    def is_configured(self) -> bool:
        return all(
            (
                self.B2_ENDPOINT,
                self.B2_REGION,
                self.B2_KEY_ID,
                self.B2_APPLICATION_KEY.get_secret_value(),
                self.B2_BUCKET,
            )
        )


storage_settings = StorageSettings()
