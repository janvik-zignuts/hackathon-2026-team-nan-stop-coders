from collections.abc import Mapping, Sequence
from itertools import groupby
from uuid import UUID, uuid5

from src.ai_interviewers.constants import STARTER_INTERVIEWERS
from src.ai_interviewers.models import AiInterviewer
from src.campaigns.schemas import SectionLead
from src.interviews.service import PlannedQuestion
from src.questions.constants import InterviewerRole
from src.voice_interviews.constants import (
    ANSWER_LIMIT_SECONDS,
    MAX_FOLLOW_UPS,
    MIN_CALL_SECONDS,
    PLAN_LANGUAGE,
    SILENCE_PROMPT_SECONDS,
    Difficulty,
    HintPolicy,
    Mode,
    PlanSourceType,
    RoleType,
    RoundType,
)
from src.voice_interviews.schemas import (
    LivePlan,
    PlanAgent,
    PlanCandidate,
    PlanItem,
    PlanRound,
    PlanSettings,
)

ROLE_TYPES = {
    InterviewerRole.HR: RoleType.HR,
    InterviewerRole.DOMAIN: RoleType.DOMAIN_EXPERT,
    InterviewerRole.MANAGER: RoleType.MANAGER,
    InterviewerRole.TECHNICAL: RoleType.TECHNICAL,
    InterviewerRole.CULTURE: RoleType.CULTURE,
}
DEFAULT_SECTION = "Interview"
STARTERS = {role: (name, words) for name, role, _, words in STARTER_INTERVIEWERS}


def _make_id(attempt_id: str, name: str) -> str:
    """Always the same for one attempt, so a call that starts again keeps its IDs."""
    return str(uuid5(UUID(attempt_id), name))


def _build_agent(
    attempt_id: str,
    role: InterviewerRole,
    interviewer: AiInterviewer | None,
    focus: str,
) -> PlanAgent:
    name, instructions = STARTERS[role]
    if interviewer is not None and interviewer.published:
        name = interviewer.published["name"]
        instructions = interviewer.published["instructions"]
    if focus:
        instructions = f"{instructions} Concentrate on: {focus}"
    return PlanAgent(
        agent_id=_make_id(attempt_id, f"agent-{role}"),
        role_type=ROLE_TYPES[role],
        display_name=name,
        tone="friendly" if role == InterviewerRole.HR else "neutral",
        strictness="medium",
        instructions=instructions,
    )


def build_live_plan(
    *,
    interview_id: str,
    attempt_id: str,
    first_name: str,
    company_blurb: str,
    seconds_left: int,
    questions: Sequence[PlannedQuestion],
    skill_names: Mapping[str, str],
    leads: Mapping[str, SectionLead],
    interviewers: Mapping[str, AiInterviewer],
) -> LivePlan:
    """What the voice agent reads. It never holds the points a good answer covers."""
    total = max(MIN_CALL_SECONDS, seconds_left)
    # The questions come in the order of the interviewers
    groups = [
        (InterviewerRole(role), list(rows))
        for role, rows in groupby(questions, key=lambda question: question.asked_by)
    ]
    return LivePlan(
        contract_version=2,
        interview_id=interview_id,
        mode=Mode.HIRING,
        language=PLAN_LANGUAGE,
        candidate=PlanCandidate(first_name=first_name),
        company_blurb=company_blurb,
        settings=PlanSettings(
            total_duration_s=total,
            answer_time_limit_s=ANSWER_LIMIT_SECONDS,
            silence_prompt_s=SILENCE_PROMPT_SECONDS,
            hint_policy=HintPolicy.NONE,
        ),
        agents=[
            _build_agent(
                attempt_id,
                role,
                interviewers.get(role),
                leads[role].focus if role in leads else "",
            )
            for role, _ in groups
        ],
        rounds=[
            PlanRound(
                round_id=_make_id(attempt_id, f"round-{role}"),
                ord=number,
                name=leads[role].section if role in leads else DEFAULT_SECTION,
                type=RoundType.CONVERSATION,
                lead_agent_id=_make_id(attempt_id, f"agent-{role}"),
                duration_s=max(MIN_CALL_SECONDS, total * len(rows) // len(questions)),
                target_questions=len(rows),
                max_followups=MAX_FOLLOW_UPS,
                items=[
                    PlanItem(
                        plan_item_id=question.key,
                        ord=position,
                        source=PlanSourceType.RESUME
                        if question.is_about_resume
                        else PlanSourceType.BANK,
                        text=question.body,
                        skill=skill_names[question.skill_id],
                        difficulty=Difficulty.MEDIUM,
                        # The agent asks the must-ask questions of a part first
                        is_mandatory=not question.is_about_resume,
                    )
                    for position, question in enumerate(rows, start=1)
                ],
            )
            for number, (role, rows) in enumerate(groups, start=1)
        ],
    )
