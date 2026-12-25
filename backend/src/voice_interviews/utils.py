from collections.abc import Mapping, Sequence
from itertools import groupby
from uuid import UUID, uuid5

from src.ai_interviewers.constants import STARTER_INTERVIEWERS
from src.ai_interviewers.models import AiInterviewer
from src.campaigns.constants import Tone
from src.campaigns.schemas import SectionLead
from src.interviews.service import PlannedQuestion
from src.questions.constants import InterviewerRole
from src.voice_interviews.constants import (
    ANSWER_LIMIT_SECONDS,
    MIN_CALL_SECONDS,
    PLAN_LANGUAGE,
    SILENCE_PROMPT_SECONDS,
    VOICE_IDS,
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


def find_section_role(attempt_id: str, round_id: str) -> InterviewerRole | None:
    """Who leads this part of the plan."""
    return next(
        (
            role
            for role in InterviewerRole
            if _make_id(attempt_id, f"round-{role}") == round_id
        ),
        None,
    )


def find_agent_role(attempt_id: str, agent_id: str | None) -> InterviewerRole | None:
    return next(
        (
            role
            for role in InterviewerRole
            if _make_id(attempt_id, f"agent-{role}") == agent_id
        ),
        None,
    )


def share_seconds(
    total: int, parts: Sequence[tuple[int | None, int]], round_minutes: int
) -> list[int]:
    """Divide the time that is left. Each part is (minutes HR chose, open questions).

    Parts without a choice share what the others leave free, by their questions.
    """
    chosen = sum(minutes or 0 for minutes, _ in parts)
    open_questions = sum(number for minutes, number in parts if minutes is None)
    free = max(round_minutes - chosen, open_questions)
    shares = [
        minutes if minutes is not None else free * number / open_questions
        for minutes, number in parts
    ]
    whole = sum(shares)
    return [max(MIN_CALL_SECONDS, int(total * share / whole)) for share in shares]


def _build_agent(
    attempt_id: str,
    role: InterviewerRole,
    interviewer: AiInterviewer | None,
    lead: SectionLead,
) -> PlanAgent:
    name, instructions = STARTERS[role]
    if interviewer is not None and interviewer.published:
        name = interviewer.published["name"]
        instructions = interviewer.published["instructions"]
    if lead.focus:
        instructions = f"{instructions} Concentrate on: {lead.focus}"
    standard_tone = Tone.FRIENDLY if role == InterviewerRole.HR else Tone.NEUTRAL
    return PlanAgent(
        agent_id=_make_id(attempt_id, f"agent-{role}"),
        role_type=ROLE_TYPES[role],
        display_name=lead.name or name,
        voice=VOICE_IDS[lead.voice] if lead.voice else "",
        tone=(lead.tone or standard_tone).value,
        strictness=lead.strictness.value,
        instructions=instructions,
    )


def build_live_plan(
    *,
    interview_id: str,
    attempt_id: str,
    first_name: str,
    company_blurb: str,
    seconds_left: int,
    round_minutes: int,
    questions: Sequence[PlannedQuestion],
    skill_names: Mapping[str, str],
    leads: Mapping[str, SectionLead],
    interviewers: Mapping[str, AiInterviewer],
    extra_topics: Mapping[str, str],
) -> LivePlan:
    """What the voice agent reads. It never holds the points a good answer covers."""
    total = max(MIN_CALL_SECONDS, seconds_left)
    # The questions come in the order of the interviewers
    groups = [
        (InterviewerRole(role), list(rows))
        for role, rows in groupby(questions, key=lambda question: question.asked_by)
    ]
    # Someone who is no longer in the setup still asks what was approved
    sections = [
        leads.get(role) or SectionLead(role=role, section=DEFAULT_SECTION)
        for role, _ in groups
    ]
    seconds = share_seconds(
        total,
        [
            (lead.minutes, len(rows))
            for lead, (_, rows) in zip(sections, groups, strict=True)
        ],
        round_minutes,
    )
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
                lead,
            )
            for lead, (role, _) in zip(sections, groups, strict=True)
        ],
        rounds=[
            PlanRound(
                round_id=_make_id(attempt_id, f"round-{role}"),
                ord=number,
                name=lead.section,
                type=RoundType.CONVERSATION,
                lead_agent_id=_make_id(attempt_id, f"agent-{role}"),
                duration_s=duration,
                target_questions=len(rows),
                max_followups=lead.max_follow_ups,
                items=[
                    PlanItem(
                        plan_item_id=question.key,
                        ord=position,
                        source=PlanSourceType.RESUME
                        if question.is_about_resume
                        else PlanSourceType.BANK,
                        text=question.body,
                        skill=skill_names[question.skill_id],
                        difficulty=Difficulty(question.difficulty),
                        time_limit_s=question.answer_seconds,
                        # The agent asks the must-ask questions of a part first
                        is_mandatory=not question.is_about_resume,
                    )
                    for position, question in enumerate(rows, start=1)
                ],
                probe_topics=[extra_topics[role]] if role in extra_topics else [],
            )
            for number, (lead, duration, (role, rows)) in enumerate(
                zip(sections, seconds, groups, strict=True), start=1
            )
        ],
    )
