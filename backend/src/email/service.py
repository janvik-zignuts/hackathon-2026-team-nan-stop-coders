import logging
from datetime import datetime
from html import escape

from src.config import settings
from src.email import client
from src.email.constants import (
    BILLING_PATH,
    CANDIDATE_BODY,
    CANDIDATE_BUTTON,
    EMAIL_BODY,
)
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


# Billing. Without a login these links open nothing, so they hold no token


async def send_checkout_link(
    *, to: str, organisation_name: str, plan_name: str, link: str
) -> bool:
    return await _send(
        to=to,
        subject=f"Finish your {plan_name} plan on Verviq",
        intro=f"{organisation_name} is registered. Pay for the {plan_name} plan to "
        "start, or switch to the Free plan on the same page.",
        link=link,
        button="Finish payment",
        note="If you already paid, we are checking it and will email you. If you did "
        "not register, you can ignore this email.",
    )


async def send_payment_received(
    *, to: str, organisation_name: str, plan_name: str, amount: str, credits: int
) -> bool:
    return await _send(
        to=to,
        subject="We received your payment",
        intro=f"Thank you. We received {amount} for the {plan_name} plan of "
        f"{organisation_name}. {credits} interview credits are ready to use.",
        link=_billing_link(),
        button="Open billing",
        note="Your invoice is on the same page.",
    )


async def send_low_credits(
    *, to: str, organisation_name: str, credits_left: int
) -> bool:
    return await _send(
        to=to,
        subject=f"{credits_left} interview credits left",
        intro=f"{organisation_name} has {credits_left} interview credits left. Buy more "
        "so that no candidate has to wait.",
        link=_billing_link(),
        button="Buy credits",
        note="One credit is one candidate's interview.",
    )


async def send_no_credits(*, to: str, organisation_name: str) -> bool:
    return await _send(
        to=to,
        subject="You have no interview credits left",
        intro=f"{organisation_name} has no interview credits left. New interviews cannot "
        "start until you buy more. Interviews that are running can finish.",
        link=_billing_link(),
        button="Buy credits",
        note="One credit is one candidate's interview.",
    )


async def send_credits_ending(
    *, to: str, organisation_name: str, credits: int, ends_at: datetime
) -> bool:
    return await _send(
        to=to,
        subject=f"{credits} interview credits end soon",
        intro=f"{credits} interview credits of {organisation_name} end on "
        f"{ends_at:%d %B %Y}.",
        link=_billing_link(),
        button="Open billing",
        note="Credits that end first are always used first.",
    )


def _billing_link() -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}{BILLING_PATH}"


async def send_candidate_message(
    *,
    to: str,
    subject: str,
    body: str,
    link: str | None,
    button: str = "Open your page",
) -> bool:
    """Send a plain text message, with a button when there is a link."""
    # Escaped, because candidates and the team type parts of the text
    html = CANDIDATE_BODY.format(body=escape(body).replace("\n", "<br>\n"))
    if link is not None:
        html += CANDIDATE_BUTTON.format(link=escape(link), button=escape(button))
    try:
        await client.send(to=to, subject=" ".join(subject.split()), html=html)
    except EmailNotSentError as exc:
        # Only the reason: never the link or the recipient
        logger.warning("Email not sent: %s", exc)
        return False
    return True
