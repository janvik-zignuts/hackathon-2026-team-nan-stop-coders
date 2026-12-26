"""Builds the live plan: everything the AI interviewers may know, and nothing else.

Expected points, score guides, weights, pass marks, notes and earlier marks are never
read here, so they cannot reach a live interview. The evaluation reads them itself.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai_interviewers.constants import STARTER_INTERVIEWERS, Voice
from src.ai_interviewers.models import AiInterviewer
from src.campaigns import service as campaign_service
from src.campaigns.constants import MAX_SECTION_QUESTIONS, StepKind, Tone
from src.campaigns.models import CampaignStep
from src.campaigns.schemas import SectionLead
from src.candidates.constants import MatchResult
from src.candidates.models import Application, Resume
from src.group_discussions import utils as discussion_utils
from src.group_discussions.schemas import DiscussionIntro, DiscussionSetup
from src.interview_plans.constants import (
    ANSWER_LIMIT_SECONDS,
    CLAIMED_SKILL_QUESTION,
    CLOSING_SHARE,
    COMPANY_BLURB,
    FALLBACK_QUESTIONS,
    GENERAL_SKILL,
    INTRODUCTION_QUESTION,
    MAX_CLOSING_SECONDS,
    MAX_FOLLOW_UPS,
    MAX_JOB_TEXT,
    MAX_SKILLS,
    MIN_CLOSING_SECONDS,
    MIN_SECTION_SECONDS,
    NEEDED_SKILL_QUESTION,
    NEXT_STEPS,
    OWNERSHIP_QUESTION,
    OWNERSHIP_SKILL,
    PANEL_ORDER,
    ROUND_NAME,
    SECONDS_PER_QUESTION,
    SECTION_VOICES,
    TONES,
    VOICES,
)
from src.interview_plans.exceptions import PlanNotPossibleError
from src.interview_plans.schemas import PlanRequest
from src.interviews.constants import EXPERT_ROLES
from src.jobs.models import Job, JobSkill
from src.messages.utils import first_name
from src.models import generate_id
from src.organisations.models import Organisation
from src.questions.constants import Difficulty, InterviewerRole
from src.rounds import utils as round_utils
from voice_agent import contract as live_contract

logger = logging.getLogger(__name__)

ROLE_TYPES = {
    InterviewerRole.HR: live_contract.RoleType.HR,
    InterviewerRole.DOMAIN: live_contract.RoleType.DOMAIN_EXPERT,
    InterviewerRole.MANAGER: live_contract.RoleType.MANAGER,
    InterviewerRole.TECHNICAL: live_contract.RoleType.TECHNICAL,
    InterviewerRole.CULTURE: live_contract.RoleType.CULTURE,
}


@dataclass(frozen=True)
class _Persona:
    role: InterviewerRole
    name: str
    # As Deepgram calls it
    voice: str
    instructions: str
    tone: str
    strictness: str = "medium"


@dataclass(frozen=True)
class _Skill:
    id: str
    name: str
    need: str


@dataclass(frozen=True)
class _Planned:
    asked_by: str
    text: str
    skill: str
    source: live_contract.PlanSourceType
    is_mandatory: bool = True
    is_practical: bool = False
    follow_up: str = ""
    difficulty: str = Difficulty.MEDIUM
    time_limit_s: int | None = None
    # Of the question bank, so that a recorded question leads back to it
    id: str | None = None


def _apply_lead(persona: _Persona, lead: SectionLead) -> _Persona:
    """What HR chose for this section wins over the standard of the role."""
    instructions = persona.instructions
    if lead.focus:
        instructions = f"{instructions} Concentrate on: {lead.focus}"
    tone = lead.tone or (
        Tone.FRIENDLY if lead.role == InterviewerRole.HR else Tone.NEUTRAL
    )
    return replace(
        persona,
        name=lead.name or persona.name,
        voice=SECTION_VOICES[lead.voice] if lead.voice else persona.voice,
        tone=tone.value,
        strictness=lead.strictness.value,
        instructions=instructions,
    )


async def load_personas(
    session: AsyncSession, step: CampaignStep | None
) -> list[_Persona]:
    """Who interviews: the sections HR chose in order, or the standard panel."""
    standard = await _load_standard_personas(session)
    if step is None:
        return [standard[role] for role in PANEL_ORDER]
    if _is_discussion(step):
        return []
    leads = round_utils.read_interview_setup(step).interviewers
    return [_apply_lead(standard[lead.role], lead) for lead in leads]


async def _load_standard_personas(
    session: AsyncSession,
) -> dict[InterviewerRole, _Persona]:
    """The newest published interviewer of each role, or the starter one."""
    rows = await session.scalars(
        select(AiInterviewer.published)
        .where(AiInterviewer.published.is_not(None), AiInterviewer.deleted_at.is_(None))
        .order_by(AiInterviewer.published_at.desc())
    )
    found: dict[InterviewerRole, _Persona] = {}
    for values in rows:
        # An interviewer in another language cannot hold an English interview
        if values and str(values["language"]).startswith("en"):
            role = InterviewerRole(values["role"])
            found.setdefault(
                role,
                _Persona(
                    role=role,
                    name=values["name"],
                    voice=VOICES[Voice(values["voice"])],
                    instructions=values["instructions"],
                    tone=TONES[role],
                ),
            )
    for name, role_name, voice, instructions in STARTER_INTERVIEWERS:
        role = InterviewerRole(role_name)
        found.setdefault(
            role, _Persona(role, name, VOICES[voice], instructions, TONES[role])
        )
    return found


async def _load_skills(session: AsyncSession, application: Application) -> list[_Skill]:
    if application.campaign_job_id is not None:
        rows = await campaign_service.list_job_skills(
            session, application.campaign_job_id
        )
    else:
        rows = (
            await session.scalars(
                select(JobSkill)
                .where(
                    JobSkill.job_id == application.job_id,
                    JobSkill.organisation_id == application.organisation_id,
                    JobSkill.deleted_at.is_(None),
                )
                .order_by(JobSkill.position, JobSkill.created_at)
            )
        ).all()
    skills = [_Skill(id=row.id, name=row.name, need=row.need) for row in rows]
    # Required ones first. The order inside each group stays
    skills.sort(key=lambda skill: skill.need != "required")
    return skills[:MAX_SKILLS]


async def _load_claims(session: AsyncSession, application_id: str) -> dict[str, str]:
    """The resume line for each skill that the resume clearly shows."""
    items = await session.scalar(
        select(Resume.match_items).where(
            Resume.application_id == application_id, Resume.deleted_at.is_(None)
        )
    )
    return {
        item["skill_id"]: str(item.get("quote") or "")[:300]
        for item in items or []
        if item.get("result") == MatchResult.MATCHED
    }


def _plan_direct(
    job_title: str, skills: Sequence[_Skill], claims: dict[str, str]
) -> list[_Planned]:
    """Without a campaign there is no question bank, so the job's skills decide."""
    questions = [
        _Planned(
            asked_by=InterviewerRole.HR,
            text=INTRODUCTION_QUESTION.format(job=job_title),
            skill=GENERAL_SKILL,
            source=live_contract.PlanSourceType.JD,
        )
    ]
    for skill in skills:
        is_claimed = skill.id in claims
        text = CLAIMED_SKILL_QUESTION if is_claimed else NEEDED_SKILL_QUESTION
        questions.append(
            _Planned(
                asked_by=InterviewerRole.DOMAIN,
                text=text.format(skill=skill.name),
                skill=skill.name,
                source=(
                    live_contract.PlanSourceType.RESUME
                    if is_claimed
                    else live_contract.PlanSourceType.JD
                ),
                is_mandatory=skill.need == "required",
            )
        )
    questions.append(
        _Planned(
            asked_by=InterviewerRole.MANAGER,
            text=OWNERSHIP_QUESTION,
            skill=OWNERSHIP_SKILL,
            source=live_contract.PlanSourceType.JD,
        )
    )
    return questions


def _share_seconds(
    total: int, parts: Sequence[tuple[int | None, int]], round_minutes: int
) -> list[int]:
    """Divide the time. Each part is (minutes HR chose, number of questions).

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
    return [max(MIN_SECTION_SECONDS, int(total * share / whole)) for share in shares]


def _build_item(
    question: _Planned, position: int, agent_id: str
) -> live_contract.PlanItem:
    return live_contract.PlanItem(
        plan_item_id=question.id or generate_id(),
        ord=position,
        source=question.source,
        text=question.text,
        skill=question.skill,
        difficulty=live_contract.Difficulty(question.difficulty),
        is_mandatory=question.is_mandatory,
        follow_up=question.follow_up,
        kind=(
            live_contract.ItemKind.PRACTICAL
            if question.is_practical
            else live_contract.ItemKind.SPOKEN
        ),
        agent_id=agent_id,
        time_limit_s=question.time_limit_s,
    )


def _choose_round_skills(step: CampaignStep, skills: Sequence[_Skill]) -> list[_Skill]:
    """What the round is about. Without a choice, every skill of the job."""
    return [skill for skill in skills if skill.id in step.skill_ids] or list(skills)


def _describe_experience(job: Job) -> str:
    """Such as "5 to 8 years". The agent reads the level of its questions from it."""
    low, high = (
        None if years is None else f"{years.normalize():f}"
        for years in (job.experience_min, job.experience_max)
    )
    if low is not None and high is not None:
        return f"{low} years" if low == high else f"{low} to {high} years"
    if low is not None:
        return f"{low} years or more"
    return f"up to {high} years" if high is not None else ""


def _build_sections(
    step: CampaignStep,
    agent_ids: dict[InterviewerRole, str],
    skills: Sequence[_Skill],
    claims: dict[str, str],
    seconds: int,
) -> list[live_contract.PlanRound]:
    """One round for each section, in the order that HR chose.

    AI writes the questions during the call, from the job, its level, the resume and who
    asks. Prepared questions are not used. So an item only holds a place for a question.
    """
    setup = round_utils.read_interview_setup(step)
    durations = _share_seconds(
        seconds, [(lead.minutes, 1) for lead in setup.interviewers], step.minutes
    )
    chosen = _choose_round_skills(step, skills)
    names = [skill.name for skill in chosen] or [GENERAL_SKILL]
    lines = {
        skill.name for skill in chosen if setup.resume_percent and claims.get(skill.id)
    }
    known = {skill.name for skill in skills}
    rounds = []
    # Two experts do not start with the same skill
    start = 0
    for number, (lead, duration) in enumerate(
        zip(setup.interviewers, durations, strict=True)
    ):
        fallbacks = FALLBACK_QUESTIONS[lead.role]
        most = lead.max_questions or MAX_SECTION_QUESTIONS
        count = min(max(1, duration // SECONDS_PER_QUESTION), most)
        places = [names[(start + index) % len(names)] for index in range(count)]
        if lead.role in EXPERT_ROLES:
            start += count
        rounds.append(
            live_contract.PlanRound(
                round_id=generate_id(),
                ord=number,
                name=lead.section,
                type=live_contract.RoundType.CONVERSATION,
                lead_agent_id=agent_ids[lead.role],
                duration_s=duration,
                target_questions=count,
                max_followups=lead.max_follow_ups,
                items=[
                    _build_item(
                        _Planned(
                            asked_by=lead.role,
                            text=fallbacks[position % len(fallbacks)],
                            skill=skill,
                            source=(
                                live_contract.PlanSourceType.RESUME
                                if skill in lines
                                else live_contract.PlanSourceType.JD
                            ),
                            # Every section asks at least one, also when time is short
                            is_mandatory=position == 0,
                        ),
                        position,
                        agent_ids[lead.role],
                    )
                    for position, skill in enumerate(places)
                ],
                probe_topics=(
                    [lead.extra_question_skill]
                    if lead.extra_question_skill in known
                    else []
                ),
                skills=names,
            )
        )
    return rounds


def _build_panel(
    planned: Sequence[_Planned],
    agent_ids: dict[InterviewerRole, str],
    skills: Sequence[_Skill],
    seconds: int,
) -> live_contract.PlanRound:
    """One round, so that the panel can speak in any order."""
    # What fits, but always every mandatory question
    mandatory = sum(question.is_mandatory for question in planned)
    target = min(len(planned), max(mandatory, seconds // SECONDS_PER_QUESTION))
    return live_contract.PlanRound(
        round_id=generate_id(),
        ord=0,
        name=ROUND_NAME,
        type=live_contract.RoundType.CONVERSATION,
        lead_agent_id=agent_ids[InterviewerRole.HR],
        panel_agent_ids=[
            agent_ids[InterviewerRole.DOMAIN],
            agent_ids[InterviewerRole.MANAGER],
        ],
        duration_s=seconds,
        target_questions=target,
        max_followups=MAX_FOLLOW_UPS,
        items=[
            _build_item(question, index, agent_ids[InterviewerRole(question.asked_by)])
            for index, question in enumerate(planned)
        ],
        probe_topics=[skill.name for skill in skills],
    )


def _shorten(text: str, limit: int) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[:limit].rpartition(" ")[0] + "…"


def describe_discussion(
    application: Application, setup: DiscussionSetup, *, minutes: int, seed: str
) -> DiscussionIntro:
    """What the candidate sees before the call. The people are the same in it."""
    return discussion_utils.describe(
        setup,
        minutes=discussion_utils.limit_minutes(minutes),
        taken_names=[first_name(application.name)],
        seed=seed,
    )


def _is_discussion(step: CampaignStep | None) -> bool:
    return step is not None and step.kind == StepKind.GROUP_DISCUSSION


async def build_plan(
    session: AsyncSession,
    application: Application,
    step: CampaignStep | None,
    request: PlanRequest,
) -> live_contract.LivePlan:
    """The complete plan of one interview. It is saved once and never changes.

    `step` is the round, or None for an interview without a campaign. A group discussion
    is a call of its own, without interviewers.
    """
    row = (
        await session.execute(
            select(Job, Organisation)
            .join(Organisation, Organisation.id == Job.organisation_id)
            .where(
                Job.id == application.job_id,
                Job.organisation_id == application.organisation_id,
                Job.deleted_at.is_(None),
                Organisation.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise PlanNotPossibleError
    job, organisation = row[0], row[1]
    skills = await _load_skills(session, application)
    claims = await _load_claims(session, application.id)
    title = job.title.strip() or "open"

    own = [
        _Planned(
            asked_by=question.asked_by,
            text=question.text,
            skill=question.skill or GENERAL_SKILL,
            source=live_contract.PlanSourceType.BANK,
            is_practical=question.is_practical,
        )
        for question in request.questions
    ]
    if application.campaign_job_id is not None and step is None:
        raise PlanNotPossibleError
    planned: list[_Planned] = []
    if _is_discussion(step):
        if request.discussion is None:
            raise PlanNotPossibleError
    elif step is None:
        planned = own + _plan_direct(title, skills, claims)

    personas = await load_personas(session, step)
    agent_ids = {persona.role: generate_id() for persona in personas}
    minutes = request.minutes
    if _is_discussion(step):
        minutes = discussion_utils.limit_minutes(minutes)
    total = minutes * 60
    closing = round(
        min(max(total * CLOSING_SHARE, MIN_CLOSING_SECONDS), MAX_CLOSING_SECONDS)
    )
    try:
        rounds: list[live_contract.PlanRound | live_contract.DiscussionRound] = []
        if step is None:
            rounds += [_build_panel(planned, agent_ids, skills, total - closing)]
        elif request.discussion is not None and _is_discussion(step):
            rounds += [
                discussion_utils.build_round(
                    request.discussion,
                    minutes=minutes,
                    taken_names=[first_name(application.name)],
                    seed=request.discussion_seed,
                    has_extra_time=application.extra_time,
                )
            ]
        else:
            rounds += _build_sections(step, agent_ids, skills, claims, total - closing)
        return live_contract.LivePlan(
            contract_version=4,
            interview_id=request.interview_id,
            mode=live_contract.Mode.HIRING,
            language="en",
            candidate=live_contract.PlanCandidate(
                first_name=first_name(application.name)
            ),
            job=live_contract.PlanJob(
                title=title,
                responsibilities=_shorten(job.description, MAX_JOB_TEXT),
                experience=_describe_experience(job),
                skills=[
                    live_contract.PlanSkill(
                        name=skill.name,
                        need=skill.need,
                        is_claimed=skill.id in claims,
                        resume_quote=claims.get(skill.id, ""),
                    )
                    for skill in skills
                ],
            ),
            company_blurb=(
                COMPANY_BLURB.format(
                    name=organisation.name, industry=organisation.industry
                )
                if organisation.industry
                else organisation.name
            ),
            next_steps=NEXT_STEPS,
            recording=live_contract.RecordingMode(request.recording),
            place=live_contract.Place(request.place),
            settings=live_contract.PlanSettings(
                total_duration_s=total,
                answer_time_limit_s=ANSWER_LIMIT_SECONDS,
                closing_s=closing,
                is_ai_led=step is not None and not _is_discussion(step),
            ),
            agents=[
                live_contract.PlanAgent(
                    agent_id=agent_ids[persona.role],
                    role_type=ROLE_TYPES[persona.role],
                    display_name=persona.name,
                    voice=persona.voice,
                    tone=persona.tone,
                    strictness=persona.strictness,
                    focus_skills=list(
                        dict.fromkeys(
                            question.skill
                            for question in planned
                            if question.asked_by == persona.role
                        )
                    ),
                    instructions=persona.instructions,
                )
                for persona in personas
            ],
            rounds=rounds,
        )
    except ValidationError as exc:
        # The fields only: their values can hold personal data
        fields = [".".join(map(str, error["loc"])) for error in exc.errors()]
        logger.error("Live plan not valid: %s", fields)
        raise PlanNotPossibleError from exc
