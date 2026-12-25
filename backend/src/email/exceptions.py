class EmailNotSentError(Exception):
    """The email was not accepted. The message never holds the link or the recipient."""
