from datetime import timedelta
from enum import StrEnum

MAX_ATTEMPTS = 3
JOB_TIMEOUT = timedelta(minutes=5)
# Longer than the timeout, so a job is taken over only if its worker has stopped
LEASE_DURATION = timedelta(minutes=7)
# Doubles after each try
RETRY_DELAY = timedelta(seconds=30)


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class JobErrorCode(StrEnum):
    TIMEOUT = "timeout"
    WORKER_STOPPED = "worker_stopped"
    UNEXPECTED = "unexpected_error"


class JobMessage:
    FETCHED = "Background job fetched successfully."
