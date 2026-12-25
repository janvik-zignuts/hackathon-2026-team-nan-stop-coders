from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class EmailSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Empty means that no email is sent, so the app still runs without a Brevo account
    EMAIL_API_KEY: SecretStr = SecretStr("")
    EMAIL_SENDER_ADDRESS: str = ""
    EMAIL_SENDER_NAME: str = ""


email_settings = EmailSettings()
