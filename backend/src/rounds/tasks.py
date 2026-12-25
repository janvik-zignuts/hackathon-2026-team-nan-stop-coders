"""AI work for rounds: which rounds a job needs, and what is in each one."""

import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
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
    FULL_SHARE,
    MAX_MINUTES,
    MIN_MINUTES,
    ApprovalPart,
    CampaignStatus,
    CampaignTemplate,
    Proof,
    SkillNeed,
    StepKind,
)
from src.campaigns.constants import AuditAction as CampaignAuditAction
from src.campaigns.models import Campaign, CampaignSkill, CampaignStep
from src.code_runs.utils import can_run as can_run_code
from src.database import async_session_factory
from src.e2b.config import e2b_settings
from src.e2b.exceptions import E2BError
from src.jobs.service import LinkedJob
from src.models import generate_id
from src.projects import tasks as project_tasks
from src.projects.constants import KITS, ProjectKit
from src.projects.schemas import ProjectContent
from src.projects.utils import add_hidden_tests, as_files, is_same_project
from src.questions import constants as question_constants
from src.questions import schemas as question_schemas
from src.questions import service as question_service
from src.questions import utils as question_utils
from src.questions.constants import (
    CodeLanguage,
    InterviewerRole,
    QuestionSource,
    QuestionType,
)
from src.questions.models import InterviewQuestion, TestQuestion
from src.rounds import utils
from src.rounds.constants import (
    DEFAULT_PASS_MARK,
    KIND_NAMES,
    KIND_OF_PROOF,
    MAX_CODE_PROBLEMS,
    MAX_CRITERIA,
    MAX_GROUP,
    MAX_SUGGESTED_ROUNDS,
    MIN_GROUP,
    MIN_SUGGESTED_ROUNDS,
    MINUTES_PER_PROBLEM,
    RUNNABLE_KINDS,
    AuditAction,
    JobErrorCode,
    SubmitAs,
)
from src.rounds.schemas import (
    RoundContent,
    SuggestedCriterion,
    SuggestedDiscussion,
    SuggestedOption,
    SuggestedPlan,
    SuggestedRound,
    SuggestedWorkTask,
)
from src.rounds.utils import clamp, clean, clean_list, to_hundred

logger = logging.getLogger(__name__)

FEATURE = "round_setup"
PROMPT_VERSION = "7"

MIN_TEST_QUESTIONS = 3
MAX_SUGGESTED_QUESTIONS = 12
MAX_NAME_LENGTH = 120
MAX_TITLE_LENGTH = 200
MAX_SUGGESTED_TOPICS = 6
MAX_TOPIC_LENGTH = 200
MAX_LONG_TEXT = 5000
MAX_SHORT_TEXT = 500
# A job may take 5 minutes, and a second try takes about as long as the first
SECOND_TRY_BEFORE_SECONDS = 120

CONTENT: TypeAdapter[RoundContent] = TypeAdapter(RoundContent)

MENU = """\
- `test`: choice, written or case questions. For what a person knows, rules, aptitude
  and reasoning. Proof `know`.
- `interview`: a talk with an AI interviewer. For experience, decisions and approach, also
  in handling people or in work with hands. Proof `explain`.
- `work_task`: a brief, and the person hands in a text, file, link or code. For design,
  writing, sheets, code and plans. Proof `make`."""
DISCUSSION_LINE = """
- `group_discussion`: several candidates discuss one topic with each other. For teamwork,
  listening and convincing others. Proof `explain`."""
# AI plans one only when candidates can take it. HR can ask for it at any time
CAN_PLAN_DISCUSSION = StepKind.GROUP_DISCUSSION in RUNNABLE_KINDS
PLAN_MENU = MENU + DISCUSSION_LINE if CAN_PLAN_DISCUSSION else MENU
DISCUSSION_RULE = (
    """
- At most one round is a `group_discussion`, and only when the job really needs people to
  work in a group. It never replaces the interview."""
    if CAN_PLAN_DISCUSSION
    else ""
)
PLAN_INSTRUCTIONS = f"""\
You plan the rounds of a hiring process for one job in any industry. The user message is
JSON with the job and its skills. Each skill has `need`, `weight` and `proof`, which says
how to prove it. Write simple English.

These are the only kinds of round. Never use or invent another one:
{PLAN_MENU}

- Put skills with the same proof in one round. A skill without a proof goes where it is
  proved best. Give {MIN_SUGGESTED_ROUNDS} to {MAX_SUGGESTED_ROUNDS} rounds in total: when there would
  be more, keep the ones with the most important skills, and move a must-have skill of a
  dropped round to the next best round.
- When all skills have the same proof, add one interview about experience with them.{DISCUSSION_RULE}
- Every skill with `need` `required` is in at least one round.
- `skills` holds skill names exactly as they are in the list.
- `name` is short and made for this job, such as "Experience with difficult buyers".
- `reason` is one sentence: why this job needs this round.
- `topics` are 2 to 5 short topics of the round.
- `minutes` is {MIN_MINUTES} to {MAX_MINUTES}.
- `weight` is the share of the total score; all weights together make 100. `pass_mark` is
  0 to 100.
- Order: a `test` first, and an `interview` after it. Short and cheap rounds come before
  long ones.

{campaign_tasks.FAIRNESS_RULE}"""
ROUND_RULE = """\
The user message is JSON with the job, the round and its skills. Write simple English,
and make everything fit this job, its industry and the topics and minutes of the round.
Use skill names exactly as they are in the list. Do not repeat what `other_rounds` check."""
# Code of a test is only read, so every language is possible
CODE_RULE = (
    "Add exactly one easy `code` question only when people in this job write programs. For "
    "every other job write none. The program reads standard input and prints "
    "its answer. A Java class is called `Main`. `code` has starter code for "
    f"{', '.join(CodeLanguage)} that does not solve the task, and 2 sample tests with "
    "correct outputs. Its `expected_points` say what right code does, also in special "
    "cases, because the code is read and not run. `code` is null for every other question."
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
RUN_LANGUAGES = [language.value for language in CodeLanguage if can_run_code(language)]
CODE_TASK_RULE = (
    f"""\
- `code_tasks`: only when people in this job write programs, and small programs show what the
  round checks. Then `submit_as` is only `code`. For everything else it is empty.
  It is a list of coding problems. With `number_of_problems` in the message, write exactly so
  many. Without it, choose the number yourself: plan about {MINUTES_PER_PROBLEM} minutes for
  each, more for a hard one, and never more than `most_problems`. One problem that needs the
  whole time is better than several that are too small to show anything.
  Each problem is one small program in one file. The problems do not need each other, check
  different things that this job needs, and get harder from the first to the last. `brief`
  only introduces the round and says how many problems there are.
  - `title`: a few words. `description`: the situation, exactly what comes in on standard
    input and what to print, the limits of the input and the special cases, so nobody has to
    guess.
  - `starter`: code for {", ".join(RUN_LANGUAGES)} that does not solve the problem. A Java
    class is called `Main`.
  - `sample_tests`: 2 examples that the candidate sees and can run.
  - `hidden_tests`: 5 to 8 other inputs, also the special cases of the description.
  - Work out every `output` step by step. It is exactly what a right program prints."""
    if RUN_LANGUAGES
    else "- `code_tasks` is empty."
)
PROJECT_RULE = (
    """\
- `project`: only when people in this job write software that fits a kit below, and small
  enough for the minutes. Then `submit_as` is only `project`. For every other job it is null.
  The brief says exactly what the program must do, with the names, paths and texts that the
  hidden tests need, so nobody has to guess.
  - `starter_files`: a small project that starts without errors and does not solve the task,
    with one visible test.
  - `hidden_tests`: 1 or 2 files with 4 to 8 tests in total. They check only what the brief
    asks for, through what a user or a client of the program sees, never how it is written.
  - `solution`: every file that has to change for a right answer. All hidden tests pass with
    it, and most fail with the starter files.
  - There is no internet and nothing else can be installed. Paths are relative, without
    spaces. Do not write the files of the kit itself, such as `package.json`.
  - Kits:
"""
    + "\n".join(
        f"    - `{kit}`: {about.includes}. {about.rules}."
        for kit, about in KITS.items()
    )
    if e2b_settings.has_kits
    else "- `project` is null."
)
BY_TESTS_RULE = """\
- `by_tests` of a line in `criteria`: true when the hidden tests show it, such as whether the
  program works. False for what a person has to read or see, such as clear code or a good
  layout. With hidden tests at least one line is true, and without them always false.
- `problem` of a line: only with `code_tasks` and `by_tests` true: the number of the problem
  whose hidden tests give the mark, from 1. Every problem has its own line, and a harder one
  has more marks. For every other line it is null."""
WORK_TASK_INSTRUCTIONS = f"""\
You write one work task of a hiring process. The candidate makes something and hands it
in. {ROUND_RULE}

- `brief`: the situation, what to make, what it must contain, and what to hand in. It fits
  in the minutes, needs no paid tool, and is an invented example, never real work for the
  company.
- `given_files` of the message names files that the candidate receives with the brief. The
  brief says how to use them. Without any, never mention a file that they receive: put all
  data that they need in the brief.
- `submit_as`: the useful ones of `text`, `file` and `link`, or only `code`, or only `project`.
  Work from another tool, such as a design, is a `link` or a `file`. Other code, such as SQL,
  is a `text`.
- `file_types`: only with `file`: the useful ones of `pdf`, `image`, `document`, `sheet`.
{CODE_TASK_RULE}
{PROJECT_RULE}
{CRITERIA_RULE}
{BY_TESTS_RULE}

{campaign_tasks.FAIRNESS_RULE}"""
DISCUSSION_INSTRUCTIONS = f"""\
You prepare one group discussion of a hiring process. Several candidates discuss the topic
with each other, and each person gets their own marks. {ROUND_RULE}

- `topic`: one question with good arguments for more than one side. No right answer, and
  nothing about religion, party politics or private life.
- `background`: 3 to 6 sentences that everyone reads first: the situation, what to discuss
  and what the group should agree on. It is invented, never real work for the company.
- `min_people` and `max_people`: the size of a group, {MIN_GROUP} to {MAX_GROUP}. Everyone needs time to
  speak, so plan at least 2 minutes for each person.
{CRITERIA_RULE}
  Look at what one person says and how they react to others. Never at accent, how loud
  they are or how often they speak. `by_tests` is always false, and `problem` is null.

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
{MENU}{DISCUSSION_LINE}

Give the closest kind that can do what they ask. For example, a "Figma test" is a
`work_task` where the candidate shares a link, and a "sales talk" is an `interview` about
real sales situations.
`name` is short and close to their words. `reason` is one or two sentences: how this kind
does what they ask, and what it cannot cover, for example when they ask for something that
needs a real place or tools. `skills` are the names from the list that it checks.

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


def _list_attachments(step: CampaignStep) -> list[dict[str, Any]]:
    """Files that HR added. Only a person removes them."""
    if step.kind != StepKind.WORK_TASK:
        return []
    return (step.content or {}).get("attachments") or []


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
        "given_files": [row["filename"] for row in _list_attachments(step)],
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
    action: AuditAction | CampaignAuditAction,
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
    if not MIN_SUGGESTED_ROUNDS <= len(plan.rounds) <= MAX_SUGGESTED_ROUNDS:
        problems.append(
            f"Give {MIN_SUGGESTED_ROUNDS} to {MAX_SUGGESTED_ROUNDS} rounds."
        )
    known = _by_name(skills)
    names = [clean(item.name).casefold() for item in plan.rounds]
    if "" in names or len(set(names)) != len(names):
        problems.append("Every round needs its own name.")
    covered: set[str] = set()
    for item in plan.rounds:
        if item.kind not in RUNNABLE_KINDS:
            problems.append(f"Round “{item.name}”: choose a kind from the list.")
        chosen = [known.get(clean(name).casefold()) for name in item.skills]
        if not chosen or None in chosen:
            problems.append(f"Round “{item.name}”: use only skill names from the list.")
        found = [skill for skill in chosen if skill is not None]
        covered |= {skill.id for skill in found}
        if not MIN_MINUTES <= item.minutes <= MAX_MINUTES:
            problems.append(
                f"Round “{item.name}”: `minutes` must be {MIN_MINUTES} to {MAX_MINUTES}."
            )
        # An interview can also cover skills that have another proof
        proofs = {KIND_OF_PROOF[Proof(skill.proof)] for skill in found if skill.proof}
        if (
            # So can a group discussion
            item.kind not in (StepKind.INTERVIEW, StepKind.GROUP_DISCUSSION)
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
    for item in plan.rounds[:MAX_SUGGESTED_ROUNDS]:
        names = [clean(name).casefold() for name in item.skills]
        chosen = list(
            dict.fromkeys(known[name].name for name in names if name in known)
        )
        if not chosen or item.kind not in RUNNABLE_KINDS:
            continue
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
                    "minutes": clamp(item.minutes, MIN_MINUTES, MAX_MINUTES),
                    "pass_mark": clamp(item.pass_mark, 0, 100) or DEFAULT_PASS_MARK,
                }
            )
        )
    if not kept:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    return kept


# The whole job in one go


async def prepare_job(job: BackgroundJob) -> None:
    """Prepare the skills, a test, an interview and their questions of a job.

    A person does the final review afterwards, which makes the job ready.

    Each part is saved when it is done, so another try continues where this one stopped.
    """
    async with async_session_factory() as session:
        _, linked = await campaign_tasks.load_job(
            session, job, job.subject_id, for_update=False
        )
        has_skills = bool(
            await campaign_service.list_job_skills(session, linked.link.id)
        )
    try:
        if not has_skills:
            await campaign_tasks.suggest_setup(job)
        for step_id in await _prepare_rounds(job):
            await _write_round(job, step_id)
        await _finish_job(job)
    except JobFailedError as exc:
        # The job was edited while AI was writing, so another try starts from the new text
        if exc.code in (JobErrorCode.SETUP_CHANGED, JobErrorCode.NOT_FOUND):
            raise JobFailedError(exc.code, can_retry=True) from exc
        raise


async def _prepare_rounds(job: BackgroundJob) -> list[str]:
    """Give the job rounds that work, and return those that still need content."""
    async with async_session_factory() as session:
        campaign, linked = await campaign_tasks.load_job(
            session, job, job.subject_id, for_update=True
        )
        link = linked.link
        skills = await campaign_service.list_job_skills(session, link.id)
        if not skills:
            raise JobFailedError(JobErrorCode.SETUP_CHANGED, can_retry=True)
        if sum(skill.weight for skill in skills) != FULL_SHARE:
            shares = to_hundred([skill.weight for skill in skills])
            for skill, share in zip(skills, shares, strict=True):
                skill.weight = share
        steps = await campaign_service.list_job_steps(session, link.id)
        if utils.find_plan_problems(steps, skills) or utils.find_run_problems(steps):
            monitoring = await campaign_service.get_monitoring(session, campaign.id)
            await campaign_service.remove_round_content(
                session, [step.id for step in steps], None
            )
            for step in steps:
                step.mark_deleted(None)
            session.add_all(
                utils.build_standard_rounds(campaign, link.id, skills, monitoring)
            )
            await session.flush()
            steps = await campaign_service.list_job_steps(session, link.id)
        problems = await campaign_service.find_round_problems(
            session, link.id, steps, skills
        )
        campaign_service.touch_campaign(campaign, None)
        await session.commit()
        return [step.id for step in steps if problems[step.id]]


async def _finish_job(job: BackgroundJob) -> None:
    """Approve every part in the name of the person who asked for it."""
    if job.created_by is None:
        raise JobFailedError(JobErrorCode.NO_PERSON)
    async with async_session_factory() as session:
        campaign, linked = await campaign_tasks.load_job(
            session, job, job.subject_id, for_update=True
        )
        link = linked.link
        now = datetime.now(UTC)
        for part in (ApprovalPart.SKILLS, ApprovalPart.STEPS):
            await campaign_service.add_approval(
                session, campaign, link.id, part, job.created_by
            )
        for question in await question_service.list_test_questions(session, link.id):
            if question.approved_at is None:
                question.approved_at = now
                question.approved_by = job.created_by
        for step in await campaign_service.list_job_steps(session, link.id):
            if step.approved_at is None:
                step.approved_at = now
                step.approved_by = job.created_by
        await session.flush()
        if await campaign_service.find_missing_setup(session, linked):
            # Not saved. The next try writes what is still incomplete
            raise JobFailedError(JobErrorCode.NOT_COMPLETE, can_retry=True)
        _record(
            session,
            job,
            campaign,
            CampaignAuditAction.JOB_PREPARED,
            job_id=linked.job.id,
        )
        await session.commit()


# What is in a round


async def write_round(job: BackgroundJob) -> None:
    """Replace the content of one round. A person approves it afterwards."""
    await _write_round(job, job.subject_id)


async def _write_round(job: BackgroundJob, step_id: str) -> None:
    async with async_session_factory() as session:
        found = await _load_round(session, job, step_id, for_update=False)
        before = await _round_versions(session, found)

    kind = StepKind(found.step.kind)
    tests: list[tuple[str, question_schemas.TestQuestionContent]] = []
    interviews: list[tuple[str, question_schemas.InterviewQuestionCreate]] = []
    content: dict[str, Any] = {}
    if kind == StepKind.TEST:
        tests = await _write_test(found)
    elif kind == StepKind.INTERVIEW:
        interviews = await _write_interview(found)
    elif kind == StepKind.GROUP_DISCUSSION:
        content = await _write_discussion(found)
    else:
        content = await _write_content(found, job.payload.get("number_of_problems"))
        if kept := _list_attachments(found.step):
            content["attachments"] = kept

    async with async_session_factory() as session:
        found = await _load_round(session, job, step_id, for_update=True)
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


async def _write_discussion(found: RoundToWrite) -> dict[str, Any]:
    if _is_demo():
        answer = utils.prepare_discussion([row.name for row in found.skills])
    else:
        answer = await ai_service.generate_checked(
            SuggestedDiscussion,
            find_problems=lambda answer: _find_guide_errors(
                answer, _check_discussion(answer, found.skills), found
            ),
            instructions=DISCUSSION_INSTRUCTIONS,
            content=_describe_round(found),
            feature=FEATURE,
            prompt_version=PROMPT_VERSION,
            organisation_id=found.campaign.organisation_id,
        )
    content = _check_discussion(answer, found.skills)
    if content is None:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    return content


def _check_discussion(
    answer: SuggestedDiscussion, skills: Sequence[CampaignSkill]
) -> dict[str, Any] | None:
    """The content in the saved form, or None when a part is missing."""
    smallest = clamp(answer.min_people, MIN_GROUP, MAX_GROUP)
    criteria = _check_criteria(answer.criteria, skills)
    if not criteria:
        return None
    try:
        content = CONTENT.validate_python(
            {
                "kind": StepKind.GROUP_DISCUSSION,
                "topic": clean(answer.topic, MAX_SHORT_TEXT),
                "background": _clean_long(answer.background),
                "min_people": smallest,
                "max_people": clamp(answer.max_people, smallest, MAX_GROUP),
                "criteria": [{**row, "by_tests": False} for row in criteria],
            }
        )
    except ValidationError:
        return None
    return content.model_dump(mode="json")


def _clean_long(text: str) -> str:
    """Line breaks stay, because a brief can have several paragraphs."""
    return text.replace("\x00", "").strip()[:MAX_LONG_TEXT]


async def _write_content(
    found: RoundToWrite, number_of_problems: int | None
) -> dict[str, Any]:
    """`number_of_problems` is what HR asked for. Without it, AI chooses."""
    if _is_demo():
        answer = utils.prepare_content([row.name for row in found.skills])
        return _require_content(answer, found)
    started = time.monotonic()
    message = _describe_round(found)
    if number_of_problems:
        message["number_of_problems"] = number_of_problems
    else:
        message["most_problems"] = utils.count_problems_that_fit(found.step.minutes)
    content = await _ask_content(found, message)
    problems = await _try_project(content)
    if problems and time.monotonic() - started < SECOND_TRY_BEFORE_SECONDS:
        message = {
            **message,
            "earlier_project": content["project"],
            "problems_to_fix": problems,
        }
        content = await _ask_content(found, message)
        problems = await _try_project(content)
    if problems:
        # Saved without `test_count`, so the person sees a warning before approving it
        logger.info("A project still has %s problems", len(problems))
    return content


async def _ask_content(
    found: RoundToWrite, message: dict[str, object]
) -> dict[str, Any]:
    answer = await ai_service.generate_checked(
        SuggestedWorkTask,
        find_problems=lambda answer: _find_content_errors(answer, found, message),
        instructions=WORK_TASK_INSTRUCTIONS,
        content=message,
        feature=FEATURE,
        prompt_version=PROMPT_VERSION,
        organisation_id=found.campaign.organisation_id,
    )
    return _require_content(answer, found)


def _require_content(answer: SuggestedWorkTask, found: RoundToWrite) -> dict[str, Any]:
    content = _check_content(answer, found.skills)
    if content is None:
        raise JobFailedError(AIErrorCode.ANSWER_NOT_VALID, can_retry=True)
    return content


async def _try_project(content: dict[str, Any]) -> list[str]:
    """Check a project that AI wrote. A problem of E2B is no reason to lose it."""
    project = content.get("project")
    if not project or not project["hidden_tests"]:
        return []
    try:
        await _check_project(project)
    except E2BError as exc:
        logger.warning("The tests of a project were not checked: %s", exc.code)
    problems: list[str] = project["check_problems"]
    return problems


async def _check_project(project: dict[str, Any]) -> None:
    """Run the hidden tests with the solution, and save the result in the project.

    Without this, a wrong test would lower the mark of every candidate.
    """
    kit = ProjectKit(project["kit"])
    starter = as_files(project["starter_files"])
    hidden = as_files(project["hidden_tests"])
    solved = add_hidden_tests(kit, {**starter, **as_files(project["solution"])}, hidden)
    right = await project_tasks.run_tests(kit, solved)
    unsolved = await project_tasks.run_tests(
        kit, add_hidden_tests(kit, starter, hidden)
    )
    problems = []
    if not right.results:
        problems = [
            f"The hidden tests do not run with the solution: {right.output[-1500:]}"
        ]
    elif failed := [row for row in right.results if not row["passed"]]:
        problems = [
            f"With the solution, the hidden test “{row['name']}” fails: {row['error'][:500]}"
            for row in failed[:5]
        ]
    elif unsolved.results and all(row["passed"] for row in unsolved.results):
        problems = ["Every hidden test already passes with the starter files."]
    project["check_problems"] = problems
    project["test_count"] = None if problems else len(right.results)


async def check_project(job: BackgroundJob) -> None:
    """Check the hidden tests that a person wrote or changed. Nothing else changes."""
    async with async_session_factory() as session:
        found = await _load_round(session, job, job.subject_id, for_update=False)
    project = dict((found.step.content or {}).get("project") or {})
    if not project.get("hidden_tests") or not project.get("solution"):
        raise JobFailedError(JobErrorCode.SETUP_CHANGED)
    await _check_project(project)

    async with async_session_factory() as session:
        found = await _load_round(session, job, job.subject_id, for_update=True)
        step = found.step
        current = (step.content or {}).get("project") or {}
        if not is_same_project(project, current):
            raise JobFailedError(JobErrorCode.SETUP_CHANGED)
        # The approval stays, and `campaign.updated_at` too: a person who is editing the
        # setup can still save
        step.content = {
            **step.content,
            "project": {
                **current,
                "test_count": project["test_count"],
                "check_problems": project["check_problems"],
            },
        }
        await session.commit()


def _find_content_errors(
    answer: SuggestedWorkTask, found: RoundToWrite, message: dict[str, object]
) -> list[str]:
    if problems := _find_code_errors(answer, message) + _find_project_errors(answer):
        return problems
    return _find_guide_errors(answer, _check_content(answer, found.skills), found)


def _find_guide_errors(
    answer: SuggestedWorkTask | SuggestedDiscussion,
    content: dict[str, Any] | None,
    found: RoundToWrite,
) -> list[str]:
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


def _find_code_errors(
    answer: SuggestedWorkTask, message: dict[str, object]
) -> list[str]:
    count, wanted = len(answer.code_tasks), message.get("number_of_problems")
    if wanted is not None and count != wanted:
        return [f"Give exactly {wanted} problems in `code_tasks`, not {count}."]
    if not count:
        if SubmitAs.CODE in answer.submit_as and RUN_LANGUAGES:
            return ["`submit_as` has `code`, but `code_tasks` is empty."]
        return []
    if answer.submit_as != [SubmitAs.CODE]:
        return ["Set `submit_as` to only `code`, or make `code_tasks` empty."]
    problems = []
    most = message.get("most_problems")
    if isinstance(most, int) and count > most:
        problems.append(f"Give at most {most} problems in `code_tasks`.")
    marked = {line.problem for line in answer.criteria if line.by_tests}
    for number, problem in enumerate(answer.code_tasks, start=1):
        problems += [
            f"Problem {number}: `{name}` is empty."
            for name in (
                "title",
                "description",
                "starter",
                "sample_tests",
                "hidden_tests",
            )
            if not getattr(problem, name)
        ]
        if number not in marked:
            problems.append(
                f"Problem {number} needs a line in `criteria` with `by_tests` true and "
                f"`problem` {number}."
            )
    if any(
        line.problem is not None and not 1 <= line.problem <= count
        for line in answer.criteria
    ):
        problems.append("`problem` in `criteria` must be the number of a problem.")
    return problems


def _find_project_errors(answer: SuggestedWorkTask) -> list[str]:
    is_wanted = SubmitAs.PROJECT in answer.submit_as
    if answer.project is None:
        return (
            ["`submit_as` has `project`, but `project` is null."] if is_wanted else []
        )
    if not is_wanted:
        return ["Set `submit_as` to only `project`, or make `project` null."]
    problems = [
        f"`{name}` is empty."
        for name in ("starter_files", "hidden_tests", "solution")
        if not getattr(answer.project, name)
    ]
    if not any(line.by_tests for line in answer.criteria):
        problems.append("At least one line of `criteria` needs `by_tests` true.")
    try:
        ProjectContent.model_validate(answer.project.model_dump())
    except ValidationError as exc:
        problems += [
            f"{'.'.join(map(str, error['loc']))}: {error['msg']}"
            for error in exc.errors(include_input=False, include_url=False)[:5]
        ]
    return problems


def _check_criteria(
    suggested: Sequence[SuggestedCriterion], skills: Sequence[CampaignSkill]
) -> list[dict[str, object]]:
    known = _by_name(skills)
    rows = [
        (
            known[name],
            clean(item.text, MAX_SHORT_TEXT),
            item.marks,
            item.by_tests,
            item.problem if item.by_tests else None,
        )
        for item in suggested
        if (name := clean(item.skill).casefold()) in known and clean(item.text)
    ][:MAX_CRITERIA]
    if not rows:
        return []
    return [
        {
            "skill_id": skill.id,
            "text": text,
            "marks": marks,
            "by_tests": by_tests,
            "problem": problem,
        }
        for (skill, text, _, by_tests, problem), marks in zip(
            rows, to_hundred([row[2] for row in rows]), strict=True
        )
    ]


def _check_content(
    answer: SuggestedWorkTask, skills: Sequence[CampaignSkill]
) -> dict[str, Any] | None:
    """The content in the saved form, or None when a part is missing."""
    values = answer.model_dump(exclude={"criteria"})
    for name, value in values.items():
        if isinstance(value, str):
            values[name] = _clean_long(value)
    if SubmitAs.FILE not in values["submit_as"]:
        values["file_types"] = []
    if SubmitAs.PROJECT not in values["submit_as"]:
        values["project"] = None
    values["code_tasks"] = (
        [
            {
                **problem.model_dump(exclude={"starter"}),
                "title": clean(problem.title, MAX_TITLE_LENGTH),
                "description": _clean_long(problem.description),
                "starter": {row.language: row.code for row in problem.starter},
            }
            for problem in answer.code_tasks[:MAX_CODE_PROBLEMS]
        ]
        if SubmitAs.CODE in values["submit_as"]
        else []
    )
    criteria = _check_criteria(answer.criteria, skills)
    if not criteria:
        return None
    tests = [*values["code_tasks"], values["project"] or {}]
    if not any(row.get("hidden_tests") for row in tests):
        criteria = [{**row, "by_tests": False} for row in criteria]
    known = range(1, len(values["code_tasks"]) + 1)
    # A line without a problem counts the tests of all problems
    criteria = [
        {**row, "problem": row["problem"] if row["problem"] in known else None}
        for row in criteria
    ]
    try:
        content = CONTENT.validate_python(
            {**values, "kind": StepKind.WORK_TASK, "criteria": criteria}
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
        closest = utils.prepare_option(request)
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
    async with async_session_factory() as session:
        row = await session.get(BackgroundJob, job.id)
        if row is None:
            raise JobFailedError(JobErrorCode.NOT_FOUND)
        row.payload = {
            **row.payload,
            "options": [
                {
                    "kind": closest.kind,
                    "name": clean(closest.name, MAX_NAME_LENGTH)
                    or request[:MAX_NAME_LENGTH],
                    "reason": clean(closest.reason),
                    "skill_ids": skill_ids,
                }
            ],
        }
        await session.commit()
