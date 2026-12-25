"""The proctor worker. Run with: python -m proctor_worker.main

It takes rooms from Redis. Several workers can run at the same time: a lock makes sure
that each interview has one proctor. Stop it with Ctrl+C: other workers go on.
"""

import asyncio
import contextlib
import logging
import signal
import socket
import sys
import uuid

from redis.asyncio import Redis
from redis.exceptions import RedisError

from livekit import api
from proctor_worker.backend import Backend
from proctor_worker.config import WorkerSettings, get_settings
from proctor_worker.session import ProctorSession, load_detector
from proctor_worker.store import Store
from proctor_worker.vision import DETECTOR_FILE, FACE_FILE, ObjectDetector

logger = logging.getLogger(__name__)

POLL_SECONDS = 2
REDIS_RETRY_SECONDS = 10


def find_problems(settings: WorkerSettings) -> list[str]:
    values = {
        "LIVEKIT_URL": settings.LIVEKIT_URL,
        "LIVEKIT_API_KEY": settings.LIVEKIT_API_KEY,
        "LIVEKIT_API_SECRET": settings.LIVEKIT_API_SECRET.get_secret_value(),
        "REDIS_URL": settings.REDIS_URL.get_secret_value(),
        "INTERNAL_SERVICE_TOKEN": settings.INTERNAL_SERVICE_TOKEN.get_secret_value(),
    }
    problems = [f"{name} is not set" for name, value in values.items() if not value]
    for file in (DETECTOR_FILE, FACE_FILE):
        path = settings.PROCTOR_MODELS_DIR / file
        if not path.is_file():
            problems.append(f"{path} is missing, see README.md")
    return problems


class Worker:
    def __init__(
        self,
        settings: WorkerSettings,
        *,
        store: Store,
        backend: Backend,
        livekit: api.LiveKitAPI,
        detector: ObjectDetector,
        worker_id: str,
    ) -> None:
        self._settings = settings
        self._store = store
        self._backend = backend
        self._livekit = livekit
        self._detector = detector
        self._worker_id = worker_id
        self._sessions: dict[str, tuple[ProctorSession, asyncio.Task[None]]] = {}

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            pause = POLL_SECONDS
            try:
                await self._take_rooms()
            except RedisError as exc:
                logger.error("Redis: %s", type(exc).__name__)
                pause = REDIS_RETRY_SECONDS
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), pause)
        for session, _ in self._sessions.values():
            session.stop()
        await asyncio.gather(
            *(task for _, task in self._sessions.values()), return_exceptions=True
        )

    async def _take_rooms(self) -> None:
        free = self._settings.PROCTOR_MAX_SESSIONS_PER_WORKER - len(self._sessions)
        if free <= 0:
            return
        for interview_id in await self._store.list_rooms():
            if interview_id in self._sessions:
                continue
            if not await self._store.claim(interview_id):
                continue
            session = ProctorSession(
                interview_id,
                self._worker_id,
                self._settings,
                store=self._store,
                backend=self._backend,
                livekit=self._livekit,
                detector=self._detector,
            )
            task = asyncio.create_task(self._watch(interview_id, session))
            self._sessions[interview_id] = (session, task)
            free -= 1
            if free <= 0:
                return

    async def _watch(self, interview_id: str, session: ProctorSession) -> None:
        try:
            await session.run()
        except Exception:
            # The lock is kept until it ends, so a room that fails is not tried again
            # at once
            logger.exception("Interview %s failed", interview_id)
        finally:
            del self._sessions[interview_id]


async def main() -> None:
    settings = get_settings()
    if problems := find_problems(settings):
        sys.exit("\n".join(problems))
    stop = asyncio.Event()
    for name in (signal.SIGINT, signal.SIGTERM):
        # Windows has no signal handlers here; Ctrl+C then stops at once
        with contextlib.suppress(NotImplementedError):
            asyncio.get_running_loop().add_signal_handler(name, stop.set)
    worker_id = f"{socket.gethostname()[:60]}-{uuid.uuid4().hex[:8]}"
    detector = await asyncio.to_thread(load_detector, settings)
    redis = Redis.from_url(settings.REDIS_URL.get_secret_value(), socket_timeout=5)
    backend = Backend(
        settings.BACKEND_INTERNAL_URL,
        settings.INTERNAL_SERVICE_TOKEN.get_secret_value(),
    )
    try:
        async with api.LiveKitAPI(
            settings.LIVEKIT_URL,
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET.get_secret_value(),
        ) as livekit:
            worker = Worker(
                settings,
                store=Store(redis, worker_id),
                backend=backend,
                livekit=livekit,
                detector=detector,
                worker_id=worker_id,
            )
            logger.info("Proctor worker %s started", worker_id)
            await worker.run(stop)
    finally:
        await backend.close()
        await redis.aclose()
        logger.info("Proctor worker stopped")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    # One line for each request would hide everything else
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(main())
