from enum import StrEnum

REQUEST_TIMEOUT_SECONDS = 30


class E2BErrorCode(StrEnum):
    NOT_CONFIGURED = "code_runner_not_configured"
    REFUSED = "code_runner_refused"
    BUSY = "code_runner_busy"
    UNAVAILABLE = "code_runner_unavailable"
