import re
import unicodedata

from src.organisations.constants import SLUG_MAX_LENGTH


def slugify(name: str) -> str:
    """Turn a name into a short web address part: `Älpha & Co` becomes `alpha-co`."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    # One character can become several, so a long name may not fit the column any more.
    # Names in other scripts can leave nothing behind
    return slug[:SLUG_MAX_LENGTH].strip("-") or "organisation"
