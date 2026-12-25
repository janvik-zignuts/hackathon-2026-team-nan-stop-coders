"""The only place that calls Brevo."""

import httpx

from src.email.config import email_settings
from src.email.constants import (
    BREVO_SEND_URL,
    FALLBACK_SENDER_NAME,
    TIMEOUT_SECONDS,
)
from src.email.exceptions import EmailNotSentError

_http = httpx.AsyncClient(timeout=TIMEOUT_SECONDS)


async def send(*, to: str, subject: str, html: str) -> None:
    """Send one email. It is not retried, because a retry could send it twice."""
    api_key = email_settings.EMAIL_API_KEY.get_secret_value()
    if not api_key or not email_settings.EMAIL_SENDER_ADDRESS:
        raise EmailNotSentError("email is not configured")
    try:
        response = await _http.post(
            BREVO_SEND_URL,
            headers={"api-key": api_key},
            json={
                "sender": {
                    "name": email_settings.EMAIL_SENDER_NAME or FALLBACK_SENDER_NAME,
                    "email": email_settings.EMAIL_SENDER_ADDRESS,
                },
                "to": [{"email": to}],
                "subject": subject,
                "htmlContent": html,
            },
        )
    except httpx.HTTPError as exc:
        raise EmailNotSentError(type(exc).__name__) from exc
    if not response.is_success:
        # The answer's text is left out, because it can repeat what was sent
        raise EmailNotSentError(f"Brevo answered {response.status_code}")


async def close() -> None:
    await _http.aclose()
