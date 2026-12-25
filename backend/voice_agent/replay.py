"""Sends the records that earlier interviews could not send.

The agent does this by itself when it starts, and with each interview. Run `python -m voice_agent.replay` to do
it without starting the agent.
"""

import asyncio
import logging
from pathlib import Path

from voice_agent.config import get_agent_settings
from voice_agent.plan_source import create_http_client
from voice_agent.recorder import replay_journals


async def replay(owned: tuple[str, int] | None = None) -> int:
    settings = get_agent_settings()
    async with create_http_client(settings) as client:
        return await replay_journals(Path(settings.RECORDER_DIR), client, owned)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    count = asyncio.run(replay())
    print(f"{count} journal(s) finished.")
