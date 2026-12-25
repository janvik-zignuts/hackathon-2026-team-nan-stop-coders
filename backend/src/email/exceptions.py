from datetime import timedelta


class EmailNotSentError(Exception):
    """The email was not accepted. The message never holds the link or the recipient.

    `retry_after` is set when the provider only asks to wait: too many emails right now,
    or none left for today.
    """

    def __init__(
        self,
        reason: str,
        *,
        can_retry: bool = False,
        retry_after: timedelta | None = None,
    ) -> None:
        super().__init__(reason)
        self.can_retry = can_retry
        self.retry_after = retry_after
