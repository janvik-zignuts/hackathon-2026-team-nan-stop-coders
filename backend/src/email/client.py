"""The only place that calls Brevo."""

from datetime import timedelta

import httpx
from fastapi import status

from src.email.config import email_settings
from src.email.constants import (
    BREVO_SEND_URL,
    DUPLICATE_CODES,
    FALLBACK_SENDER_NAME,
    MAX_WAIT,
    MIN_WAIT,
    NO_EMAILS_LEFT_CODE,
    NO_EMAILS_LEFT_WAIT,
    RESET_HEADER,
    TIMEOUT_SECONDS,
)
from src.email.exceptions import EmailNotSentError

_http = httpx.AsyncClient(timeout=TIMEOUT_SECONDS)


async def send(
    *, to: str, subject: str, html: str, text: str, idempotency_key: str | None = None
) -> None:
    """Send one email. `text` is for apps that show no HTML. The caller decides whether to try again.

    Only with `idempotency_key`, a UUID, is that safe after an unclear answer: Brevo
    refuses the same key for 30 minutes.
    """
    api_key = email_settings.EMAIL_API_KEY.get_secret_value()
    if not api_key or not email_settings.EMAIL_SENDER_ADDRESS:
        raise EmailNotSentError("email is not configured")
    email: dict[str, object] = {
        "sender": {
            "name": email_settings.EMAIL_SENDER_NAME or FALLBACK_SENDER_NAME,
            "email": email_settings.EMAIL_SENDER_ADDRESS,
        },
        "to": [{"email": to}],
        "subject": subject,
        "htmlContent": html,
        "textContent": text,
    }
    if idempotency_key is not None:
        email["headers"] = {"idempotencyKey": idempotency_key}
    try:
        response = await _http.post(
            BREVO_SEND_URL, headers={"api-key": api_key}, json=email
        )
    except httpx.HTTPError as exc:
        raise EmailNotSentError(
            type(exc).__name__, can_retry=idempotency_key is not None
        ) from exc
    if response.is_success:
        return
    code = _read_code(response)
    if idempotency_key is not None and code in DUPLICATE_CODES:
        # An earlier try was accepted, only its answer was lost
        return
    retry_after = None
    if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
        retry_after = _read_wait(response)
    elif code == NO_EMAILS_LEFT_CODE:
        retry_after = NO_EMAILS_LEFT_WAIT
    # The answer's text is left out, because it can repeat what was sent
    raise EmailNotSentError(
        f"Brevo answered {response.status_code}",
        can_retry=retry_after is not None
        or (response.is_server_error and idempotency_key is not None),
        retry_after=retry_after,
    )


def _read_code(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    return str(body.get("code", "")) if isinstance(body, dict) else ""


def _read_wait(response: httpx.Response) -> timedelta:
    try:
        wait = timedelta(seconds=float(response.headers.get(RESET_HEADER, "")))
    except (ValueError, OverflowError):
        return MIN_WAIT
    return min(max(wait, MIN_WAIT), MAX_WAIT)


async def close() -> None:
    await _http.aclose()
