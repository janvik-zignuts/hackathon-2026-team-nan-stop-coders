from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class RedisSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # It can hold a password. Empty means that no interview is proctored; everything else
    # works without Redis
    REDIS_URL: SecretStr = SecretStr("")


redis_settings = RedisSettings()
