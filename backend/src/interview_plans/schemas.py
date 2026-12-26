from dataclasses import dataclass, field

from src.group_discussions.schemas import DiscussionSetup


@dataclass(frozen=True)
class OwnQuestion:
    """A question that the hiring team wrote for one person."""

    text: str
    skill: str
    asked_by: str
    is_practical: bool = False


@dataclass(frozen=True)
class PlanRequest:
    interview_id: str
    minutes: int
    recording: str
    # virtual / in_person
    place: str = "virtual"
    questions: list[OwnQuestion] = field(default_factory=list)
    # Only for a group discussion, which is then the whole call. Its topic is chosen already
    discussion: DiscussionSetup | None = None
    # The same one gives the same people, before the call and in it
    discussion_seed: str = ""
