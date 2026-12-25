"""Redis: which rooms wait, who watches one, and what is not saved yet."""

import json
from typing import Any

from redis.asyncio import Redis

from proctor_worker.contract import (
    EVIDENCE_LIFETIME_SECONDS,
    MAX_EVENTS_PER_BATCH,
    ROOMS_KEY,
    EventRecord,
    get_evidence_key,
)

LOCK_SECONDS = 30
# Longer than any interview, so nothing stays behind for ever
KEEP_SECONDS = 6 * 3600

# Both only touch a lock that is still ours
_RENEW = """
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('expire', KEYS[1], ARGV[2])
end
return 0
"""
_RELEASE = """
if redis.call('get', KEYS[1]) == ARGV[1] then
  return redis.call('del', KEYS[1])
end
return 0
"""


def _lock(interview_id: str) -> str:
    return f"proctor:lock:{interview_id}"


def _events(interview_id: str) -> str:
    return f"proctor:events:{interview_id}"


def _state(interview_id: str) -> str:
    return f"proctor:state:{interview_id}"


class Store:
    def __init__(self, redis: Redis, worker_id: str) -> None:
        self._redis = redis
        self._worker_id = worker_id
        self._renew = redis.register_script(_RENEW)
        self._release = redis.register_script(_RELEASE)

    async def list_rooms(self) -> list[str]:
        """The one that waits longest comes first."""
        rooms: dict[bytes, bytes] = await self._redis.hgetall(ROOMS_KEY)  # type: ignore[assignment]
        ordered = sorted(rooms.items(), key=lambda item: float(item[1]))
        return [str(key, "utf-8") for key, _ in ordered]

    async def claim(self, interview_id: str) -> bool:
        return bool(
            await self._redis.set(
                _lock(interview_id), self._worker_id, nx=True, ex=LOCK_SECONDS
            )
        )

    async def renew(self, interview_id: str) -> bool:
        return bool(
            await self._renew(
                keys=[_lock(interview_id)], args=[self._worker_id, LOCK_SECONDS]
            )
        )

    async def release(self, interview_id: str) -> None:
        await self._release(keys=[_lock(interview_id)], args=[self._worker_id])

    async def forget_room(self, interview_id: str) -> None:
        await self._redis.hdel(ROOMS_KEY, interview_id)

    async def add_event(
        self, interview_id: str, record: EventRecord, picture: bytes | None
    ) -> None:
        async with self._redis.pipeline() as pipe:
            if picture is not None:
                pipe.set(
                    get_evidence_key(record.id), picture, ex=EVIDENCE_LIFETIME_SECONDS
                )
            pipe.rpush(_events(interview_id), record.model_dump_json())
            pipe.expire(_events(interview_id), KEEP_SECONDS)
            await pipe.execute()

    async def read_events(self, interview_id: str) -> list[EventRecord]:
        rows = await self._redis.lrange(
            _events(interview_id), 0, MAX_EVENTS_PER_BATCH - 1
        )
        return [EventRecord.model_validate_json(row) for row in rows]

    async def drop_events(self, interview_id: str, count: int) -> None:
        await self._redis.ltrim(_events(interview_id), count, -1)

    async def save_state(self, interview_id: str, state: dict[str, Any]) -> None:
        await self._redis.set(_state(interview_id), json.dumps(state), ex=KEEP_SECONDS)

    async def load_state(self, interview_id: str) -> dict[str, Any] | None:
        saved = await self._redis.get(_state(interview_id))
        return json.loads(saved) if saved else None
