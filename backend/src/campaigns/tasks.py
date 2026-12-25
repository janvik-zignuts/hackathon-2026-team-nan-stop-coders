"""Suggests the skills of one job of a campaign, and who can apply."""

from collections.abc import Sequence
from decimal import Decimal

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
    SUGGEST_SETUP_JOB,
    ApprovalPart,
    AuditAction,
    CampaignStatus,
    CampaignTemplate,
    Proof,
    SkillNeed,
)
from src.campaigns.models import (
    Campaign,
    CampaignJob,
    CampaignRule,
    CampaignSkill,
)
from src.campaigns.utils import find_blocked_word
from src.database import async_session_factory
from src.jobs import service as campaign_job_service
from src.jobs.service import LinkedJob
from src.models import generate_id
from src.questions import schemas as question_schemas
from src.questions import utils as question_utils
from src.rounds.utils import clean, clean_list, to_hundred

FEATURE = "setup_draft"
PROMPT_VERSION = "6"

MIN_SKILLS = 4
MAX_SKILLS = 7
MAX_NAME_LENGTH = 120
MAX_RULE_VALUES = 20
MAX_SUGGESTED_TOPICS = 6
MAX_TOPIC_LENGTH = 200

FAIRNESS_RULE = (
    "Never use, mention or hint at accent, appearance, emotion, confidence, "
    "personality, disability, health, age, gender, religion, caste, race, marital "
    "status or pregnancy. This also covers wording that stands for one of them, such "
    "as 'native speaker' or 'young team'. If the job description asks for one of them, "
    "leave it out. You only prepare material that a person checks. Never say who "
    "should be hired, rejected or ranked."
)
SETUP_INSTRUCTIONS = f"""\
You help a hiring team prepare one job of a hiring campaign. The job can be in any
industry. The user message is JSON with the industry, title, description, experience,
must-have requirements and the skills the team already chose. Write simple English.

- skills: {MIN_SKILLS} to {MAX_SKILLS} different skills the job really needs. Each must-have
  requirement that a person can show becomes a `required` skill or part of one; a degree
  or a number of years is a rule and not a skill.
  When `chosen_skills` is not empty, use those first, with the same name and need. Add
  others only to reach {MIN_SKILLS}, and keep the most important ones when there are too
  many.
  `need` is `required` for a must-have, or `preferred`. At least one is `required`.
  `weight` is the share in percent; all weights together make 100.
  `reason` is one sentence that says what in the job asks for it.
  `topics` are 2 to 5 short topics of the skill that matter for this job.
  `proof` is the best way for a person to prove the skill:
  - `know`: they know facts, rules or methods, or can reason with them.
  - `explain`: they explain their experience, decisions or approach. Also for handling
    people, and for work with hands, tools or vehicles: here they can only talk about it.
  - `make`: they make something on a computer, such as a text, design, sheet or code.
  `score_guide` says in one sentence each what a low, middle and high result looks like.
- rules: only what the job clearly states. Use null or an empty list for everything
  else, and never guess. `year_from` and `year_to` are graduation years. `min_marks` is a
  percentage; leave it null when the text uses another scale. `min_experience` is in
  years.

{FAIRNESS_RULE}"""


async def suggest_setup(job: BackgroundJob) -> None:
    """Replace the skills of a job with new suggestions. Nothing is approved by it."""
    async with async_session_factory() as session:
        campaign, linked = await load_job(
            session, job, job.subject_id, for_update=False
        )
        position = await service.describe_job(session, campaign, linked.job)
        saved = await service.list_job_skills(session, linked.link.id)
        # Saved skills are copied to the job, so with them AI would only repeat itself
        position["chosen_skills"] = (
            []
            if saved
            else await campaign_job_service.list_wanted_skills(session, linked.job.id)
        )
        before = _versions(saved)
        needs = service.read_needs(linked.job)

    simulated = ai_settings.AI_PROVIDER == "demo"
    if simulated:
        setup = _prepare_setup(CampaignTemplate(campaign.template))
    else:
        setup = await ai_service.generate_checked(
            question_schemas.SuggestedSetup,
            find_problems=_find_problems,
            instructions=SETUP_INSTRUCTIONS,
            content=position,
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=campaign.organisation_id,
        )
    skills = _check_skills(setup.skills)

    async with async_session_factory() as session:
        campaign, linked = await load_job(session, job, job.subject_id, for_update=True)
        link = linked.link
        if (
            _versions(await service.list_job_skills(session, link.id)) != before
            or service.read_needs(linked.job) != needs
        ):
            # Someone edited the skills or the job in the meantime, and that comes first
            raise JobFailedError("setup_changed")
        await _save_skills(session, campaign, link, skills)
        await session.flush()
        await campaign_job_service.copy_setup_skills(
            session, linked.job, await service.list_job_skills(session, link.id), None
        )
        await service.remove_approval(
            session, campaign.id, link.id, ApprovalPart.SKILLS, None
        )
        # Nobody reads the rules before they are public when the whole job is prepared
        if job.kind == SUGGEST_SETUP_JOB and await _can_replace_rule(session, campaign):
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
            action=AuditAction.SKILLS_SUGGESTED,
            entity_type=campaign.__tablename__,
            entity_id=campaign.id,
            organisation_id=campaign.organisation_id,
            after={
                "job_id": linked.job.id,
                "simulated": simulated,
                "skills": len(skills),
                # Who asked for it, because the job itself has no logged-in person
                "requested_by": job.created_by,
            },
        )
        await session.commit()


def _versions(skills: Sequence[CampaignSkill]) -> list[tuple[object, ...]]:
    return [(skill.id, skill.updated_at) for skill in skills]


async def load_job(
    session: AsyncSession,
    job: BackgroundJob,
    campaign_job_id: str,
    *,
    for_update: bool,
) -> tuple[Campaign, LinkedJob]:
    """The job of a campaign that AI prepares, while its setup can still change."""
    query = (
        select(Campaign, CampaignJob.job_id)
        .join(CampaignJob, CampaignJob.campaign_id == Campaign.id)
        .where(
            CampaignJob.id == campaign_job_id,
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
    return rule is None or service.is_empty_rule(rule)


def _prepare_setup(template: CampaignTemplate) -> question_schemas.SuggestedSetup:
    """The prepared skills. Those with test questions are proved by a test."""
    setup, questions = question_utils.PREPARED_SUGGESTIONS[template]
    tested = {question.skill for question in questions.test_questions}
    skills = [
        skill.model_copy(update={"proof": Proof.KNOW})
        if skill.name in tested
        else skill
        for skill in setup.skills
    ]
    return setup.model_copy(update={"skills": skills})


# Checks of the answer. A bad item is dropped and the good ones are kept


def _find_problems(setup: question_schemas.SuggestedSetup) -> list[str]:
    skills = _keep_valid(setup.skills)
    problems: list[str] = []
    if not MIN_SKILLS <= len(skills) <= MAX_SKILLS:
        problems.append(
            f"Give {MIN_SKILLS} to {MAX_SKILLS} different, allowed skills. There were "
            f"{len(skills)}."
        )
    if all(skill.need != SkillNeed.REQUIRED for skill in skills):
        problems.append("At least one skill must be `required`.")
    if any(not clean_list(skill.topics, limit=1, length=1) for skill in skills):
        problems.append("Every skill needs topics.")
    return problems


def _keep_valid(
    suggested: Sequence[question_schemas.SuggestedSkill],
) -> list[question_schemas.SuggestedSkill]:
    kept: dict[str, question_schemas.SuggestedSkill] = {}
    for skill in suggested:
        # Not cut to the limit, because half a name would be wrong
        name = clean(skill.name)
        if (
            not name
            or len(name) > MAX_NAME_LENGTH
            or name.casefold() in kept
            or find_blocked_word(name)
        ):
            continue
        kept[name.casefold()] = skill.model_copy(update={"name": name})
    return list(kept.values())


def _check_skills(
    suggested: Sequence[question_schemas.SuggestedSkill],
) -> list[question_schemas.SuggestedSkill]:
    # Must-have skills first when there are too many, and then in their own order
    valid = _keep_valid(suggested)
    by_need = sorted(valid, key=lambda skill: skill.need != SkillNeed.REQUIRED)
    chosen = {skill.name for skill in by_need[:MAX_SKILLS]}
    skills = [skill for skill in valid if skill.name in chosen]
    if not skills:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    shares = to_hundred([skill.weight for skill in skills])
    return [
        skill.model_copy(
            update={
                "weight": share,
                "topics": clean_list(
                    skill.topics, limit=MAX_SUGGESTED_TOPICS, length=MAX_TOPIC_LENGTH
                ),
            }
        )
        for skill, share in zip(skills, shares, strict=True)
    ]


def _check_values(values: Sequence[str]) -> list[str]:
    # A longer value is left out, because half of it would be wrong
    short = [value for value in values if len(clean(value)) <= MAX_NAME_LENGTH]
    return clean_list(short, limit=MAX_RULE_VALUES, length=MAX_NAME_LENGTH)


def _check_year(year: int | None) -> int | None:
    return year if year is not None and 1950 <= year <= 2100 else None


def _check_number(value: float | None, highest: int) -> Decimal | None:
    """Zero is no rule, and a number that is too high was misunderstood."""
    if value is None or not 0 < value <= highest:
        return None
    return Decimal(str(round(value, 1)))


# Saving. All of it happens in the transaction that holds the campaign's lock


async def _save_skills(
    session: AsyncSession,
    campaign: Campaign,
    link: CampaignJob,
    skills: Sequence[question_schemas.SuggestedSkill],
) -> None:
    """A skill that is suggested again keeps its ID, and so its rounds and questions."""
    saved = {
        skill.name.casefold(): skill
        for skill in await service.list_job_skills(session, link.id)
    }
    wanted = {skill.name.casefold() for skill in skills}
    removed = [skill for name, skill in saved.items() if name not in wanted]
    await service.remove_skills(session, removed, None)
    changed_ids: set[str] = set()
    for position, suggested in enumerate(skills):
        skill = saved.get(suggested.name.casefold())
        if skill is None:
            skill = CampaignSkill(
                id=generate_id(), campaign_id=link.campaign_id, campaign_job_id=link.id
            )
            session.add(skill)
        else:
            changed_ids.add(skill.id)
        skill.name = suggested.name
        skill.need = suggested.need
        skill.weight = suggested.weight
        skill.reason = clean(suggested.reason)
        skill.topics = suggested.topics
        skill.proof = suggested.proof
        skill.score_guide = {
            "low": clean(suggested.score_guide.low),
            "middle": clean(suggested.score_guide.middle),
            "high": clean(suggested.score_guide.high),
        }
        skill.position = position
        skill.mark_updated(None)
    await session.flush()
    await service.apply_skill_changes(
        session,
        campaign,
        link,
        changed_ids=changed_ids,
        removed_ids={skill.id for skill in removed},
        actor_id=None,
    )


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
