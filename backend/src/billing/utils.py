import secrets
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from src.billing.config import billing_settings
from src.billing.constants import BUSINESS_TIMEZONE

# Without letters and digits that look alike, because people type it into a bank app
REFERENCE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def today() -> date:
    return datetime.now(UTC).astimezone(ZoneInfo(BUSINESS_TIMEZONE)).date()


def create_reference() -> str:
    return "VQ" + "".join(secrets.choice(REFERENCE_LETTERS) for _ in range(8))


def calculate_tax(price_minor: int, percent: int) -> int:
    """GST in paise, rounded half up, without floating point errors."""
    return (price_minor * percent + 50) // 100


def split_tax(tax_minor: int, buyer_state: str | None) -> tuple[int, int, int]:
    """Central, state and interstate GST.

    A buyer without billing details counts as from the seller's own state.
    """
    if buyer_state is None or buyer_state == billing_settings.seller_state:
        central = tax_minor // 2
        return central, tax_minor - central, 0
    return 0, 0, tax_minor


def invoice_series(prefix: str, day: date) -> str:
    """The financial year starts in April: `INV/26-27`."""
    first = day.year if day.month >= 4 else day.year - 1
    return f"{prefix}/{first % 100:02d}-{(first + 1) % 100:02d}"


def format_invoice_number(series: str, sequence: int) -> str:
    return f"{series}/{sequence:05d}"


def format_rupees(amount_minor: int) -> str:
    return f"₹{amount_minor / 100:,.2f}"
