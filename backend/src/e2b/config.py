from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class E2BSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Empty means that code is not run: candidates get a clear message, and a person
    # marks code answers. The app still works without it
    E2B_API_KEY: SecretStr = SecretStr("")
    # True after scripts/build_code_kits.py. Without the kits there is only Python and
    # JavaScript for code in work tasks, and no projects
    E2B_KITS_READY: bool = False
    # Projects that are open in a preview at the same time. With the places of the worker
    # this stays at the 10 computers of the free plan
    E2B_MAX_PREVIEWS: int = Field(default=3, ge=0)

    @property
    def is_configured(self) -> bool:
        return bool(self.E2B_API_KEY.get_secret_value().strip())

    @property
    def has_kits(self) -> bool:
        return self.is_configured and self.E2B_KITS_READY


e2b_settings = E2BSettings()
