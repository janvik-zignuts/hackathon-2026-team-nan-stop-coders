class JobFailedError(Exception):
    """A job cannot finish, for example because its file has no text.

    `code` is saved and shown, so it must be short and hold no personal data.
    """

    def __init__(self, code: str, *, can_retry: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.can_retry = can_retry
