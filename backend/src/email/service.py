import logging
from datetime import datetime

from src.config import settings
from src.email import client
from src.email.constants import (
    BILLING_PATH,
    CANDIDATE_BUTTONS,
    CREDIT_NOTE,
    TEAM_CLOSING,
)
from src.email.exceptions import EmailNotSentError
from src.email.schemas import (
    Block,
    Button,
    Details,
    EmailContent,
    Highlight,
    Paragraph,
    Tips,
)
from src.email.utils import read_message, render_html, render_text

logger = logging.getLogger(__name__)


async def _send(
    *, to: str, subject: str, heading: str, blocks: tuple[Block, ...]
) -> bool:
    """Send an email and return whether it was accepted. A failure never stops the caller."""
    content = EmailContent(heading=heading, blocks=blocks, closing=TEAM_CLOSING)
    try:
        await client.send(
            to=to,
            subject=" ".join(subject.split()),
            html=render_html(content),
            text=render_text(content),
        )
    except EmailNotSentError as exc:
        # Only the reason: never the link or the recipient
        logger.warning("Email not sent: %s", exc)
        return False
    return True


async def send_invite(
    *, to: str, organisation_name: str, link: str, is_owner: bool
) -> bool:
    if is_owner:
        heading = "Welcome to Verviq AI"
        text = (
            f"{organisation_name} is ready, and you are its admin. Set your password "
            "to start hiring."
        )
    else:
        heading = "Hello, your team is waiting for you"
        text = f"You are invited to join {organisation_name} on Verviq AI."
    return await _send(
        to=to,
        subject=f"Your invite to {organisation_name} on Verviq AI",
        heading=heading,
        blocks=(
            Paragraph(text),
            Button("Set your password" if is_owner else "Accept the invite", link),
            Tips(
                (
                    "You have 7 days to use this invite, and it works once.",
                    "The link is only for you, so please do not share it.",
                )
            ),
            Paragraph(
                "If you did not expect this email, you can ignore it.", is_small=True
            ),
        ),
    )


async def send_password_reset(*, to: str, link: str) -> bool:
    return await _send(
        to=to,
        subject="Reset your Verviq AI password",
        heading="Hello, choose your new password",
        blocks=(
            Paragraph("We received a request to reset your Verviq AI password."),
            Button("Choose a new password", link),
            Tips(
                (
                    "You have 30 minutes to do this, and it works once.",
                    "The link is only for you, so please do not share it.",
                )
            ),
            Paragraph(
                "If you did not ask for this, you can ignore this email. Your password "
                "stays the same.",
                is_small=True,
            ),
        ),
    )


# Billing. Without a login these links open nothing, so they hold no token


async def send_checkout_link(
    *, to: str, organisation_name: str, plan_name: str, link: str
) -> bool:
    return await _send(
        to=to,
        subject=f"Finish your {plan_name} plan on Verviq AI",
        heading="Hello, one last step to start",
        blocks=(
            Paragraph(
                f"{organisation_name} is registered. Pay for your plan to start, or "
                "switch to the Free plan on the same page."
            ),
            Details((("Company", organisation_name), ("Plan", plan_name))),
            Button("Finish payment", link),
            Paragraph(
                "Already paid? We are checking it and will email you. If you did not "
                "register, you can ignore this email.",
                is_small=True,
            ),
        ),
    )


async def send_payment_received(
    *, to: str, organisation_name: str, plan_name: str, amount: str, credits: int
) -> bool:
    return await _send(
        to=to,
        subject="We received your payment",
        heading="Thank you, your payment is here",
        blocks=(
            Paragraph(
                f"Your interview credits for {organisation_name} are ready to use."
            ),
            Details(
                (
                    ("Plan", plan_name),
                    ("Paid", amount),
                    ("Interview credits", str(credits)),
                )
            ),
            Button("Open billing", _billing_link()),
            Paragraph("Your invoice is on the same page.", is_small=True),
        ),
    )


async def send_low_credits(
    *, to: str, organisation_name: str, credits_left: int
) -> bool:
    return await _send(
        to=to,
        subject=f"Interview credits left: {credits_left}",
        heading="Hello, your credits are running low",
        blocks=(
            Paragraph(
                f"{organisation_name} has only a few interview credits left. Buy more "
                "so that no candidate has to wait."
            ),
            Highlight("Interview credits left", str(credits_left), CREDIT_NOTE),
            Button("Buy credits", _billing_link()),
        ),
    )


async def send_no_credits(*, to: str, organisation_name: str) -> bool:
    return await _send(
        to=to,
        subject="You have no interview credits left",
        heading="Hello, your credits are used up",
        blocks=(
            Paragraph(
                f"New interviews of {organisation_name} cannot start until you buy "
                "more credits. Interviews that are running can finish."
            ),
            Highlight("Interview credits left", "0", CREDIT_NOTE),
            Button("Buy credits", _billing_link()),
        ),
    )


async def send_credits_ending(
    *, to: str, organisation_name: str, credits: int, ends_at: datetime
) -> bool:
    ends_on = f"{ends_at.day} {ends_at:%B %Y}"
    return await _send(
        to=to,
        subject=f"Interview credits that end soon: {credits}",
        heading="Hello, some credits end soon",
        blocks=(
            Paragraph(
                f"Some interview credits of {organisation_name} end soon. Use them "
                "before this day."
            ),
            Details((("Interview credits", str(credits)), ("They end on", ends_on))),
            Button("Open billing", _billing_link()),
            Paragraph("Credits that end first are always used first.", is_small=True),
        ),
    )


def _billing_link() -> str:
    return f"{settings.FRONTEND_URL.rstrip('/')}{BILLING_PATH}"


async def send_candidate_message(
    *, message_id: str, to: str, subject: str, heading: str, body: str, link: str | None
) -> None:
    """Send a plain text message in the shared look, with a button for the link.

    `heading` follows the greeting of the text, such as "Hello Sana, ...". Raises
    `EmailNotSentError`. Trying again with the same `message_id` is safe.
    """
    content = read_message(body, heading=heading, link=link, buttons=CANDIDATE_BUTTONS)
    await client.send(
        to=to,
        subject=" ".join(subject.split()),
        html=render_html(content),
        text=body,
        idempotency_key=message_id,
    )
