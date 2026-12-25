"""Builds the live plan: everything the AI interviewers may know, and nothing else.

Expected points, score guides, weights, pass marks, notes and earlier marks are never
read here, so they cannot reach a live interview. The evaluation reads them itself.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import groupby

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai_interviewers.constants import STARTER_INTERVIEWERS, Voice
from src.ai_interviewers.models import AiInterviewer
from src.campaigns import service as campaign_service
from src.campaigns.constants import Tone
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
from src.interviews import service as interview_service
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


async def _plan_campaign(
    session: AsyncSession,
    application: Application,
    step: CampaignStep,
    skills: Sequence[_Skill],
) -> list[_Planned]:
    names = {skill.id: skill.name for skill in skills}
    planned = await interview_service.build_question_plan(session, application, step)
    return [
        _Planned(
            asked_by=question.asked_by,
            text=question.body,
            skill=names.get(question.skill_id, GENERAL_SKILL),
            source=(
                live_contract.PlanSourceType.RESUME
                if question.is_about_resume
                else live_contract.PlanSourceType.BANK
            ),
            # Everyone gets the approved questions. Those about the resume can wait
            is_mandatory=not question.is_about_resume,
            follow_up=question.follow_up,
            difficulty=question.difficulty,
            time_limit_s=question.answer_seconds,
            id=question.key,
        )
        for question in planned
    ]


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


def _place_in_sections(
    planned: Sequence[_Planned], leads: Sequence[SectionLead]
) -> list[_Planned]:
    """A question of a role that has no section goes to the expert's section."""
    roles = [lead.role for lead in leads]
    expert = round_utils.choose_expert(roles)
    return [
        question if question.asked_by in roles else replace(question, asked_by=expert)
        for question in planned
    ]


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


def _build_sections(
    step: CampaignStep,
    planned: Sequence[_Planned],
    agent_ids: dict[InterviewerRole, str],
    skills: Sequence[_Skill],
    seconds: int,
    round_minutes: int,
) -> list[live_contract.PlanRound]:
    """One round for each section, in the order that HR chose."""
    leads = {
        lead.role: lead for lead in round_utils.read_interview_setup(step).interviewers
    }
    order = list(agent_ids)
    ordered = sorted(planned, key=lambda q: order.index(InterviewerRole(q.asked_by)))
    sections = [
        (leads[InterviewerRole(role)], list(rows))
        for role, rows in groupby(ordered, key=lambda question: question.asked_by)
    ]
    durations = _share_seconds(
        seconds, [(lead.minutes, len(rows)) for lead, rows in sections], round_minutes
    )
    names = {skill.name for skill in skills}
    return [
        live_contract.PlanRound(
            round_id=generate_id(),
            ord=number,
            name=lead.section,
            type=live_contract.RoundType.CONVERSATION,
            lead_agent_id=agent_ids[lead.role],
            duration_s=duration,
            target_questions=len(rows),
            max_followups=lead.max_follow_ups,
            items=[
                _build_item(question, position, agent_ids[lead.role])
                for position, question in enumerate(rows)
            ],
            probe_topics=(
                [lead.extra_question_skill]
                if lead.extra_question_skill in names
                else []
            ),
        )
        for number, ((lead, rows), duration) in enumerate(
            zip(sections, durations, strict=True)
        )
    ]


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


def _taken_names(application: Application, personas: Sequence[_Persona]) -> list[str]:
    return [first_name(application.name), *(persona.name for persona in personas)]


async def describe_discussion(
    session: AsyncSession,
    application: Application,
    step: CampaignStep | None,
    setup: DiscussionSetup,
    *,
    minutes: int,
    seed: str,
) -> DiscussionIntro | None:
    """What the candidate sees before the call. None when there is no time for it."""
    discussion_minutes = discussion_utils.find_minutes(
        setup, minutes, has_extra_time=application.extra_time
    )
    if not discussion_minutes:
        return None
    personas = await load_personas(session, step)
    return discussion_utils.describe(
        setup,
        minutes=discussion_minutes,
        taken_names=_taken_names(application, personas),
        seed=seed,
    )


async def build_plan(
    session: AsyncSession,
    application: Application,
    step: CampaignStep | None,
    request: PlanRequest,
) -> live_contract.LivePlan:
    """The complete plan of one interview. It is saved once and never changes.

    `step` is the interview round, or None for an interview without a campaign.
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
    if step is not None:
        leads = round_utils.read_interview_setup(step).interviewers
        questions = own + await _plan_campaign(session, application, step, skills)
        planned = _place_in_sections(questions, leads)
    else:
        planned = own + _plan_direct(title, skills, claims)
    if not planned:
        raise PlanNotPossibleError

    personas = await load_personas(session, step)
    agent_ids = {persona.role: generate_id() for persona in personas}
    total = request.minutes * 60
    discussion_minutes = 0
    if request.discussion is not None:
        discussion_minutes = discussion_utils.find_minutes(
            request.discussion,
            request.minutes,
            has_extra_time=application.extra_time,
        )
    interview = total - discussion_minutes * 60
    closing = round(
        min(max(interview * CLOSING_SHARE, MIN_CLOSING_SECONDS), MAX_CLOSING_SECONDS)
    )
    try:
        rounds: list[live_contract.PlanRound | live_contract.DiscussionRound] = []
        if step is None:
            rounds += [_build_panel(planned, agent_ids, skills, interview - closing)]
        else:
            rounds += _build_sections(
                step,
                planned,
                agent_ids,
                skills,
                interview - closing,
                # With extra time, the discussion takes more than HR chose
                max(1, round(step.minutes * interview / total)),
            )
        if request.discussion is not None and discussion_minutes:
            discussion = discussion_utils.build_round(
                request.discussion,
                minutes=discussion_minutes,
                taken_names=_taken_names(application, personas),
                seed=request.discussion_seed,
                has_extra_time=application.extra_time,
            )
            rounds = [
                discussion,
                *(r.model_copy(update={"ord": r.ord + 1}) for r in rounds),
            ]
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
