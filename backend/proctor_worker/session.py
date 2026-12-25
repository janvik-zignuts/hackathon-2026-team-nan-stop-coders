"""Watches one interview: joins the room unseen, looks at the camera, notes events."""

import asyncio
import contextlib
import json
import logging
import time
import uuid
from collections.abc import Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import Enum, auto
from typing import Any, Literal, cast

import numpy as np
from redis.exceptions import RedisError

from livekit import api, rtc
from proctor_worker.backend import Backend, BackendError
from proctor_worker.config import WorkerSettings
from proctor_worker.contract import (
    EventMode,
    EventRecord,
    EventType,
    ProctoringConfig,
    ScanResult,
    ScanStatus,
    SessionState,
    Severity,
    StateReport,
)
from proctor_worker.evidence import encode
from proctor_worker.geometry import Direction
from proctor_worker.messages import Messenger
from proctor_worker.rules import Firing, LiveRules, ScanRules, Signals
from proctor_worker.store import LOCK_SECONDS, Store
from proctor_worker.vision import (
    DETECTOR_FILE,
    FACE_FILE,
    Analyser,
    ObjectDetector,
    Picture,
    RfDetrDetector,
)
from voice_agent.contract import ROOM_EVENT_TOPIC, RoomEventType

logger = logging.getLogger(__name__)

FLUSH_SECONDS = 5
RENEW_SECONDS = 10
TICK_SECONDS = 1
# Below the time after which LiveKit closes an empty room (210), because an unseen person
# keeps it open too
GONE_LIMIT_SECONDS = 200
# Time to allow the camera in the browser, before its absence counts
CAMERA_START_SECONDS = 30
TOKEN_LIFETIME = timedelta(minutes=5)
SCAN_PICTURES = 3
FINAL_FLUSH_TRIES = 3
LOG_SECONDS = 60


class Ending(Enum):
    # The interview is over
    OVER = auto()
    # The candidate is away. The next join asks for a proctor again
    CANDIDATE_GONE = auto()
    # Another worker goes on
    LOCK_LOST = auto()
    STOPPING = auto()
    # The connection broke. The room is taken again once the lock has ended
    DISCONNECTED = auto()


@dataclass
class _Scan:
    rules: ScanRules
    started_at: float | None = None
    pictures: int = 0


def create_token(settings: WorkerSettings, room: str, worker_id: str) -> str:
    """Nobody in the room sees this person, and it can only watch."""
    return (
        api.AccessToken(
            settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET.get_secret_value()
        )
        .with_identity(f"proctor-{worker_id}")
        .with_ttl(TOKEN_LIFETIME)
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room,
                hidden=True,
                can_subscribe=True,
                can_publish=False,
                can_publish_data=False,
                can_update_own_metadata=False,
            )
        )
        .to_jwt()
    )


def load_detector(settings: WorkerSettings) -> RfDetrDetector:
    return RfDetrDetector(
        settings.PROCTOR_MODELS_DIR / DETECTOR_FILE,
        threads=settings.PROCTOR_DETECTOR_THREADS,
    )


def create_analyser(
    config: ProctoringConfig, settings: WorkerSettings, detector: ObjectDetector
) -> Analyser:
    return Analyser(
        config.settings,
        detector,
        settings.PROCTOR_MODELS_DIR / FACE_FILE,
        objects_every=settings.PROCTOR_OBJECTS_EVERY,
    )


def read_picture(event: rtc.VideoFrameEvent) -> Picture:
    frame = event.frame
    if frame.type != rtc.VideoBufferType.RGB24:
        frame = frame.convert(rtc.VideoBufferType.RGB24)
    picture = np.frombuffer(frame.data, dtype=np.uint8).reshape(
        frame.height, frame.width, 3
    )
    # A phone sends a turned picture, and says by how many quarters. A copy, because the
    # memory belongs to LiveKit
    return np.ascontiguousarray(np.rot90(picture, -cast(int, event.rotation)))


class ProctorSession:
    def __init__(
        self,
        interview_id: str,
        worker_id: str,
        settings: WorkerSettings,
        *,
        store: Store,
        backend: Backend,
        livekit: api.LiveKitAPI,
        detector: ObjectDetector,
    ) -> None:
        self._id = interview_id
        self._worker_id = worker_id
        self._settings = settings
        self._store = store
        self._backend = backend
        self._livekit = livekit
        self._detector = detector
        self._ending: asyncio.Future[Ending] = (
            asyncio.get_running_loop().create_future()
        )
        self._background: set[asyncio.Task[None]] = set()
        self._watching: asyncio.Task[None] | None = None
        self._room = rtc.Room()
        # Events that Redis did not take
        self._unsaved: list[tuple[EventRecord, bytes | None]] = []
        self._is_paused = False
        self._is_camera_on = False
        self._present_since: float | None = None
        self._gone_since = time.monotonic()
        self._last_snapshot_at = time.time()
        self._scan_result: ScanResult | None = None

    def stop(self, ending: Ending = Ending.STOPPING) -> None:
        if not self._ending.done():
            self._ending.set_result(ending)

    async def run(self) -> None:
        """The caller holds the lock of this interview."""
        try:
            config = await self._backend.read_config(self._id)
        except BackendError as exc:
            if not exc.is_final:
                raise
            config = None
        if config is None or not config.is_running:
            await self._store.forget_room(self._id)
            await self._store.release(self._id)
            return
        self._config = config
        self._has_reference = config.has_reference_photo
        self._camera_off_ms = config.camera_off_ms
        self._messenger = Messenger(
            self._livekit,
            interview_id=self._id,
            room=config.room,
            identity=config.candidate_identity,
        )
        self._rules = LiveRules(
            config.settings, cooldown_s=self._settings.PROCTOR_COOLDOWN_S
        )
        if state := await self._store.load_state(self._id):
            self._rules.load(state)
        self._scan = _Scan(ScanRules(config.settings)) if config.needs_scan else None
        self._analyser = await asyncio.to_thread(
            create_analyser, config, self._settings, self._detector
        )
        started_at = time.monotonic()
        try:
            ending = await self._watch_room()
        finally:
            await self._leave()
        # What LiveKit can count as participant minutes
        logger.info(
            "Interview %s: %s after %.0f connected seconds, %s",
            self._id,
            ending.name,
            time.monotonic() - started_at,
            self._analyser.timings.describe(),
        )
        await self._finish(ending)

    async def _watch_room(self) -> Ending:
        self._listen()
        await self._room.connect(
            self._settings.LIVEKIT_URL,
            create_token(self._settings, self._config.room, self._worker_id),
            rtc.RoomOptions(auto_subscribe=False),
        )
        for participant in self._room.remote_participants.values():
            self._notice_participant(participant)
        for work in (self._tick(), self._keep_lock(), self._keep_saved()):
            self._start(work)
        logger.info("Interview %s: watching", self._id)
        return await self._ending

    async def _leave(self) -> None:
        tasks = [*self._background, *([self._watching] if self._watching else [])]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        with contextlib.suppress(Exception):
            await self._room.disconnect()
        await asyncio.to_thread(self._analyser.close)

    async def _finish(self, ending: Ending) -> None:
        if ending is Ending.LOCK_LOST:
            return
        if ending is Ending.DISCONNECTED:
            # The room also closes when the interview ends
            try:
                config = await self._backend.read_config(self._id)
            except BackendError:
                return
            if config.is_running:
                return
            ending = Ending.OVER
        await self._flush_all()
        if ending is Ending.OVER:
            await self._report(SessionState.FINISHED)
        else:
            await self._store.save_state(self._id, self._rules.dump())
        if ending is not Ending.STOPPING:
            await self._store.forget_room(self._id)
        await self._store.release(self._id)

    def _start(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._background.add(task)
        task.add_done_callback(self._note_end)

    def _note_end(self, task: asyncio.Task[None]) -> None:
        self._background.discard(task)
        if not task.cancelled() and (error := task.exception()):
            logger.error(
                "Interview %s: %s", self._id, type(error).__name__, exc_info=error
            )
            # Better to start again than to watch only half
            self.stop(Ending.DISCONNECTED)

    # The room

    def _listen(self) -> None:
        room = self._room
        room.on("participant_connected", self._notice_participant)
        room.on("participant_disconnected", self._notice_departure)
        room.on("track_published", self._notice_publication)
        room.on("track_unpublished", self._notice_unpublished)
        room.on("track_subscribed", self._notice_track)
        room.on("track_unsubscribed", self._notice_unsubscribed)
        room.on("track_muted", lambda person, pub: self._notice_mute(person, pub, True))
        room.on(
            "track_unmuted", lambda person, pub: self._notice_mute(person, pub, False)
        )
        room.on("data_received", self._notice_message)
        room.on("disconnected", lambda *_: self.stop(Ending.DISCONNECTED))

    def _is_candidate(self, person: rtc.Participant) -> bool:
        return person.identity == self._config.candidate_identity

    def _is_camera(self, publication: rtc.TrackPublication) -> bool:
        return publication.source == rtc.TrackSource.SOURCE_CAMERA

    def _notice_participant(self, person: rtc.RemoteParticipant) -> None:
        if not self._is_candidate(person):
            return
        self._present_since = time.monotonic()
        for publication in person.track_publications.values():
            self._notice_publication(publication, person)

    def _notice_departure(self, person: rtc.RemoteParticipant) -> None:
        if self._is_candidate(person):
            self._present_since = None
            self._gone_since = time.monotonic()
            self._set_camera(False)
            self._rules.pause()

    def _notice_publication(
        self, publication: rtc.RemoteTrackPublication, person: rtc.RemoteParticipant
    ) -> None:
        if not (self._is_candidate(person) and self._is_camera(publication)):
            return
        publication.set_subscribed(True)
        self._set_camera(not publication.muted)

    def _notice_unpublished(
        self, publication: rtc.RemoteTrackPublication, person: rtc.RemoteParticipant
    ) -> None:
        if self._is_candidate(person) and self._is_camera(publication):
            self._set_camera(False)

    def _notice_track(
        self,
        track: rtc.Track,
        publication: rtc.RemoteTrackPublication,
        person: rtc.RemoteParticipant,
    ) -> None:
        if not (self._is_candidate(person) and self._is_camera(publication)):
            return
        # The size we look at is small. Only possible when the page sends several sizes
        with contextlib.suppress(ValueError):
            publication.set_video_quality(rtc.VideoQuality.VIDEO_QUALITY_MEDIUM)
        self._stop_watching()
        self._watching = asyncio.create_task(self._watch_camera(track))
        self._watching.add_done_callback(self._note_end)

    def _notice_unsubscribed(
        self,
        track: rtc.Track,
        publication: rtc.RemoteTrackPublication,
        person: rtc.RemoteParticipant,
    ) -> None:
        if self._is_candidate(person) and self._is_camera(publication):
            self._stop_watching()

    def _notice_mute(
        self, person: rtc.Participant, publication: rtc.TrackPublication, is_muted: bool
    ) -> None:
        if self._is_candidate(person) and self._is_camera(publication):
            self._set_camera(not is_muted)

    def _notice_message(self, packet: rtc.DataPacket) -> None:
        """Follow the pauses of the interviewer. What the candidate sends never counts."""
        if packet.topic != ROOM_EVENT_TOPIC or (
            packet.participant is None or self._is_candidate(packet.participant)
        ):
            return
        try:
            message = json.loads(packet.data)
            kind, payload = message["type"], message.get("payload") or {}
        except (ValueError, KeyError, TypeError):
            return
        if kind == RoomEventType.PAUSED:
            self._set_paused(True)
        elif kind == RoomEventType.RESUMED:
            self._set_paused(False)
        elif kind == RoomEventType.TIMER:
            # Comes every 10 seconds, so also a proctor who joined during a pause knows
            self._set_paused(bool(payload.get("is_paused")))

    def _set_paused(self, is_paused: bool) -> None:
        if is_paused and not self._is_paused:
            self._rules.pause()
        self._is_paused = is_paused

    def _set_camera(self, is_on: bool) -> None:
        if is_on != self._is_camera_on:
            self._analyser.forget_objects()
        self._is_camera_on = is_on

    def _stop_watching(self) -> None:
        if self._watching is not None:
            self._watching.cancel()
            self._watching = None

    # The camera

    async def _watch_camera(self, track: rtc.Track) -> None:
        # Keeps only the newest picture, so slow work never builds up a queue
        stream = rtc.VideoStream(track, capacity=1)
        every = 1 / self._settings.PROCTOR_FPS
        next_at = 0.0
        try:
            async for event in stream:
                now = time.monotonic()
                if now < next_at or self._is_paused or not self._is_camera_on:
                    continue
                next_at = now + every
                at = time.time()
                picture, signals = await asyncio.to_thread(self._look, event, at)
                if self._is_paused or not self._is_camera_on:
                    continue
                if self._scan is not None:
                    await self._scan_picture(self._scan, picture, signals, at)
                else:
                    await self._check_picture(picture, signals, at)
        finally:
            # Closing waits for the end of the stream, which must not hold up a new one
            self._start(stream.aclose())

    def _look(self, event: rtc.VideoFrameEvent, at: float) -> tuple[Picture, Signals]:
        picture = read_picture(event)
        return picture, self._analyser.analyse(picture, at)

    async def _check_picture(
        self, picture: Picture, signals: Signals, at: float
    ) -> None:
        for firing in self._rules.check_picture(signals, at):
            await self._note(firing, picture)
        if (
            not self._has_reference
            and signals.faces == 1
            and signals.head is Direction.CENTER
        ):
            self._has_reference = True
            self._last_snapshot_at = at
            await self._note_snapshot(EventType.REFERENCE_PHOTO, picture, at)
        every = self._config.settings.snapshot_seconds
        if every and at - self._last_snapshot_at >= every:
            self._last_snapshot_at = at
            await self._note_snapshot(EventType.PERIODIC_SNAPSHOT, picture, at)

    async def _note_snapshot(
        self,
        kind: EventType,
        picture: Picture,
        at: float,
        mode: EventMode = EventMode.LIVE,
    ) -> None:
        await self._note(Firing(kind, Severity.INFO, mode, at), picture)

    # The look around the room before the interview

    async def _scan_picture(
        self, scan: _Scan, picture: Picture, signals: Signals, at: float
    ) -> None:
        if scan.started_at is None:
            scan.started_at = at
        for firing in scan.rules.check_picture(signals, at):
            await self._note(firing, picture)
        # Spread over the scan, so that they show different parts of the room
        part = self._config.settings.scan_seconds / (SCAN_PICTURES + 1)
        if scan.pictures < SCAN_PICTURES and at - scan.started_at >= part * (
            scan.pictures + 1
        ):
            scan.pictures += 1
            await self._note_snapshot(
                EventType.SCAN_SNAPSHOT, picture, at, EventMode.SCAN
            )

    async def _finish_scan(self, scan: _Scan) -> None:
        issues = scan.rules.issues
        result = ScanResult(
            status=ScanStatus.ISSUES_FOUND if issues else ScanStatus.PASSED,
            issues=issues,
        )
        self._scan_result = result
        self._go_live()
        await self._note(
            Firing(
                EventType.SCAN_COMPLETED,
                Severity.INFO,
                EventMode.SCAN,
                time.time(),
                details=result.model_dump(mode="json"),
            ),
            None,
        )
        # The answer to this sends the interviewer, so it cannot wait for the next round
        await self._report(SessionState.LIVE)
        await self._messenger.tell_scan_result(result)

    def _go_live(self) -> None:
        self._scan = None
        self._analyser.restart()

    # Regular work

    async def _tick(self) -> None:
        last_at = time.monotonic()
        while True:
            await asyncio.sleep(TICK_SECONDS)
            now = time.monotonic()
            passed, last_at = now - last_at, now
            if self._present_since is None:
                if now - self._gone_since > GONE_LIMIT_SECONDS:
                    self.stop(Ending.CANDIDATE_GONE)
                continue
            if self._scan is not None:
                scan = self._scan
                if not self._is_camera_on:
                    # Covering a part of the room this way is no scan: it starts again
                    scan.started_at = None
                seconds = self._config.settings.scan_seconds
                if scan.started_at and time.time() - scan.started_at >= seconds:
                    await self._finish_scan(scan)
                continue
            is_starting = now - self._present_since < CAMERA_START_SECONDS
            if self._is_camera_on or self._is_paused or is_starting:
                continue
            self._camera_off_ms += round(passed * 1000)
            for firing in self._rules.check_camera_off(time.time()):
                await self._note(firing, None)

    async def _keep_lock(self) -> None:
        renewed_at = time.monotonic()
        while True:
            await asyncio.sleep(RENEW_SECONDS)
            try:
                if not await self._store.renew(self._id):
                    return self.stop(Ending.LOCK_LOST)
                renewed_at = time.monotonic()
            except RedisError as exc:
                logger.warning("Lock not renewed: %s", type(exc).__name__)
                if time.monotonic() - renewed_at > LOCK_SECONDS - RENEW_SECONDS:
                    return self.stop(Ending.LOCK_LOST)

    async def _keep_saved(self) -> None:
        logged_at = time.monotonic()
        while True:
            if self._scan is None:
                await self._report(SessionState.LIVE)
            else:
                await self._report(SessionState.SCANNING)
            await self._flush()
            if time.monotonic() - logged_at > LOG_SECONDS:
                logged_at = time.monotonic()
                logger.info(
                    "Interview %s: %s", self._id, self._analyser.timings.describe()
                )
            await asyncio.sleep(FLUSH_SECONDS)

    async def _report(
        self,
        status: Literal[
            SessionState.SCANNING, SessionState.LIVE, SessionState.FINISHED
        ],
    ) -> None:
        timings = self._analyser.timings
        try:
            answer = await self._backend.send_state(
                self._id,
                StateReport(
                    worker_id=self._worker_id,
                    status=status,
                    frames=self._config.frames + timings.pictures,
                    average_ms=timings.average_ms,
                    camera_off_ms=self._camera_off_ms,
                    # Sent every time, in case the first one was lost
                    scan_result=self._scan_result,
                ),
            )
        except BackendError as exc:
            logger.warning("State not sent: %s", exc)
            if exc.is_final:
                self.stop(Ending.OVER)
            return
        if not answer.is_running:
            self.stop(Ending.OVER)
        elif not answer.needs_scan and self._scan is not None:
            # It took too long, and the interviewer is on the way
            self._go_live()

    # Events

    async def _note(self, firing: Firing, picture: Picture | None) -> None:
        # Never wait for the network: the next picture is more important
        if self._config.settings.show_warnings and firing.mode is EventMode.LIVE:
            self._start(self._messenger.warn(firing.type))
        content = (
            await asyncio.to_thread(encode, picture) if picture is not None else None
        )
        record = EventRecord(
            id=str(uuid.uuid4()),
            type=firing.type,
            severity=firing.severity,
            mode=firing.mode,
            occurred_at=datetime.fromtimestamp(firing.at, UTC),
            episode_id=firing.episode_id,
            duration_ms=firing.duration_ms,
            details=firing.details,
            has_picture=content is not None,
        )
        logger.info("Interview %s: %s", self._id, firing.type)
        self._unsaved.append((record, content))
        await self._save()

    async def _save(self) -> None:
        """Put events and the state of the rules in Redis, for whoever takes over."""
        try:
            while self._unsaved:
                record, content = self._unsaved[0]
                await self._store.add_event(self._id, record, content)
                # Another call can have saved it in the meantime. The ID makes that safe
                if self._unsaved and self._unsaved[0][0].id == record.id:
                    self._unsaved.pop(0)
            await self._store.save_state(self._id, self._rules.dump())
        except RedisError as exc:
            logger.warning("Redis: %s", type(exc).__name__)

    async def _flush(self) -> bool:
        """Send a batch. True when nothing is left."""
        await self._save()
        try:
            events = await self._store.read_events(self._id)
            if not events:
                return not self._unsaved
            try:
                await self._backend.send_events(self._id, events)
            except BackendError as exc:
                logger.warning("Events not sent: %s", exc)
                if not exc.is_final:
                    return False
            await self._store.drop_events(self._id, len(events))
        except RedisError as exc:
            logger.warning("Redis: %s", type(exc).__name__)
        return False

    async def _flush_all(self) -> None:
        failures = 0
        while failures < FINAL_FLUSH_TRIES:
            before = len(await self._store.read_events(self._id))
            if await self._flush():
                return
            if len(await self._store.read_events(self._id)) >= max(before, 1):
                failures += 1
                await asyncio.sleep(1)
