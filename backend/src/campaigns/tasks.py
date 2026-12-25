"""Suggests skills, rules, steps and questions for one job of a campaign."""

import json
from collections.abc import Sequence
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai import service as ai_service
from src.ai.config import ai_settings
from src.ai.constants import AIErrorCode
from src.audit import service as audit_service
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns import service
from src.campaigns.constants import (
    ApprovalPart,
    CampaignStatus,
    CampaignTemplate,
    Monitoring,
    StepKind,
)
from src.campaigns.models import (
    Campaign,
    CampaignJob,
    CampaignRule,
    CampaignSkill,
    CampaignStep,
)
from src.campaigns.utils import find_blocked_word
from src.database import async_session_factory
from src.jobs import service as campaign_job_service
from src.jobs.service import LinkedJob
from src.models import generate_id
from src.questions import constants as question_constants
from src.questions import schemas as question_schemas
from src.questions import service as question_service
from src.questions import utils as question_utils
from src.questions.constants import QuestionSource, QuestionType
from src.questions.models import InterviewQuestion, TestQuestion

FEATURE = "setup_draft"
PROMPT_VERSION = "3"

MAX_SKILLS = 6
MAX_NAME_LENGTH = 120
MAX_TEXT_LENGTH = 1000
MAX_RULE_VALUES = 20
MAX_SUGGESTED_QUESTIONS = 12
# minutes, share and pass mark, when neither the campaign nor the AI gives any
DEFAULT_STEPS = {StepKind.TEST: (20, 40, 50), StepKind.INTERVIEW: (15, 60, 60)}
# The other templates have no coding
CODE_TEMPLATES = {CampaignTemplate.CAMPUS}

FAIRNESS_RULE = (
    "Never use, mention or hint at accent, appearance, emotion, confidence, "
    "personality, disability, health, age, gender, religion, caste, race, marital "
    "status or pregnancy. This also covers wording that stands for one of them, such "
    "as 'native speaker' or 'young team'. If the job description asks for one of them, "
    "leave it out. You only prepare material that a person checks. Never say who "
    "should be hired, rejected or ranked."
)
SETUP_INSTRUCTIONS = f"""\
You help a hiring team prepare one job of a hiring campaign. The user message is JSON
with the job title and description. Write simple English.

- skills: 3 to 6 different skills that a person can show in a written or spoken answer.
  `need` is `required` or `preferred`. `weight` is the share in percent; all weights
  together make 100. `reason` is one sentence that says what in the job description
  asks for it. `score_guide` says in one sentence each what a low, middle and high
  answer looks like.
- rules: only what the job description clearly states. Use null or an empty list for
  everything else, and never guess. `year_from` and `year_to` are graduation years.
  `min_marks` is a percentage; leave it null when the text uses another scale.
  `min_experience` is in years.
- steps: one entry for each step kind in the message. `minutes` is 5 to 90, `weight` is
  the share of the total score, and all weights together make 100. `pass_mark` is 0 to
  100.

{FAIRNESS_RULE}"""
QUESTION_INSTRUCTIONS = f"""\
You write questions for one job of a hiring campaign. The user message is JSON with the
job title, the job description and the list of skills. Write simple English. Every
question uses one skill name exactly as it is in the list. Cover every skill.

- test_questions: 6 to 8 questions, mostly `choice`, then `written`, and at most one
  `case`.
  `marks` is the weight: about 5 for choice, 10 for written and 20 for case or code.
  `choice` has 4 different options and one that is clearly correct; `correct_option` is
  its index, starting at 0, and its place changes between questions. Other types have no
  options and a null `correct_option`.
  Every type except `choice` has 2 to 5 short `expected_points`: what a good answer
  covers.
- {{code_rule}}
- interview_questions: 2 asked by `hr`, 3 by `domain` and 2 by `manager`. They are spoken
  aloud, so keep each to one or two sentences. Each has one `follow_up` question and 2 to
  5 `expected_points`.
- The text of a question must not give away its answer.

{FAIRNESS_RULE}"""
CODE_RULE = (
    "Add exactly one easy `code` question. The program reads standard input and prints "
    "its answer. `code` has starter code for python and javascript that does not solve "
    "the task, 2 sample tests and 4 hidden tests with correct outputs. `code` is null "
    "for every other question."
)
NO_CODE_RULE = "Do not write `code` questions. `code` is always null."


async def suggest_setup(job: BackgroundJob) -> None:
    """Replace the setup of a job with new suggestions. Nothing is approved by it."""
    async with async_session_factory() as session:
        campaign, linked = await _load_job(session, job, for_update=False)
        steps = await service.list_job_steps(session, linked.link.id)
        position = {"title": linked.job.title, "description": linked.job.description}
    template = CampaignTemplate(campaign.template)
    kinds = [StepKind(step.kind) for step in steps] or list(DEFAULT_STEPS)

    simulated = ai_settings.AI_PROVIDER == "demo"
    if simulated:
        setup, questions = question_utils.PREPARED_SUGGESTIONS[template]
        skills = _check_skills(setup.skills)
    else:
        setup = await _ask_for_setup(campaign, position, kinds)
        skills = _check_skills(setup.skills)
        questions = await _ask_for_questions(campaign, position, template, skills)

    test_questions = _check_test_questions(questions.test_questions, template, skills)
    interview_questions = _check_interview_questions(
        questions.interview_questions, skills
    )
    if not test_questions and not interview_questions:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)

    async with async_session_factory() as session:
        campaign, linked = await _load_job(session, job, for_update=True)
        link = linked.link
        await _remove_old(session, link.id)
        skill_ids = await _save_skills(session, link, skills)
        await _save_steps(session, link, setup.steps)
        _save_questions(session, link, skill_ids, test_questions, interview_questions)
        for part in (ApprovalPart.SKILLS, ApprovalPart.STEPS):
            await service.remove_approval(session, campaign.id, link.id, part, None)
        if await _can_replace_rule(session, campaign):
            await _save_rule(session, campaign.id, setup.rules)
            await service.remove_approval(
                session, campaign.id, None, ApprovalPart.RULES, None
            )
        link.suggestions_simulated = simulated
        link.mark_updated(None)
        if campaign.status == CampaignStatus.DRAFT:
            campaign.setup_step = 1
        service.touch_campaign(campaign, None)
        audit_service.record_event(
            session,
            action=question_constants.AuditAction.SUGGESTIONS_SAVED,
            entity_type=campaign.__tablename__,
            entity_id=campaign.id,
            organisation_id=campaign.organisation_id,
            after={
                "job_id": linked.job.id,
                "simulated": simulated,
                "skills": len(skills),
                "test_questions": len(test_questions),
                "interview_questions": len(interview_questions),
                # Who asked for it, because the job itself has no logged-in person
                "requested_by": job.created_by,
            },
        )
        await session.commit()


async def _load_job(
    session: AsyncSession, job: BackgroundJob, *, for_update: bool
) -> tuple[Campaign, LinkedJob]:
    query = (
        select(Campaign, CampaignJob.job_id)
        .join(CampaignJob, CampaignJob.campaign_id == Campaign.id)
        .where(
            CampaignJob.id == job.subject_id,
            CampaignJob.deleted_at.is_(None),
            Campaign.organisation_id == job.organisation_id,
            Campaign.deleted_at.is_(None),
        )
    )
    if for_update:
        query = query.with_for_update(of=Campaign)
    row = (await session.execute(query)).one_or_none()
    if row is None:
        raise JobFailedError("campaign_job_not_found")
    campaign, job_id = row
    # Read after the lock, because the job could have left the campaign before it
    linked = next(
        (
            linked
            for linked in await campaign_job_service.list_jobs_of(session, campaign.id)
            if linked.job.id == job_id
        ),
        None,
    )
    if linked is None:
        raise JobFailedError("campaign_job_not_found")
    if not await service.can_suggest(session, campaign, linked.link):
        raise JobFailedError("campaign_locked")
    return campaign, linked


async def _can_replace_rule(session: AsyncSession, campaign: Campaign) -> bool:
    """All jobs share the rules, so a second job must not replace those of the first."""
    if campaign.status != CampaignStatus.DRAFT:
        return False
    if len(await campaign_job_service.list_jobs_of(session, campaign.id)) == 1:
        return True
    rule = await service.get_rule(session, campaign.id)
    return rule is None or not (
        rule.degrees
        or rule.locations
        or any(
            value is not None
            for value in (
                rule.year_from,
                rule.year_to,
                rule.min_marks,
                rule.min_experience,
            )
        )
    )


# AI calls


async def _ask_for_setup(
    campaign: Campaign, position: dict[str, str], kinds: Sequence[StepKind]
) -> question_schemas.SuggestedSetup:
    return await ai_service.generate(
        question_schemas.SuggestedSetup,
        instructions=SETUP_INSTRUCTIONS,
        content=_as_content(
            template=campaign.template,
            step_kinds=list(kinds),
            job=position,
        ),
        feature=FEATURE,
        prompt_version=PROMPT_VERSION,
        organisation_id=campaign.organisation_id,
    )


async def _ask_for_questions(
    campaign: Campaign,
    position: dict[str, str],
    template: CampaignTemplate,
    skills: Sequence[question_schemas.SuggestedSkill],
) -> question_schemas.SuggestedQuestions:
    code_rule = CODE_RULE if template in CODE_TEMPLATES else NO_CODE_RULE
    return await ai_service.generate(
        question_schemas.SuggestedQuestions,
        instructions=QUESTION_INSTRUCTIONS.format(code_rule=code_rule),
        content=_as_content(
            template=campaign.template,
            skills=[skill.name for skill in skills],
            job=position,
        ),
        feature=FEATURE,
        prompt_version=PROMPT_VERSION,
        organisation_id=campaign.organisation_id,
    )


def _as_content(**values: object) -> str:
    # JSON marks where each job description starts and ends, whatever it contains
    return json.dumps(values, ensure_ascii=False)


# Checks of the answer. A bad item is dropped and the good ones are kept


def _clean(text: str, limit: int = MAX_TEXT_LENGTH) -> str:
    return " ".join(text.split())[:limit]


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(value, high))


def _to_hundred(weights: Sequence[int]) -> list[int]:
    """Correct shares so that they make exactly 100, each at least 1."""
    weights = [_clamp(weight, 1, 100) for weight in weights]
    total = sum(weights)
    shares = [weight * 100 // total for weight in weights]
    # The largest remainders get the percents that rounding down has lost
    by_remainder = sorted(
        range(len(weights)), key=lambda i: weights[i] * 100 % total, reverse=True
    )
    for index in by_remainder[: 100 - sum(shares)]:
        shares[index] += 1
    for index, share in enumerate(shares):
        if share == 0:
            shares[index] = 1
            shares[shares.index(max(shares))] -= 1
    return shares


def _check_skills(
    suggested: Sequence[question_schemas.SuggestedSkill],
) -> list[question_schemas.SuggestedSkill]:
    kept: dict[str, question_schemas.SuggestedSkill] = {}
    for skill in suggested:
        # Not cut to the limit, because half a name would be wrong
        name = _clean(skill.name)
        if (
            not name
            or len(name) > MAX_NAME_LENGTH
            or name.casefold() in kept
            or find_blocked_word(name)
        ):
            continue
        kept[name.casefold()] = skill.model_copy(update={"name": name})
    skills = list(kept.values())[:MAX_SKILLS]
    if not skills:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    shares = _to_hundred([skill.weight for skill in skills])
    return [
        skill.model_copy(update={"weight": share})
        for skill, share in zip(skills, shares, strict=True)
    ]


def _check_test_questions(
    suggested: Sequence[question_schemas.SuggestedTestQuestion],
    template: CampaignTemplate,
    skills: Sequence[question_schemas.SuggestedSkill],
) -> list[tuple[str, question_schemas.TestQuestionContent]]:
    """The usable questions, each with the name of its skill."""
    names = {skill.name.casefold(): skill.name for skill in skills}
    kept: list[tuple[str, question_schemas.TestQuestionContent]] = []
    bodies: set[str] = set()
    for item in suggested:
        skill = names.get(_clean(item.skill).casefold())
        if skill is None:
            continue
        if item.type == QuestionType.CODE and template not in CODE_TEMPLATES:
            continue
        values = item.model_dump(exclude={"skill", "code"})
        values["marks"] = _clamp(item.marks, 1, 100)
        if item.type != QuestionType.CHOICE:
            values |= {"options": [], "correct_option": None}
        if item.type == QuestionType.CODE and item.code:
            values["code"] = {
                **item.code.model_dump(exclude={"starter"}),
                "starter": {
                    starter.language: starter.code for starter in item.code.starter
                },
            }
        try:
            content = question_schemas.TestQuestionContent.model_validate(values)
        except ValidationError:
            continue
        needs_points = content.type in (QuestionType.WRITTEN, QuestionType.CASE)
        if (
            question_utils.find_content_errors(content)
            or (needs_points and not content.expected_points)
            or content.body.casefold() in bodies
        ):
            continue
        bodies.add(content.body.casefold())
        kept.append((skill, content))
    return kept[:MAX_SUGGESTED_QUESTIONS]


def _check_interview_questions(
    suggested: Sequence[question_schemas.SuggestedInterviewQuestion],
    skills: Sequence[question_schemas.SuggestedSkill],
) -> list[tuple[str, question_schemas.InterviewQuestionCreate]]:
    names = {skill.name.casefold(): skill.name for skill in skills}
    kept: list[tuple[str, question_schemas.InterviewQuestionCreate]] = []
    bodies: set[str] = set()
    for item in suggested:
        skill = names.get(_clean(item.skill).casefold())
        if skill is None:
            continue
        values = item.model_dump(exclude={"skill"})
        if not item.follow_up.strip():
            values["follow_up"] = question_constants.DEFAULT_FOLLOW_UP
        try:
            # The skill has no ID yet, so any valid one is used for the check
            content = question_schemas.InterviewQuestionCreate.model_validate(
                {**values, "skill_id": generate_id()}
            )
        except ValidationError:
            continue
        if content.body.casefold() in bodies:
            continue
        bodies.add(content.body.casefold())
        kept.append((skill, content))
    return kept[:MAX_SUGGESTED_QUESTIONS]


def _check_values(values: Sequence[str]) -> list[str]:
    kept = {
        value.casefold(): value
        for value in (_clean(value) for value in values)
        if value and len(value) <= MAX_NAME_LENGTH
    }
    return list(kept.values())[:MAX_RULE_VALUES]


def _check_year(year: int | None) -> int | None:
    return year if year is not None and 1950 <= year <= 2100 else None


def _check_number(value: float | None, highest: int) -> Decimal | None:
    """Zero is no rule, and a number that is too high was misunderstood."""
    if value is None or not 0 < value <= highest:
        return None
    return Decimal(str(round(value, 1)))


# Saving. All of it happens in the transaction that holds the campaign's lock


async def _remove_old(session: AsyncSession, campaign_job_id: str) -> None:
    """Remove the skills and questions. The steps are updated instead."""
    for row in (
        *await question_service.list_test_questions(session, campaign_job_id),
        *await question_service.list_interview_questions(session, campaign_job_id),
        *await service.list_job_skills(session, campaign_job_id),
    ):
        row.mark_deleted(None)
    # First, because a new skill may have the name of an old one
    await session.flush()


async def _save_skills(
    session: AsyncSession,
    link: CampaignJob,
    skills: Sequence[question_schemas.SuggestedSkill],
) -> dict[str, str]:
    """Returns the ID of each skill name."""
    rows = [
        CampaignSkill(
            id=generate_id(),
            campaign_id=link.campaign_id,
            campaign_job_id=link.id,
            name=skill.name,
            need=skill.need,
            weight=skill.weight,
            reason=_clean(skill.reason),
            score_guide={
                "low": _clean(skill.score_guide.low),
                "middle": _clean(skill.score_guide.middle),
                "high": _clean(skill.score_guide.high),
            },
            position=position,
        )
        for position, skill in enumerate(skills)
    ]
    session.add_all(rows)
    # Before the questions, because they link to the skills
    await session.flush()
    return {row.name: row.id for row in rows}


async def _save_rule(
    session: AsyncSession, campaign_id: str, rules: question_schemas.SuggestedRules
) -> None:
    # A campaign has one row at most, a deleted one included
    rule = await session.scalar(
        select(CampaignRule).where(CampaignRule.campaign_id == campaign_id)
    )
    if rule is None:
        rule = CampaignRule(campaign_id=campaign_id)
        session.add(rule)
    year_from, year_to = _check_year(rules.year_from), _check_year(rules.year_to)
    if year_from and year_to and year_from > year_to:
        year_from = year_to = None
    rule.degrees = _check_values(rules.degrees)
    rule.year_from = year_from
    rule.year_to = year_to
    rule.min_marks = _check_number(rules.min_marks, 100)
    rule.min_experience = _check_number(rules.min_experience, 60)
    rule.locations = _check_values(rules.locations)
    rule.deleted_at = rule.deleted_by = None
    rule.mark_updated(None)


async def _save_steps(
    session: AsyncSession,
    link: CampaignJob,
    suggested: Sequence[question_schemas.SuggestedStep],
) -> None:
    """Change minutes, shares and pass marks. Kinds and monitoring stay as they are."""
    steps = await service.list_job_steps(session, link.id)
    if not steps:
        steps = [
            CampaignStep(
                campaign_id=link.campaign_id,
                campaign_job_id=link.id,
                kind=kind,
                position=position,
                minutes=minutes,
                weight=weight,
                pass_mark=pass_mark,
                monitoring=Monitoring.SCREEN,
            )
            for position, (kind, (minutes, weight, pass_mark)) in enumerate(
                DEFAULT_STEPS.items()
            )
        ]
        session.add_all(steps)
    by_kind = {step.kind: step for step in suggested}
    for step in steps:
        if found := by_kind.get(StepKind(step.kind)):
            step.minutes = _clamp(found.minutes, 5, 90)
            step.weight = found.weight
            step.pass_mark = _clamp(found.pass_mark, 0, 100)
        step.mark_updated(None)
    shares = _to_hundred([step.weight for step in steps])
    for step, share in zip(steps, shares, strict=True):
        step.weight = share


def _save_questions(
    session: AsyncSession,
    link: CampaignJob,
    skill_ids: dict[str, str],
    test_questions: Sequence[tuple[str, question_schemas.TestQuestionContent]],
    interview_questions: Sequence[tuple[str, question_schemas.InterviewQuestionCreate]],
) -> None:
    session.add_all(
        TestQuestion(
            campaign_id=link.campaign_id,
            campaign_job_id=link.id,
            skill_id=skill_ids[skill],
            source=QuestionSource.AI,
            # A draft until a person approves it
            approved_by=None,
            approved_at=None,
            position=position,
            **question_utils.content_values(content),
        )
        for position, (skill, content) in enumerate(test_questions)
    )
    session.add_all(
        InterviewQuestion(
            campaign_id=link.campaign_id,
            campaign_job_id=link.id,
            skill_id=skill_ids[skill],
            source=QuestionSource.AI,
            position=position,
            **content.model_dump(exclude={"skill_id"}),
        )
        for position, (skill, content) in enumerate(interview_questions)
    )
