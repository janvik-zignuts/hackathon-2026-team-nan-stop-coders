import secrets
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.exceptions import UnauthorizedError
from src.interview_agent.config import interview_agent_settings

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
    expected = interview_agent_settings.INTERNAL_SERVICE_TOKEN.get_secret_value()
    if not expected or credentials is None:
        raise UnauthorizedError
    # Takes the same time for every wrong token, so the right one cannot be guessed
    if not secrets.compare_digest(credentials.credentials.encode(), expected.encode()):
        raise UnauthorizedError
