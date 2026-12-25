"""Create a platform admin (Verviq team only). There is no API for this.

Run with: python -m scripts.create_platform_admin --name "Full Name" --email you@example.com

It asks for the password, so the password does not end up in the shell history.
An email that already has an account is refused.
"""

import argparse
import asyncio
import getpass
import logging
import sys

from pydantic import SecretStr, ValidationError

from src.auth import service as auth_service
from src.auth.exceptions import EmailInUseError
from src.auth.schemas import PlatformAdminCreate
from src.database import async_session_factory, engine

logger = logging.getLogger(__name__)


def read_input() -> PlatformAdminCreate:
    parser = argparse.ArgumentParser(description="Create a platform admin")
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        sys.exit("The passwords do not match.")
    try:
        return PlatformAdminCreate(
            name=args.name, email=args.email, password=SecretStr(password)
        )
    except ValidationError as exc:
        # Only the field and reason, never the submitted value
        sys.exit("\n".join(f"{e['loc'][0]}: {e['msg']}" for e in exc.errors()))


async def create(data: PlatformAdminCreate) -> None:
    try:
        async with async_session_factory() as session:
            user = await auth_service.create_platform_admin(session, data)
        logger.info("Platform admin created: %s", user.id)
    except EmailInUseError as exc:
        sys.exit(exc.message)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(create(read_input()))
