import secrets
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.config import settings
from src.exceptions import UnauthorizedError

service_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="InternalServiceToken",
    description="The INTERNAL_SERVICE_TOKEN shared with the voice agent",
)


async def require_service_token(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(service_bearer)
    ],
) -> None:
    """Accept only our own services. Without a configured token, nobody gets in."""
    expected = settings.INTERNAL_SERVICE_TOKEN.get_secret_value()
    if not expected or credentials is None:
        raise UnauthorizedError
    # Takes the same time for every wrong token, so the right one cannot be guessed
    if not secrets.compare_digest(credentials.credentials.encode(), expected.encode()):
        raise UnauthorizedError
