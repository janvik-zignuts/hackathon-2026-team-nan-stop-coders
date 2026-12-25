"""Prepares the interview questions about one candidate's resume."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai import service as ai_service
from src.ai.config import ai_settings
from src.attempts.utils import is_quote_in, mentions_honesty
from src.audit.service import record_event
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns import service as campaign_service
from src.campaigns.models import Campaign, CampaignSkill, CampaignStep
from src.campaigns.schemas import InterviewSetup
from src.candidates.constants import MAX_AI_CHARACTERS
from src.candidates.models import Application, Candidate, Resume
from src.candidates.utils import (
    SkillToMatch,
    extract_text,
    match_words,
    remove_personal_details,
)
from src.database import async_session_factory
from src.files.models import FileAsset
from src.interviews import service
from src.interviews.constants import (
    RESUME_QUESTIONS_FEATURE,
    RESUME_QUESTIONS_INSTRUCTIONS,
    RESUME_QUESTIONS_PROMPT_VERSION,
    AuditAction,
    QuestionsErrorCode,
)
from src.interviews.models import CandidateQuestion
from src.interviews.schemas import SuggestedResumeQuestion, SuggestedResumeQuestions
from src.interviews.utils import is_personal, remove_personal_lines
from src.jobs.models import Job
from src.questions import service as question_service
from src.questions.constants import DEFAULT_FOLLOW_UP, MAX_EXPECTED_POINTS
from src.rounds import utils as round_utils
from src.storage import client as storage_client

MAX_BODY_LENGTH = 1000
MAX_POINT_LENGTH = 300
MAX_QUOTE_LENGTH = 500


@dataclass
class ResumeToAsk:
    """What the questions are made from. The name never goes to the AI."""

    step: CampaignStep
    setup: InterviewSetup
    skills: list[CampaignSkill]
    must_ask: list[str]
    position: dict[str, object]
    file_id: str
    storage_key: str
    text: str
    names: list[str]
    email: str
    phone: str

    @property
    def wanted(self) -> int:
        return round_utils.count_resume_questions(self.setup, len(self.must_ask))


async def prepare_resume_questions(job: BackgroundJob) -> None:
    """Replace the questions of one candidate. Without a usable resume there are none."""
    async with async_session_factory() as session:
        found = await _load(session, job)
    if found is None or not found.wanted:
        return
    text = found.text
    if not text:
        content = await storage_client.download(found.storage_key)
        extension = f".{found.storage_key.rsplit('.', 1)[-1]}"
        text = await asyncio.to_thread(extract_text, content, extension)
    resume = remove_personal_lines(
        remove_personal_details(
            text,
            names=found.names,
            email=found.email,
            phone=found.phone,
            skill_names=[skill.name for skill in found.skills],
        )
    )[:MAX_AI_CHARACTERS]
    if not resume.strip():
        return
    is_simulated = ai_settings.AI_PROVIDER == "demo"
    questions = (
        _prepare_examples(found, resume)
        if is_simulated
        else await _ask_ai(job, found, resume)
    )
    await _save(job, found, questions, is_simulated=is_simulated)


async def _load(session: AsyncSession, job: BackgroundJob) -> ResumeToAsk | None:
    """None when the person left, or when there is nothing to prepare any more."""
    row = (
        await session.execute(
            select(Application, Candidate, Resume, FileAsset, Campaign, Job)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .join(Resume, Resume.application_id == Application.id)
            .join(FileAsset, FileAsset.id == Resume.file_id)
            .join(Campaign, Campaign.id == Application.campaign_id)
            .join(Job, Job.id == Application.job_id)
            .where(
                Application.id == job.subject_id,
                Application.organisation_id == job.organisation_id,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
                Candidate.deleted_at.is_(None),
                Resume.deleted_at.is_(None),
                FileAsset.deleted_at.is_(None),
                Campaign.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        return None
    application, candidate, resume, file, campaign, position = row
    step = await service.find_interview_step(session, application)
    if step is None or await service.has_started(session, application.id, step.id):
        return None
    skills = await campaign_service.list_job_skills(session, step.campaign_job_id)
    questions = await question_service.list_interview_questions(
        session, step.campaign_job_id, step_id=step.id
    )
    return ResumeToAsk(
        step=step,
        setup=round_utils.read_interview_setup(step),
        # Only the approved skills of this round
        skills=[skill for skill in skills if skill.id in step.skill_ids] or skills,
        must_ask=[question.body for question in questions],
        position=await campaign_service.describe_job(session, campaign, position),
        file_id=file.id,
        storage_key=file.storage_key,
        text=resume.text_content,
        names=[application.name, candidate.name],
        email=candidate.email,
        phone=application.phone,
    )


async def _ask_ai(
    job: BackgroundJob, found: ResumeToAsk, resume: str
) -> list[dict[str, Any]]:
    answer = await ai_service.generate_checked(
        SuggestedResumeQuestions,
        find_problems=lambda answer: _find_problems(answer, found, resume),
        instructions=RESUME_QUESTIONS_INSTRUCTIONS,
        content={
            "job": found.position,
            "skills": [
                {"name": skill.name, "topics": skill.topics} for skill in found.skills
            ],
            "interviewers": [
                lead.model_dump(mode="json") for lead in found.setup.interviewers
            ],
            "must_ask_questions": found.must_ask,
            "number_of_questions": found.wanted,
            "resume": resume,
        },
        feature=RESUME_QUESTIONS_FEATURE,
        prompt_version=RESUME_QUESTIONS_PROMPT_VERSION,
        organisation_id=job.organisation_id,
    )
    return _keep_valid(answer.questions, found, resume)


def _find_problems(
    answer: SuggestedResumeQuestions, found: ResumeToAsk, resume: str
) -> list[str]:
    """Too few questions are fine: some resumes say little about the skills."""
    names = {skill.name.casefold() for skill in found.skills}
    problems: list[str] = []
    for number, item in enumerate(answer.questions, start=1):
        if round_utils.clean(item.skill).casefold() not in names:
            problems.append(f"Question {number}: use only skill names from the list.")
        if not is_quote_in(item.resume_quote, [resume]):
            problems.append(f"Question {number}: copy `resume_quote` word for word.")
        if _is_not_allowed(item):
            problems.append(
                f"Question {number}: ask only about work, nothing personal."
            )
    return problems


def _is_not_allowed(item: SuggestedResumeQuestion) -> bool:
    texts = [item.body, item.follow_up, *item.expected_points]
    return is_personal(*texts, item.resume_quote) or any(
        mentions_honesty(text) for text in texts
    )


def _keep_valid(
    suggested: Sequence[SuggestedResumeQuestion], found: ResumeToAsk, resume: str
) -> list[dict[str, Any]]:
    """The questions that keep every rule. The others are left out."""
    clean, clean_list = round_utils.clean, round_utils.clean_list
    skills = {skill.name.casefold(): skill for skill in found.skills}
    roles = [lead.role for lead in found.setup.interviewers]
    taken = {body.casefold() for body in found.must_ask}
    kept: list[dict[str, Any]] = []
    for item in suggested:
        skill = skills.get(clean(item.skill).casefold())
        body = clean(item.body, MAX_BODY_LENGTH)
        if (
            skill is None
            or not body
            or body.casefold() in taken
            or not is_quote_in(item.resume_quote, [resume])
            or _is_not_allowed(item)
        ):
            continue
        taken.add(body.casefold())
        kept.append(
            {
                "skill_id": skill.id,
                "asked_by": item.asked_by
                if item.asked_by in roles
                else round_utils.choose_expert(roles),
                "body": body,
                "follow_up": clean(item.follow_up, MAX_BODY_LENGTH)
                or DEFAULT_FOLLOW_UP,
                "expected_points": clean_list(
                    item.expected_points,
                    limit=MAX_EXPECTED_POINTS,
                    length=MAX_POINT_LENGTH,
                ),
                "resume_quote": clean(item.resume_quote, MAX_QUOTE_LENGTH),
            }
        )
    return kept[: found.wanted]


def _prepare_examples(found: ResumeToAsk, resume: str) -> list[dict[str, Any]]:
    """For AI_PROVIDER=demo: one question for each skill that the resume names."""
    items = match_words(
        [
            SkillToMatch(id=skill.id, name=skill.name, weight=skill.weight)
            for skill in found.skills
        ],
        resume,
    )
    names = {skill.id: skill.name for skill in found.skills}
    expert = round_utils.choose_expert([lead.role for lead in found.setup.interviewers])
    return _keep_valid(
        [
            SuggestedResumeQuestion(
                skill=names[item["skill_id"]],
                asked_by=expert,
                body=(
                    f"Your resume mentions {names[item['skill_id']]}. Tell me about one "
                    "piece of work where you used it. What was your part?"
                ),
                follow_up="What was the result?",
                expected_points=[
                    "Describes one real piece of work",
                    "Explains their own part",
                    "Names a result",
                ],
                resume_quote=item["quote"],
            )
            for item in items
            if item["quote"]
        ],
        found,
        resume,
    )


async def _save(
    job: BackgroundJob,
    found: ResumeToAsk,
    questions: Sequence[dict[str, Any]],
    *,
    is_simulated: bool,
) -> None:
    async with async_session_factory() as session:
        # Starting the interview takes the same lock
        application = await session.scalar(
            select(Application)
            .where(
                Application.id == job.subject_id,
                Application.organisation_id == job.organisation_id,
                Application.deleted_at.is_(None),
                Application.withdrawn_at.is_(None),
            )
            .with_for_update()
        )
        if application is None or await service.has_started(
            session, application.id, found.step.id
        ):
            return
        file_id = await session.scalar(
            select(Resume.file_id).where(
                Resume.application_id == application.id, Resume.deleted_at.is_(None)
            )
        )
        if file_id != found.file_id:
            raise JobFailedError(QuestionsErrorCode.RESUME_CHANGED, can_retry=True)
        old = await service.list_resume_questions(
            session, application.id, found.step.id
        )
        if any(row.edited_at and row.edited_at > job.created_at for row in old):
            # Someone changed one after asking for new ones, and their work comes first
            return
        for row in old:
            row.mark_deleted(None)
        session.add_all(
            CandidateQuestion(
                organisation_id=application.organisation_id,
                application_id=application.id,
                step_id=found.step.id,
                file_id=found.file_id,
                position=position,
                **values,
            )
            for position, values in enumerate(questions)
        )
        record_event(
            session,
            action=AuditAction.QUESTIONS_PREPARED,
            entity_type=Application.__tablename__,
            entity_id=application.id,
            organisation_id=application.organisation_id,
            after={
                "questions": len(questions),
                "simulated": is_simulated,
                # Empty when it started by itself with the interview time
                "requested_by": job.created_by,
            },
        )
        await session.commit()
