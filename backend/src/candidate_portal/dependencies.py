from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie
from sqlalchemy import select

from src.auth.dependencies import DbSession
from src.campaigns.models import Campaign
from src.candidate_portal.constants import CANDIDATE_COOKIE
from src.candidate_portal.exceptions import TooManyRequestsError
from src.candidate_portal.utils import RateLimiter, read_candidate_token
from src.candidates.models import Application
from src.exceptions import UnauthorizedError
from src.organisations.constants import OrganisationStatus
from src.organisations.models import Organisation

candidate_cookie = APIKeyCookie(
    name=CANDIDATE_COOKIE,
    scheme_name="CandidateCookie",
    auto_error=False,
    description="Set by applying, or by `POST /candidate/session`",
)


@dataclass
class CandidateContext:
    """The candidate's own application. Every candidate query starts from it."""

    application: Application
    campaign: Campaign
    organisation: Organisation


async def get_candidate(
    session: DbSession, token: Annotated[str | None, Depends(candidate_cookie)]
) -> CandidateContext:
    application_id = read_candidate_token(token)
    if application_id is None:
        raise UnauthorizedError
    row = (
        await session.execute(
            select(Application, Campaign, Organisation)
            .join(Campaign, Campaign.id == Application.campaign_id)
            .join(Organisation, Organisation.id == Application.organisation_id)
            .where(
                Application.id == application_id,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
                Campaign.deleted_at.is_(None),
                Organisation.deleted_at.is_(None),
                Organisation.status == OrganisationStatus.ACTIVE,
            )
        )
    ).one_or_none()
    if row is None:
        raise UnauthorizedError
    return CandidateContext(application=row[0], campaign=row[1], organisation=row[2])


CurrentCandidate = Annotated[CandidateContext, Depends(get_candidate)]


def limit_requests(limit: int) -> Callable[..., Awaitable[None]]:
    """Refuse a client address that sends more than `limit` requests in an hour."""
    limiter = RateLimiter(limit)

    async def check(request: Request) -> None:
        address = request.client.host if request.client else ""
        if not limiter.allow(address):
            raise TooManyRequestsError

    return check
