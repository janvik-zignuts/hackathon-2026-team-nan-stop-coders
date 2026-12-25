from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.billing.constants import STATES

GST_NUMBER_PATTERN = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"


class BillingSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # The company that sells Verviq, as printed on invoices
    BILLING_SELLER_NAME: str = "Verviq"
    BILLING_SELLER_ADDRESS: str = ""
    # Empty means that no GST is charged
    BILLING_GST_NUMBER: (
        Annotated[str, StringConstraints(pattern=GST_NUMBER_PATTERN)] | Literal[""]
    ) = ""
    BILLING_GST_PERCENT: int = Field(default=18, ge=0, le=100)
    BILLING_SERVICE_CODE: str = ""

    # Where customers can send a bank transfer or UPI. Shown on the payment page
    BILLING_BANK_ACCOUNT_NAME: str = ""
    BILLING_BANK_ACCOUNT_NUMBER: str = ""
    BILLING_BANK_IFSC: str = ""
    BILLING_UPI_ID: str = ""

    @model_validator(mode="after")
    def _known_state(self) -> "BillingSettings":
        if self.BILLING_GST_NUMBER and self.BILLING_GST_NUMBER[:2] not in STATES:
            raise ValueError("BILLING_GST_NUMBER must start with a state code.")
        return self

    @property
    def gst_percent(self) -> int:
        return self.BILLING_GST_PERCENT if self.BILLING_GST_NUMBER else 0

    @property
    def seller_state(self) -> str:
        """The first two digits of a GST number are the state."""
        return self.BILLING_GST_NUMBER[:2]


billing_settings = BillingSettings()
