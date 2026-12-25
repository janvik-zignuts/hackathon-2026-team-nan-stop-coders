"""The connection to Redis. Only proctoring uses it, for things that live a short time."""

from redis.asyncio import Redis

from src.redis.config import redis_settings
from src.redis.constants import CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS

_redis: Redis | None = None


def is_configured() -> bool:
    return bool(redis_settings.REDIS_URL.get_secret_value())


def get_redis() -> Redis:
    """Values are bytes, because pictures are kept in it too."""
    # Created on first use, because it needs a running event loop
    global _redis
    if _redis is None:
        _redis = Redis.from_url(
            redis_settings.REDIS_URL.get_secret_value(),
            socket_connect_timeout=CONNECT_TIMEOUT_SECONDS,
            socket_timeout=READ_TIMEOUT_SECONDS,
        )
    return _redis


async def close() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
