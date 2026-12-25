from typing import Annotated

from fastapi import APIRouter, Depends

from src.auth.dependencies import require_any_permission
from src.auth.service import AuthContext
from src.exceptions import raise_api_error
from src.group_discussions import utils
from src.group_discussions.constants import DiscussionMessage
from src.group_discussions.schemas import DiscussionChoices
from src.schemas import ApiResponse, error_responses, success

router = APIRouter(tags=["group discussions"])

CanRead = Annotated[
    AuthContext,
    Depends(require_any_permission("group_discussions.read", "campaigns.read")),
]


@router.get(
    "/discussion-voices",
    operation_id="list_discussion_voices",
    summary="List voices and a standard discussion",
    description=(
        "Requires `group_discussions.read` or `campaigns.read`. The voices HR can give "
        "to AI participants, and a complete setup to start a form with. The voices of "
        "the interviewers are not in the list."
    ),
    responses=error_responses(
        {
            401: "Not logged in, or the session has ended",
            403: "No permission",
        }
    ),
)
async def list_discussion_voices(_: CanRead) -> ApiResponse[DiscussionChoices]:
    try:
        return success(DiscussionMessage.VOICES_LISTED, utils.list_choices())
    except Exception as exc:
        raise_api_error(exc)
