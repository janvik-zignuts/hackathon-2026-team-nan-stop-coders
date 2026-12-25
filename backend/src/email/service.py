import logging
from html import escape

from src.email import client
from src.email.constants import CANDIDATE_BODY, CANDIDATE_BUTTON, EMAIL_BODY
from src.email.exceptions import EmailNotSentError

logger = logging.getLogger(__name__)


async def _send(
    *, to: str, subject: str, intro: str, link: str, button: str, note: str
) -> bool:
    """Send an email and return whether it was accepted. A failure never stops the caller."""
    # Escaped, because names are typed by users
    html = EMAIL_BODY.format(
        intro=escape(intro), link=escape(link), button=escape(button), note=escape(note)
    )
    try:
        await client.send(to=to, subject=" ".join(subject.split()), html=html)
    except EmailNotSentError as exc:
        # Only the reason: never the link or the recipient
        logger.warning("Email not sent: %s", exc)
        return False
    return True


async def send_invite(
    *, to: str, organisation_name: str, link: str, is_owner: bool
) -> bool:
    if is_owner:
        intro = (
            f"{organisation_name} is ready on Verviq, and you are its admin. "
            "Set your password to start."
        )
    else:
        intro = f"You are invited to join {organisation_name} on Verviq."
    return await _send(
        to=to,
        subject=f"Your invite to {organisation_name} on Verviq",
        intro=intro,
        link=link,
        button="Set your password" if is_owner else "Accept the invite",
        note="The link works once and for 7 days. If you did not expect this email, "
        "you can ignore it.",
    )


async def send_password_reset(*, to: str, link: str) -> bool:
    return await _send(
        to=to,
        subject="Reset your Verviq password",
        intro="We received a request to reset your Verviq password.",
        link=link,
        button="Choose a new password",
        note="The link works once and for 30 minutes. If you did not ask for this, "
        "you can ignore this email: your password stays the same.",
    )


async def send_candidate_message(
    *, to: str, subject: str, body: str, link: str | None
) -> bool:
    """Send a plain text message, with a button when there is a link."""
    # Escaped, because candidates and the team type parts of the text
    html = CANDIDATE_BODY.format(body=escape(body).replace("\n", "<br>\n"))
    if link is not None:
        html += CANDIDATE_BUTTON.format(link=escape(link))
    try:
        await client.send(to=to, subject=" ".join(subject.split()), html=html)
    except EmailNotSentError as exc:
        # Only the reason: never the link or the recipient
        logger.warning("Email not sent: %s", exc)
        return False
    return True
