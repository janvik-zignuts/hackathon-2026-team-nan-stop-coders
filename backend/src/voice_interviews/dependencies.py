from typing import Annotated

from fastapi import Depends
from fastapi.security import APIKeyCookie

from src.auth.dependencies import DbSession
from src.voice_interviews import service
from src.voice_interviews.constants import INTERVIEW_COOKIE
from src.voice_interviews.exceptions import NoInvitationError
from src.voice_interviews.service import VoiceCandidate
from src.voice_interviews.utils import read_interview_token

interview_cookie = APIKeyCookie(
    name=INTERVIEW_COOKIE,
    scheme_name="InterviewCookie",
    auto_error=False,
    description="Set by `POST /public/interview-invitations/open`",
)


async def get_voice_candidate(
    session: DbSession, token: Annotated[str | None, Depends(interview_cookie)]
) -> VoiceCandidate:
    """The candidate of one invitation, with or without a campaign."""
    invitation_id = read_interview_token(token)
    if invitation_id is None:
        raise NoInvitationError
    return await service.load_candidate(session, invitation_id)


CurrentVoiceCandidate = Annotated[VoiceCandidate, Depends(get_voice_candidate)]
