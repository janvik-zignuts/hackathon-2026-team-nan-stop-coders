from datetime import timedelta


class JobFailedError(Exception):
    """A job cannot finish, for example because its file has no text.

    `code` is saved and shown, so it must be short and hold no personal data. With
    `retry_after` the job only waits: it runs again then, and this try is not counted.
    """

    def __init__(
        self,
        code: str,
        *,
        can_retry: bool = False,
        retry_after: timedelta | None = None,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.can_retry = can_retry
        self.retry_after = retry_after
