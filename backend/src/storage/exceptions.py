from src.exceptions import ExternalServiceError


class StorageError(ExternalServiceError):
    """Backblaze could not do what was asked."""
