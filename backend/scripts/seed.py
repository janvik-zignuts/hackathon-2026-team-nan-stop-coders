"""Idempotent seed script for default roles, permissions and other master data.

Run with: python -m scripts.seed

Every insert must match on a natural key (e.g. a role or permission name),
so running this twice changes nothing. Never insert dummy data here.
"""

import asyncio

from src.database import async_session_factory


async def seed() -> None:
    async with async_session_factory() as session:
        # Add idempotent inserts for default roles, permissions and master data here.
        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed())
