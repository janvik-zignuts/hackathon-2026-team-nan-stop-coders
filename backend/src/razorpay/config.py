from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class RazorpaySettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Without both keys the payment page offers only a bank transfer or UPI
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: SecretStr = SecretStr("")
    # Must be the same as in the webhook settings of the Razorpay dashboard
    RAZORPAY_WEBHOOK_SECRET: SecretStr = SecretStr("")

    @property
    def is_configured(self) -> bool:
        return bool(self.RAZORPAY_KEY_ID and self.RAZORPAY_KEY_SECRET)


razorpay_settings = RazorpaySettings()
