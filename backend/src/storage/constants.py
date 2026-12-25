from datetime import timedelta
from enum import StrEnum

CONNECT_TIMEOUT_SECONDS = 5
READ_TIMEOUT_SECONDS = 30
MAX_ATTEMPTS = 2
LINK_LIFETIME = timedelta(minutes=5)


class StorageErrorCode(StrEnum):
    NOT_CONFIGURED = "storage_not_configured"
    FILE_MISSING = "storage_file_missing"
    FAILED = "storage_failed"
