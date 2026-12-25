from dataclasses import dataclass, field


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
    questions: list[OwnQuestion] = field(default_factory=list)
