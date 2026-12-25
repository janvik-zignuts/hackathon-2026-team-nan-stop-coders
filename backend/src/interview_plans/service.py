"""Builds the live plan: everything the AI interviewers may know, and nothing else.

Expected points, score guides, weights, pass marks, notes and earlier marks are never
read here, so they cannot reach a live interview. The evaluation reads them itself.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai_interviewers.constants import STARTER_INTERVIEWERS, Voice
from src.ai_interviewers.models import AiInterviewer
from src.campaigns import service as campaign_service
from src.candidates.constants import MatchResult
from src.candidates.models import Application, Resume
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
    NEEDED_SKILL_QUESTION,
    NEXT_STEPS,
    OWNERSHIP_QUESTION,
    OWNERSHIP_SKILL,
    PANEL_ORDER,
    ROUND_NAME,
    SECONDS_PER_QUESTION,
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
from src.questions.constants import InterviewerRole
from voice_agent import contract as live_contract

logger = logging.getLogger(__name__)

ROLE_TYPES = {
    InterviewerRole.HR: live_contract.RoleType.HR,
    InterviewerRole.DOMAIN: live_contract.RoleType.TECHNICAL,
    InterviewerRole.MANAGER: live_contract.RoleType.MANAGER,
}


@dataclass(frozen=True)
class _Persona:
    role: InterviewerRole
    name: str
    voice: Voice
    instructions: str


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
    # Of the question bank, so that a recorded question leads back to it
    id: str | None = None


async def load_personas(session: AsyncSession) -> list[_Persona]:
    """The newest published interviewer of each role, or the starter one."""
    rows = await session.scalars(
        select(AiInterviewer.published)
        .where(AiInterviewer.published.is_not(None), AiInterviewer.deleted_at.is_(None))
        .order_by(AiInterviewer.published_at.desc())
    )
    found: dict[str, _Persona] = {}
    for values in rows:
        # An interviewer in another language cannot hold an English interview
        if values and str(values["language"]).startswith("en"):
            found.setdefault(
                values["role"],
                _Persona(
                    role=InterviewerRole(values["role"]),
                    name=values["name"],
                    voice=Voice(values["voice"]),
                    instructions=values["instructions"],
                ),
            )
    for name, role, voice, instructions in STARTER_INTERVIEWERS:
        found.setdefault(
            role, _Persona(InterviewerRole(role), name, voice, instructions)
        )
    return [found[role] for role in PANEL_ORDER]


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
    session: AsyncSession, application: Application, skills: Sequence[_Skill]
) -> list[_Planned]:
    names = {skill.id: skill.name for skill in skills}
    planned = await interview_service.build_question_plan(session, application)
    return [
        _Planned(
            asked_by=question.asked_by,
            text=question.body,
            skill=names.get(question.skill_id, GENERAL_SKILL),
            source=live_contract.PlanSourceType.BANK,
            follow_up=question.follow_up,
            id=question.question_id or question.test_question_id,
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


def _shorten(text: str, limit: int) -> str:
    text = text.strip()
    return text if len(text) <= limit else text[:limit].rpartition(" ")[0] + "…"


async def build_plan(
    session: AsyncSession, application: Application, request: PlanRequest
) -> live_contract.LivePlan:
    """The complete plan of one interview. It is saved once and never changes."""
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
    if application.campaign_job_id is not None:
        planned = own + await _plan_campaign(session, application, skills)
    else:
        planned = own + _plan_direct(title, skills, claims)
    if not planned:
        raise PlanNotPossibleError

    personas = await load_personas(session)
    agent_ids = {persona.role: generate_id() for persona in personas}
    total = request.minutes * 60
    closing = round(
        min(max(total * CLOSING_SHARE, MIN_CLOSING_SECONDS), MAX_CLOSING_SECONDS)
    )
    # What fits, but always every mandatory question
    mandatory = sum(question.is_mandatory for question in planned)
    target = min(
        len(planned), max(mandatory, (total - closing) // SECONDS_PER_QUESTION)
    )
    try:
        return live_contract.LivePlan(
            contract_version=3,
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
                    voice=VOICES[persona.voice],
                    tone=TONES[persona.role],
                    strictness="medium",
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
            # One round, so that the panel can speak in any order
            rounds=[
                live_contract.PlanRound(
                    round_id=generate_id(),
                    ord=0,
                    name=ROUND_NAME,
                    type=live_contract.RoundType.CONVERSATION,
                    lead_agent_id=agent_ids[InterviewerRole.HR],
                    panel_agent_ids=[
                        agent_ids[InterviewerRole.DOMAIN],
                        agent_ids[InterviewerRole.MANAGER],
                    ],
                    duration_s=total - closing,
                    target_questions=target,
                    max_followups=MAX_FOLLOW_UPS,
                    items=[
                        live_contract.PlanItem(
                            plan_item_id=question.id or generate_id(),
                            ord=index,
                            source=question.source,
                            text=question.text,
                            skill=question.skill,
                            difficulty=live_contract.Difficulty.MEDIUM,
                            is_mandatory=question.is_mandatory,
                            follow_up=question.follow_up,
                            kind=(
                                live_contract.ItemKind.PRACTICAL
                                if question.is_practical
                                else live_contract.ItemKind.SPOKEN
                            ),
                            agent_id=agent_ids[InterviewerRole(question.asked_by)],
                        )
                        for index, question in enumerate(planned)
                    ],
                    probe_topics=[skill.name for skill in skills],
                )
            ],
        )
    except ValidationError as exc:
        # The fields only: their values can hold personal data
        fields = [".".join(map(str, error["loc"])) for error in exc.errors()]
        logger.error("Live plan not valid: %s", fields)
        raise PlanNotPossibleError from exc
