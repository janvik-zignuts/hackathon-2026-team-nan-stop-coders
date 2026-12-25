"""AI work for rounds: which rounds a job needs, and what is in each one."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai import service as ai_service
from src.ai.config import ai_settings
from src.ai.constants import AIErrorCode
from src.audit import service as audit_service
from src.background_jobs.exceptions import JobFailedError
from src.background_jobs.models import BackgroundJob
from src.campaigns import service as campaign_service
from src.campaigns import tasks as campaign_tasks
from src.campaigns.constants import (
    MAX_EXTERNAL_MINUTES,
    MAX_MINUTES,
    MAX_ROUNDS,
    MIN_MINUTES,
    ApprovalPart,
    CampaignStatus,
    CampaignTemplate,
    Proof,
    SkillNeed,
    StepKind,
)
from src.campaigns.models import Campaign, CampaignSkill, CampaignStep
from src.database import async_session_factory
from src.jobs.service import LinkedJob
from src.models import generate_id
from src.questions import constants as question_constants
from src.questions import schemas as question_schemas
from src.questions import service as question_service
from src.questions import utils as question_utils
from src.questions.constants import InterviewerRole, QuestionSource, QuestionType
from src.questions.models import InterviewQuestion, TestQuestion
from src.rounds import utils
from src.rounds.constants import (
    DEFAULT_PASS_MARK,
    KIND_NAMES,
    KIND_OF_PROOF,
    MAX_CRITERIA,
    MIN_SUGGESTED_ROUNDS,
    AuditAction,
    JobErrorCode,
    SubmitAs,
)
from src.rounds.schemas import (
    RoundContent,
    SuggestedCriterion,
    SuggestedExternal,
    SuggestedOption,
    SuggestedPlan,
    SuggestedRoleplay,
    SuggestedRound,
    SuggestedWorkTask,
)
from src.rounds.utils import clamp, clean, clean_list, to_hundred

FEATURE = "round_setup"
PROMPT_VERSION = "2"

MIN_TEST_QUESTIONS = 3
MAX_SUGGESTED_QUESTIONS = 12
MAX_NAME_LENGTH = 120
MAX_SUGGESTED_TOPICS = 6
MAX_TOPIC_LENGTH = 200
MAX_LONG_TEXT = 5000
MAX_SHORT_TEXT = 500

CONTENT: TypeAdapter[RoundContent] = TypeAdapter(RoundContent)

MENU = """\
- `test`: choice, written or case questions. For what a person knows, rules, aptitude
  and reasoning. Proof `know`.
- `interview`: a talk with an AI interviewer. For experience, decisions and approach.
  Proof `explain`.
- `roleplay`: a live situation with a person played by AI, such as a customer, patient,
  parent or colleague. Proof `handle_person`.
- `work_task`: a brief, and the person hands in a text, file, link or code. For design,
  writing, sheets, code and plans. Proof `make`.
- `external`: happens outside this product, and the team enters the scores. Only for what
  cannot be judged on a screen, such as driving, cooking, welding or lab work. Proof
  `do_physically`."""
PLAN_INSTRUCTIONS = f"""\
You plan the rounds of a hiring process for one job in any industry. The user message is
JSON with the job and its skills. Each skill has `need`, `weight` and `proof`, which says
how to prove it. Write simple English.

These are the only kinds of round. Never use or invent another one:
{MENU}

- Put skills with the same proof in one round. A skill without a proof goes where it is
  proved best. Give {MIN_SUGGESTED_ROUNDS} to {MAX_ROUNDS} rounds in total: when there would
  be more, keep the ones with the most important skills, and move a must-have skill of a
  dropped round to the next best round.
- When all skills have the same proof, add one interview about experience with them.
- Every skill with `need` `required` is in at least one round.
- `skills` holds skill names exactly as they are in the list.
- `name` is short and made for this job, such as "Pitch to a doubtful buyer".
- `reason` is one sentence: why this job needs this round.
- `topics` are 2 to 5 short topics of the round.
- `minutes` is {MIN_MINUTES} to {MAX_MINUTES}. Only an `external` round can take up to
  {MAX_EXTERNAL_MINUTES}.
- `weight` is the share of the total score; all weights together make 100. `pass_mark` is
  0 to 100.
- Order: a `test` first, and an `interview` after it. Short and cheap rounds come before
  long ones.

{campaign_tasks.FAIRNESS_RULE}"""
ROUND_RULE = """\
The user message is JSON with the job, the round and its skills. Write simple English,
and make everything fit this job, its industry and the topics and minutes of the round.
Use skill names exactly as they are in the list. Do not repeat what `other_rounds` check."""
CODE_RULE = (
    "Add exactly one easy `code` question only when people in this job write programs. For "
    "every other job write none. The program reads standard input and prints "
    "its answer. `code` has starter code for python and javascript that does not solve "
    "the task, 2 sample tests and 4 hidden tests with correct outputs. `code` is null "
    "for every other question."
)
TEST_INSTRUCTIONS = f"""\
You write the questions of one test of a hiring process. {ROUND_RULE}

- 6 to 10 questions that fit in the minutes, mostly `choice`, then `written`, and at most
  one `case`. Every skill has a question.
  `marks` is the weight: about 5 for choice, 10 for written and 20 for case or code.
  `choice` has 4 different options and one that is clearly correct; `correct_option` is
  its index, starting at 0, and its place changes between questions. Other types have no
  options and a null `correct_option`.
  Every type except `choice` has 2 to 5 short `expected_points`: what a good answer
  covers.
- {CODE_RULE}
- The text of a question must not give away its answer.

{campaign_tasks.FAIRNESS_RULE}"""
INTERVIEW_INSTRUCTIONS = f"""\
You write the questions of one interview of a hiring process. {ROUND_RULE}

- Everyone gets exactly these questions. Write `number_of_questions` of them. Every skill
  has a question. They are spoken aloud, so keep each to one or two sentences.
- `interviewers` says who asks. `asked_by` is only a `role` from that list, every
  interviewer has at least one question, and it fits their `section` and `focus`.
- Each has one `follow_up` question and 2 to 5 `expected_points`: what a good answer
  covers.
- The text of a question must not give away its answer.

{campaign_tasks.FAIRNESS_RULE}"""
CRITERIA_RULE = """\
- `criteria` is the scoring guide: 3 to 6 lines. Each has one skill, one thing to look for
  that a person can see in the result, and `marks`. All marks together make 100. Every
  skill has a line."""
ROLEPLAY_INSTRUCTIONS = f"""\
You write one roleplay of a hiring process. The candidate handles a live situation with a
person played by AI. {ROUND_RULE}

- `situation`: what the candidate reads before it starts: who they are, who they meet and
  what happened. Do not say what a good answer is.
- `character_name`: a first name or a role, such as "The customer".
- `character`: who the AI plays, what this person wants, their concerns, and what makes
  them agree or not. The candidate never sees it.
- `opening_line`: the first thing the character says.
- `goal`: one sentence, what the candidate should reach.
{CRITERIA_RULE}
- The character is never rude about a person or a group.

{campaign_tasks.FAIRNESS_RULE}"""
WORK_TASK_INSTRUCTIONS = f"""\
You write one work task of a hiring process. The candidate makes something and hands it
in. {ROUND_RULE}

- `brief`: the situation, what to make, what it must contain, and what to hand in. It fits
  in the minutes, needs no paid tool, and is an invented example, never real work for the
  company.
- `submit_as`: the useful ones of `text`, `file`, `link` and `code`. Work from another
  tool, such as a design, is a `link` or a `file`.
- `file_types`: only with `file`: the useful ones of `pdf`, `image`, `document`, `sheet`.
{CRITERIA_RULE}

{campaign_tasks.FAIRNESS_RULE}"""
EXTERNAL_INSTRUCTIONS = f"""\
You prepare one round that happens outside the product, with a person of the team who
watches the candidate and fills in a scorecard. {ROUND_RULE}

- `instructions`: for the team: what to prepare, what to ask the candidate to do, how long
  it takes, and what to do for safety.
{CRITERIA_RULE}

{campaign_tasks.FAIRNESS_RULE}"""
REWRITE_INSTRUCTIONS = f"""\
You write one new question to replace an old one of a hiring process. The user message is
JSON with the job, the round, the old question and the other questions. Write simple
English. Use the same skill, and the same `type` or `asked_by`, as the old question, but ask
something clearly different from all of them.

- `choice` has 4 different options and one that is clearly correct; `correct_option` is
  its index, starting at 0. Other types have no options and a null `correct_option`, and
  2 to 5 short `expected_points`: what a good answer covers.
- `code` is null unless the old question has the type `code`. Then: {CODE_RULE}
- The text of the question must not give away its answer.

{campaign_tasks.FAIRNESS_RULE}"""
MATCH_INSTRUCTIONS = f"""\
A hiring team asks for a round in their own words. The user message is JSON with their
`request`, the job and its skills. Write simple English.

These are the only kinds of round. Never use or invent another one:
{MENU}

Give the closest kind that can do what they ask. For example, a "Figma test" is a
`work_task` where the candidate shares a link, and a "sales pitch" is a `roleplay`. Use
`external` when it needs a real place, tools or several people at once, such as a group
discussion.
`name` is short and close to their words. `reason` is one sentence that says how this kind
does what they ask. `skills` are the names from the list that it checks.

{campaign_tasks.FAIRNESS_RULE}"""


# Loading


@dataclass
class RoundToWrite:
    campaign: Campaign
    linked: LinkedJob
    step: CampaignStep
    # Only the skills of this round
    skills: list[CampaignSkill]
    others: list[CampaignStep]
    position: dict[str, object]


async def _load_round(
    session: AsyncSession, job: BackgroundJob, step_id: str, *, for_update: bool
) -> RoundToWrite:
    link_id = await session.scalar(
        select(CampaignStep.campaign_job_id).where(
            CampaignStep.id == step_id, CampaignStep.deleted_at.is_(None)
        )
    )
    if link_id is None:
        raise JobFailedError(JobErrorCode.NOT_FOUND)
    campaign, linked = await campaign_tasks.load_job(
        session, job, link_id, for_update=for_update
    )
    steps = await campaign_service.list_job_steps(session, link_id)
    step = next((step for step in steps if step.id == step_id), None)
    if step is None:
        raise JobFailedError(JobErrorCode.NOT_FOUND)
    skills = await campaign_service.list_job_skills(session, link_id)
    chosen = [skill for skill in skills if skill.id in step.skill_ids]
    if not chosen:
        raise JobFailedError(JobErrorCode.SETUP_CHANGED)
    return RoundToWrite(
        campaign=campaign,
        linked=linked,
        step=step,
        skills=chosen,
        others=[other for other in steps if other.id != step.id],
        position=await campaign_service.describe_job(session, campaign, linked.job),
    )


def _versions(
    rows: Sequence[CampaignStep | CampaignSkill | TestQuestion | InterviewQuestion],
) -> list[tuple[object, ...]]:
    """Compared after the AI call. A difference means that a person changed something."""
    return [(row.id, row.updated_at) for row in rows]


async def _round_versions(
    session: AsyncSession, found: RoundToWrite
) -> list[tuple[object, ...]]:
    return _versions(
        [
            found.step,
            *found.skills,
            *await question_service.list_test_questions(
                session, found.linked.link.id, step_id=found.step.id
            ),
            *await question_service.list_interview_questions(
                session, found.linked.link.id, step_id=found.step.id
            ),
        ]
    )


def _describe_skills(skills: Sequence[CampaignSkill]) -> list[dict[str, object]]:
    return [
        {
            "name": skill.name,
            "need": skill.need,
            "weight": skill.weight,
            "topics": skill.topics,
            "proof": skill.proof,
        }
        for skill in skills
    ]


def _describe_round(found: RoundToWrite) -> dict[str, object]:
    step = found.step
    return {
        "job": found.position,
        "round": {
            "kind": step.kind,
            "name": step.name,
            "reason": step.reason,
            "topics": step.topics,
            "minutes": step.minutes,
        },
        "skills": _describe_skills(found.skills),
        "other_rounds": [
            {"kind": other.kind, "name": other.name, "topics": other.topics}
            for other in found.others
        ],
    }


def _by_name(skills: Sequence[CampaignSkill]) -> dict[str, CampaignSkill]:
    return {skill.name.casefold(): skill for skill in skills}


def _is_demo() -> bool:
    return ai_settings.AI_PROVIDER == "demo"


def _record(
    session: AsyncSession,
    job: BackgroundJob,
    campaign: Campaign,
    action: AuditAction,
    **details: object,
) -> None:
    campaign_service.touch_campaign(campaign, None)
    audit_service.record_event(
        session,
        action=action,
        entity_type=Campaign.__tablename__,
        entity_id=campaign.id,
        organisation_id=campaign.organisation_id,
        # Who asked for it, because the job itself has no logged-in person
        after={**details, "simulated": _is_demo(), "requested_by": job.created_by},
    )


# Which rounds


async def suggest_rounds(job: BackgroundJob) -> None:
    """Replace the rounds of a job, and their content, with a new plan."""
    async with async_session_factory() as session:
        campaign, linked = await campaign_tasks.load_job(
            session, job, job.subject_id, for_update=False
        )
        skills = await campaign_service.list_job_skills(session, linked.link.id)
        steps = await campaign_service.list_job_steps(session, linked.link.id)
        position = await campaign_service.describe_job(session, campaign, linked.job)
        before = _versions([*skills, *steps])
    if not skills:
        raise JobFailedError(JobErrorCode.SETUP_CHANGED)

    if _is_demo():
        plan = utils.prepare_plan(skills)
    else:
        plan = await ai_service.generate_checked(
            SuggestedPlan,
            find_problems=lambda answer: find_plan_errors(answer, skills),
            instructions=PLAN_INSTRUCTIONS,
            content={"job": position, "skills": _describe_skills(skills)},
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=campaign.organisation_id,
        )
    rounds = _keep_valid_rounds(plan, skills)

    async with async_session_factory() as session:
        campaign, linked = await campaign_tasks.load_job(
            session, job, job.subject_id, for_update=True
        )
        link = linked.link
        skills = await campaign_service.list_job_skills(session, link.id)
        steps = await campaign_service.list_job_steps(session, link.id)
        if _versions([*skills, *steps]) != before:
            raise JobFailedError(JobErrorCode.SETUP_CHANGED)
        monitoring = await campaign_service.get_monitoring(session, campaign.id)
        await campaign_service.remove_round_content(
            session, [step.id for step in steps], None
        )
        for step in steps:
            step.mark_deleted(None)
        known = _by_name(skills)
        for index, (item, share) in enumerate(
            zip(rounds, to_hundred([row.weight for row in rounds]), strict=True)
        ):
            session.add(
                CampaignStep(
                    id=generate_id(),
                    campaign_id=campaign.id,
                    campaign_job_id=link.id,
                    kind=item.kind,
                    name=item.name,
                    reason=clean(item.reason),
                    skill_ids=[known[name.casefold()].id for name in item.skills],
                    topics=item.topics,
                    content={},
                    interview_setup=utils.new_interview_setup(item.kind),
                    position=index,
                    minutes=item.minutes,
                    weight=share,
                    pass_mark=item.pass_mark,
                    monitoring=monitoring,
                    notice_version=1,
                )
            )
        await campaign_service.remove_approval(
            session, campaign.id, link.id, ApprovalPart.STEPS, None
        )
        link.suggestions_simulated = _is_demo()
        link.mark_updated(None)
        if campaign.status == CampaignStatus.DRAFT:
            campaign.setup_step = 2
        _record(
            session,
            job,
            campaign,
            AuditAction.PLAN_SUGGESTED,
            job_id=linked.job.id,
            rounds=[item.kind for item in rounds],
        )
        await session.commit()


def find_plan_errors(plan: SuggestedPlan, skills: Sequence[CampaignSkill]) -> list[str]:
    """What is wrong with the AI's plan. It gets this list and tries again."""
    problems: list[str] = []
    if not MIN_SUGGESTED_ROUNDS <= len(plan.rounds) <= MAX_ROUNDS:
        problems.append(f"Give {MIN_SUGGESTED_ROUNDS} to {MAX_ROUNDS} rounds.")
    known = _by_name(skills)
    names = [clean(item.name).casefold() for item in plan.rounds]
    if "" in names or len(set(names)) != len(names):
        problems.append("Every round needs its own name.")
    covered: set[str] = set()
    for item in plan.rounds:
        chosen = [known.get(clean(name).casefold()) for name in item.skills]
        if not chosen or None in chosen:
            problems.append(f"Round “{item.name}”: use only skill names from the list.")
        found = [skill for skill in chosen if skill is not None]
        covered |= {skill.id for skill in found}
        longest = (
            MAX_EXTERNAL_MINUTES if item.kind == StepKind.EXTERNAL else MAX_MINUTES
        )
        if not MIN_MINUTES <= item.minutes <= longest:
            problems.append(
                f"Round “{item.name}”: `minutes` must be {MIN_MINUTES} to {longest}."
            )
        # An interview can also cover skills that have another proof
        proofs = {KIND_OF_PROOF[Proof(skill.proof)] for skill in found if skill.proof}
        if (
            item.kind != StepKind.INTERVIEW
            and proofs
            and item.kind not in proofs
            and all(skill.proof for skill in found)
        ):
            problems.append(
                f"Round “{item.name}”: `{item.kind}` does not fit the proof of its "
                "skills."
            )
    problems += [
        f"The required skill “{skill.name}” is in no round."
        for skill in skills
        if skill.need == SkillNeed.REQUIRED and skill.id not in covered
    ]
    if sum(item.weight for item in plan.rounds) != 100:
        problems.append("All weights together must make 100.")
    return problems


def _keep_valid_rounds(
    plan: SuggestedPlan, skills: Sequence[CampaignSkill]
) -> list[SuggestedRound]:
    """Rounds that can be saved. What they still miss is shown to the person."""
    known = _by_name(skills)
    kept: list[SuggestedRound] = []
    for item in plan.rounds[:MAX_ROUNDS]:
        names = [clean(name).casefold() for name in item.skills]
        chosen = list(
            dict.fromkeys(known[name].name for name in names if name in known)
        )
        if not chosen:
            continue
        longest = (
            MAX_EXTERNAL_MINUTES if item.kind == StepKind.EXTERNAL else MAX_MINUTES
        )
        kept.append(
            item.model_copy(
                update={
                    "name": clean(item.name, MAX_NAME_LENGTH) or KIND_NAMES[item.kind],
                    "skills": chosen,
                    "topics": clean_list(
                        item.topics,
                        limit=MAX_SUGGESTED_TOPICS,
                        length=MAX_TOPIC_LENGTH,
                    ),
                    "minutes": clamp(item.minutes, MIN_MINUTES, longest),
                    "pass_mark": clamp(item.pass_mark, 0, 100) or DEFAULT_PASS_MARK,
                }
            )
        )
    if not kept:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    return kept


# What is in a round


async def write_round(job: BackgroundJob) -> None:
    """Replace the content of one round. A person approves it afterwards."""
    async with async_session_factory() as session:
        found = await _load_round(session, job, job.subject_id, for_update=False)
        before = await _round_versions(session, found)

    kind = StepKind(found.step.kind)
    tests: list[tuple[str, question_schemas.TestQuestionContent]] = []
    interviews: list[tuple[str, question_schemas.InterviewQuestionCreate]] = []
    content: dict[str, Any] = {}
    if kind == StepKind.TEST:
        tests = await _write_test(found)
    elif kind == StepKind.INTERVIEW:
        interviews = await _write_interview(found)
    else:
        content = await _write_content(found, kind)

    async with async_session_factory() as session:
        found = await _load_round(session, job, job.subject_id, for_update=True)
        if await _round_versions(session, found) != before:
            raise JobFailedError(JobErrorCode.SETUP_CHANGED)
        campaign, link, step = found.campaign, found.linked.link, found.step
        await campaign_service.remove_round_content(session, [step.id], None)
        skill_ids = {skill.name: skill.id for skill in found.skills}
        session.add_all(
            TestQuestion(
                campaign_id=campaign.id,
                campaign_job_id=link.id,
                step_id=step.id,
                skill_id=skill_ids[skill],
                source=QuestionSource.AI,
                # A draft until a person approves it, alone or with its round
                approved_by=None,
                approved_at=None,
                position=position,
                **question_utils.content_values(question),
            )
            for position, (skill, question) in enumerate(tests)
        )
        session.add_all(
            InterviewQuestion(
                campaign_id=campaign.id,
                campaign_job_id=link.id,
                step_id=step.id,
                skill_id=skill_ids[skill],
                source=QuestionSource.AI,
                position=position,
                **question.model_dump(exclude={"skill_id", "step_id"}),
            )
            for position, (skill, question) in enumerate(interviews)
        )
        step.content = content
        step.content_edited_at = None
        step.approved_at = step.approved_by = None
        step.mark_updated(None)
        if campaign.status == CampaignStatus.DRAFT:
            campaign.setup_step = 3
        _record(
            session,
            job,
            campaign,
            AuditAction.CONTENT_SUGGESTED,
            step_id=step.id,
            questions=len(tests) + len(interviews),
        )
        await session.commit()


def _find_unused(
    found: RoundToWrite, used: Sequence[str], *, minimum: int
) -> list[str]:
    """Too few usable questions, or a skill of the round without one."""
    problems = [
        f"The skill “{skill.name}” has no valid question."
        for skill in found.skills
        if skill.name not in used
    ]
    if len(used) < minimum:
        problems.append(f"Give at least {minimum} valid questions.")
    return problems


async def _write_test(
    found: RoundToWrite,
) -> list[tuple[str, question_schemas.TestQuestionContent]]:
    names = [skill.name for skill in found.skills]
    if _is_demo():
        answer = utils.prepare_test(CampaignTemplate(found.campaign.template), names)
    else:
        answer = await ai_service.generate_checked(
            question_schemas.SuggestedTest,
            find_problems=lambda answer: _find_unused(
                found,
                [skill for skill, _ in _check_test_questions(answer.questions, names)],
                minimum=MIN_TEST_QUESTIONS,
            ),
            instructions=TEST_INSTRUCTIONS,
            content=_describe_round(found),
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=found.campaign.organisation_id,
        )
    questions = _check_test_questions(answer.questions, names)
    if not questions:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    return questions


async def _write_interview(
    found: RoundToWrite,
) -> list[tuple[str, question_schemas.InterviewQuestionCreate]]:
    names = [skill.name for skill in found.skills]
    setup = utils.read_interview_setup(found.step)
    roles = [lead.role for lead in setup.interviewers]
    wanted = utils.count_must_ask(setup, found.step.minutes, len(names))

    def find_problems(answer: question_schemas.SuggestedInterview) -> list[str]:
        kept = _check_interview_questions(answer.questions, names, roles)
        problems = _find_unused(found, [skill for skill, _ in kept], minimum=wanted)
        asking = {question.asked_by for _, question in kept}
        return problems + [
            f"The interviewer `{role}` has no question."
            for role in roles
            if role not in asking
        ]

    if _is_demo():
        answer = utils.prepare_interview(
            CampaignTemplate(found.campaign.template), names
        )
    else:
        answer = await ai_service.generate_checked(
            question_schemas.SuggestedInterview,
            find_problems=find_problems,
            instructions=INTERVIEW_INSTRUCTIONS,
            content={
                **_describe_round(found),
                "interviewers": [
                    lead.model_dump(mode="json") for lead in setup.interviewers
                ],
                "number_of_questions": wanted,
            },
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=found.campaign.organisation_id,
        )
    questions = _check_interview_questions(answer.questions, names, roles)
    if not questions:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    return questions


def _check_test_questions(
    suggested: Sequence[question_schemas.SuggestedTestQuestion],
    skills: Sequence[str],
) -> list[tuple[str, question_schemas.TestQuestionContent]]:
    """The usable questions, each with the name of its skill."""
    names = {name.casefold(): name for name in skills}
    kept: list[tuple[str, question_schemas.TestQuestionContent]] = []
    bodies: set[str] = set()
    for item in suggested:
        skill = names.get(clean(item.skill).casefold())
        if skill is None:
            continue
        content = _check_test_question(item)
        if content is None or content.body.casefold() in bodies:
            continue
        bodies.add(content.body.casefold())
        kept.append((skill, content))
    return kept[:MAX_SUGGESTED_QUESTIONS]


def _check_test_question(
    item: question_schemas.SuggestedTestQuestion,
) -> question_schemas.TestQuestionContent | None:
    values = item.model_dump(exclude={"skill", "code"})
    values["marks"] = clamp(item.marks, 1, 100)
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
        return None
    needs_points = content.type in (QuestionType.WRITTEN, QuestionType.CASE)
    if question_utils.find_content_errors(content) or (
        needs_points and not content.expected_points
    ):
        return None
    return content


def _check_interview_questions(
    suggested: Sequence[question_schemas.SuggestedInterviewQuestion],
    skills: Sequence[str],
    roles: Sequence[InterviewerRole],
) -> list[tuple[str, question_schemas.InterviewQuestionCreate]]:
    names = {name.casefold(): name for name in skills}
    kept: list[tuple[str, question_schemas.InterviewQuestionCreate]] = []
    bodies: set[str] = set()
    for item in suggested:
        skill = names.get(clean(item.skill).casefold())
        if skill is None:
            continue
        values = item.model_dump(exclude={"skill"})
        if item.asked_by not in roles:
            # Someone who is not in this interview cannot ask it
            values["asked_by"] = utils.choose_expert(roles)
        if not item.follow_up.strip():
            values["follow_up"] = question_constants.DEFAULT_FOLLOW_UP
        try:
            # The caller adds the real skill, so any valid ID is used for the check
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


type SuggestedContent = SuggestedRoleplay | SuggestedWorkTask | SuggestedExternal

CONTENT_REQUESTS: dict[StepKind, tuple[type[SuggestedContent], str]] = {
    StepKind.ROLEPLAY: (SuggestedRoleplay, ROLEPLAY_INSTRUCTIONS),
    StepKind.WORK_TASK: (SuggestedWorkTask, WORK_TASK_INSTRUCTIONS),
    StepKind.EXTERNAL: (SuggestedExternal, EXTERNAL_INSTRUCTIONS),
}


async def _write_content(found: RoundToWrite, kind: StepKind) -> dict[str, Any]:
    output_type, instructions = CONTENT_REQUESTS[kind]
    if _is_demo():
        answer = utils.prepare_content(found.step, [row.name for row in found.skills])
    else:
        answer = await ai_service.generate_checked(
            output_type,
            find_problems=lambda answer: _find_content_errors(answer, kind, found),
            instructions=instructions,
            content=_describe_round(found),
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=found.campaign.organisation_id,
        )
    content = _check_content(answer, kind, found.skills)
    if content is None:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    return content


def _find_content_errors(
    answer: SuggestedContent, kind: StepKind, found: RoundToWrite
) -> list[str]:
    content = _check_content(answer, kind, found.skills)
    if content is None:
        return ["Fill in every text, and give a scoring guide with skills of the list."]
    scored = {row["skill_id"] for row in content["criteria"]}
    problems = [
        f"The skill “{skill.name}” has no line in `criteria`."
        for skill in found.skills
        if skill.id not in scored
    ]
    if sum(row.marks for row in answer.criteria) != 100:
        problems.append("All marks together must make 100.")
    return problems


def _check_criteria(
    suggested: Sequence[SuggestedCriterion], skills: Sequence[CampaignSkill]
) -> list[dict[str, object]]:
    known = _by_name(skills)
    rows = [
        (known[name], clean(item.text, MAX_SHORT_TEXT), item.marks)
        for item in suggested
        if (name := clean(item.skill).casefold()) in known and clean(item.text)
    ][:MAX_CRITERIA]
    if not rows:
        return []
    return [
        {"skill_id": skill.id, "text": text, "marks": marks}
        for (skill, text, _), marks in zip(
            rows, to_hundred([marks for _, _, marks in rows]), strict=True
        )
    ]


def _check_content(
    answer: SuggestedContent, kind: StepKind, skills: Sequence[CampaignSkill]
) -> dict[str, Any] | None:
    """The content in the saved form, or None when a part is missing."""
    values = answer.model_dump(exclude={"criteria"})
    for name, value in values.items():
        if isinstance(value, str):
            limit = (
                MAX_SHORT_TEXT
                if name in ("character_name", "opening_line", "goal")
                else MAX_LONG_TEXT
            )
            # Line breaks stay, because a brief can have several paragraphs
            values[name] = value.replace("\x00", "").strip()[:limit]
    if kind == StepKind.WORK_TASK and SubmitAs.FILE not in values["submit_as"]:
        values["file_types"] = []
    criteria = _check_criteria(answer.criteria, skills)
    if not criteria:
        return None
    try:
        content = CONTENT.validate_python(
            {**values, "kind": kind, "criteria": criteria}
        )
    except ValidationError:
        return None
    return content.model_dump(mode="json")


# One question again


async def rewrite_question(job: BackgroundJob) -> None:
    """Replace one question with a new one about the same skill."""
    async with async_session_factory() as session:
        question, found, others = await _load_question(session, job, for_update=False)
        before = _versions([question, found.step])
        skill = next((row for row in found.skills if row.id == question.skill_id), None)
        if skill is None:
            raise JobFailedError(JobErrorCode.SETUP_CHANGED)

    old: dict[str, object] = {"skill": skill.name, "body": question.body}
    if isinstance(question, TestQuestion):
        old["type"] = question.type
    else:
        old["asked_by"] = question.asked_by
    content = {
        **_describe_round(found),
        "old_question": old,
        "other_questions": [other.body for other in others],
    }
    taken = {row.body.casefold() for row in [question, *others]}
    values = (
        await _rewrite_test(found, question, skill, content, taken)
        if isinstance(question, TestQuestion)
        else await _rewrite_interview(found, question, skill, content, taken)
    )

    async with async_session_factory() as session:
        question, found, _ = await _load_question(session, job, for_update=True)
        if _versions([question, found.step]) != before:
            raise JobFailedError(JobErrorCode.SETUP_CHANGED)
        for name, value in values.items():
            setattr(question, name, value)
        question.source = QuestionSource.AI
        if isinstance(question, TestQuestion):
            question.approved_at = question.approved_by = None
        question.mark_updated(None)
        found.step.approved_at = found.step.approved_by = None
        found.step.mark_updated(None)
        _record(
            session,
            job,
            found.campaign,
            AuditAction.QUESTION_REWRITTEN,
            question_id=question.id,
        )
        await session.commit()


async def _load_question(
    session: AsyncSession, job: BackgroundJob, *, for_update: bool
) -> tuple[
    TestQuestion | InterviewQuestion,
    RoundToWrite,
    list[TestQuestion | InterviewQuestion],
]:
    model: type[TestQuestion | InterviewQuestion] = (
        TestQuestion
        if job.subject_type == TestQuestion.__tablename__
        else InterviewQuestion
    )
    query = select(model).where(model.id == job.subject_id, model.deleted_at.is_(None))
    question: TestQuestion | InterviewQuestion | None = await session.scalar(query)
    if question is None or question.step_id is None:
        raise JobFailedError(JobErrorCode.NOT_FOUND)
    # Also checks that the question belongs to the organisation of the job
    found = await _load_round(session, job, question.step_id, for_update=for_update)
    if for_update:
        # Again, because it could have changed before the campaign was locked
        question = await session.scalar(query.execution_options(populate_existing=True))
        if question is None:
            raise JobFailedError(JobErrorCode.NOT_FOUND)
    link_id = found.linked.link.id
    rows: list[TestQuestion | InterviewQuestion] = [
        *await question_service.list_test_questions(
            session, link_id, step_id=found.step.id
        ),
        *await question_service.list_interview_questions(
            session, link_id, step_id=found.step.id
        ),
    ]
    return question, found, [row for row in rows if row.id != question.id]


async def _rewrite_test(
    found: RoundToWrite,
    question: TestQuestion,
    skill: CampaignSkill,
    content: dict[str, object],
    taken: set[str],
) -> dict[str, Any]:
    def read(
        answer: question_schemas.SuggestedTestQuestion,
    ) -> question_schemas.TestQuestionContent | None:
        checked = _check_test_question(
            answer.model_copy(update={"type": QuestionType(question.type)})
        )
        return None if checked is None or checked.body.casefold() in taken else checked

    if _is_demo():
        answer = utils.prepare_test_question(skill.name, QuestionType(question.type))
    else:
        answer = await ai_service.generate_checked(
            question_schemas.SuggestedTestQuestion,
            find_problems=lambda answer: (
                []
                if read(answer)
                else [f"Give one complete, new question of the type `{question.type}`."]
            ),
            instructions=REWRITE_INSTRUCTIONS,
            content=content,
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=found.campaign.organisation_id,
        )
    checked = read(answer)
    if checked is None:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=not _is_demo())
    return question_utils.content_values(checked)


async def _rewrite_interview(
    found: RoundToWrite,
    question: InterviewQuestion,
    skill: CampaignSkill,
    content: dict[str, object],
    taken: set[str],
) -> dict[str, Any]:
    def read(
        answer: question_schemas.SuggestedInterviewQuestion,
    ) -> question_schemas.InterviewQuestionCreate | None:
        kept = _check_interview_questions(
            [
                answer.model_copy(
                    update={"skill": skill.name, "asked_by": question.asked_by}
                )
            ],
            [skill.name],
            [InterviewerRole(question.asked_by)],
        )
        if not kept or kept[0][1].body.casefold() in taken:
            return None
        return kept[0][1]

    if _is_demo():
        answer = utils.prepare_interview_question(skill.name)
    else:
        answer = await ai_service.generate_checked(
            question_schemas.SuggestedInterviewQuestion,
            find_problems=lambda answer: (
                [] if read(answer) else ["Give one complete, new question."]
            ),
            instructions=REWRITE_INSTRUCTIONS,
            content=content,
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=found.campaign.organisation_id,
        )
    checked = read(answer)
    if checked is None:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=not _is_demo())
    return checked.model_dump(exclude={"skill_id", "step_id"})


# A round in HR's own words


async def match_round_request(job: BackgroundJob) -> None:
    """Find the kind of round that is closest to what HR asked for.

    Changes no round: the options are saved with the job, and HR chooses.
    """
    async with async_session_factory() as session:
        campaign, linked = await campaign_tasks.load_job(
            session, job, job.subject_id, for_update=False
        )
        skills = await campaign_service.list_job_skills(session, linked.link.id)
        position = await campaign_service.describe_job(session, campaign, linked.job)
    request = str(job.payload["request"])
    if _is_demo():
        closest = utils.prepare_option(request, StepKind.WORK_TASK)
    else:
        closest = await ai_service.generate_checked(
            SuggestedOption,
            find_problems=lambda answer: (
                [] if clean(answer.name) else ["Give the round a name."]
            ),
            instructions=MATCH_INSTRUCTIONS,
            content={
                "request": request,
                "job": position,
                "skills": _describe_skills(skills),
            },
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=campaign.organisation_id,
        )
    known = _by_name(skills)
    names = [clean(name).casefold() for name in closest.skills]
    skill_ids = list(dict.fromkeys(known[name].id for name in names if name in known))
    options = [closest]
    if closest.kind != StepKind.EXTERNAL:
        # Always possible: the team runs it, and enters the scores
        options.append(utils.prepare_option(request, StepKind.EXTERNAL))
    async with async_session_factory() as session:
        row = await session.get(BackgroundJob, job.id)
        if row is None:
            raise JobFailedError(JobErrorCode.NOT_FOUND)
        row.payload = {
            **row.payload,
            "options": [
                {
                    "kind": option.kind,
                    "name": clean(option.name, MAX_NAME_LENGTH)
                    or request[:MAX_NAME_LENGTH],
                    "reason": clean(option.reason),
                    "skill_ids": skill_ids,
                }
                for option in options
            ],
        }
        await session.commit()
