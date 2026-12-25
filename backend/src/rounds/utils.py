"""Rules and helpers for rounds. No queries, so campaigns can use them too."""

from collections.abc import Collection, Sequence

from pydantic import TypeAdapter

from src.campaigns.constants import (
    FULL_SHARE,
    MAX_ROUNDS,
    CampaignTemplate,
    Proof,
    SkillNeed,
    StepKind,
)
from src.campaigns.models import CampaignSkill, CampaignStep
from src.questions import utils as question_utils
from src.questions.constants import InterviewerRole, QuestionType
from src.questions.schemas import (
    SuggestedInterview,
    SuggestedInterviewQuestion,
    SuggestedTest,
    SuggestedTestQuestion,
)
from src.rounds.constants import (
    DEFAULT_PASS_MARK,
    KIND_NAMES,
    KIND_OF_PROOF,
    RUNNABLE_KINDS,
    FileType,
    SubmitAs,
)
from src.rounds.schemas import (
    SuggestedCriterion,
    SuggestedExternal,
    SuggestedOption,
    SuggestedPlan,
    SuggestedRoleplay,
    SuggestedRound,
    SuggestedWorkTask,
)

MAX_TEXT_LENGTH = 1000


def clean(text: str, limit: int = MAX_TEXT_LENGTH) -> str:
    return " ".join(text.replace("\x00", "").split())[:limit]


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(value, high))


def clean_list(values: Sequence[str], *, limit: int, length: int) -> list[str]:
    """Without empty values and repeats."""
    kept = {
        value.casefold(): value
        for value in (clean(value, length) for value in values)
        if value
    }
    return list(kept.values())[:limit]


def to_hundred(weights: Sequence[int]) -> list[int]:
    """Correct shares so that they make exactly 100, each at least 1."""
    weights = [clamp(weight, 1, 100) for weight in weights]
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


def find_plan_problems(
    steps: Sequence[CampaignStep], skills: Sequence[CampaignSkill]
) -> list[str]:
    """What the rounds of a job still need before a person can approve them."""
    if not steps:
        return ["Add at least one round"]
    problems: list[str] = []
    if len(steps) > MAX_ROUNDS:
        problems.append(f"Keep {MAX_ROUNDS} rounds or fewer")
    total = sum(step.weight for step in steps)
    if total != FULL_SHARE:
        problems.append(
            f"The shares of the rounds add up to {total}%. Make them {FULL_SHARE}%"
        )
    known = {skill.id for skill in skills}
    covered: set[str] = set()
    for step in steps:
        chosen = known & set(step.skill_ids)
        covered |= chosen
        if not chosen:
            problems.append(f"Choose a skill for {quote_name(step)}")
    problems += [
        f"Add the must-have skill “{skill.name}” to a round"
        for skill in skills
        if skill.need == SkillNeed.REQUIRED and skill.id not in covered
    ]
    return problems


def find_run_problems(steps: Sequence[CampaignStep]) -> list[str]:
    """Why candidates could not take these rounds on Verviq today.

    The stage of a candidate has the name of a kind of round, so one job can run each
    kind once, with the test before the interview.
    """
    problems: list[str] = []
    kinds = [StepKind(step.kind) for step in steps]
    for kind in dict.fromkeys(kinds):
        if kind not in RUNNABLE_KINDS:
            problems.append(f"{KIND_NAMES[kind]} is not available for candidates yet")
        elif kinds.count(kind) > 1:
            problems.append(
                f"Only one round of this kind can run for now: {KIND_NAMES[kind]}"
            )
    runnable = [kind for kind in dict.fromkeys(kinds) if kind in RUNNABLE_KINDS]
    if runnable != sorted(runnable, key=RUNNABLE_KINDS.index):
        problems.append("Put the online test before the AI interview")
    return problems


def find_uncovered(
    step: CampaignStep, skills: Sequence[CampaignSkill], scored_ids: Collection[str]
) -> list[str]:
    """Must-have skills of a round that nothing in its content scores."""
    return [
        f"Add something that checks “{skill.name}”"
        for skill in skills
        if skill.id in step.skill_ids
        and skill.need == SkillNeed.REQUIRED
        and skill.id not in scored_ids
    ]


def find_content_problems(
    step: CampaignStep, skills: Sequence[CampaignSkill]
) -> list[str]:
    """What a round without questions still needs before a person can approve it."""
    if not step.content:
        return ["Add the content"]
    criteria = step.content.get("criteria", [])
    if not criteria:
        return ["Add the scoring guide"]
    problems: list[str] = []
    total = sum(row["marks"] for row in criteria)
    if total != FULL_SHARE:
        problems.append(
            f"The marks of the scoring guide add up to {total}. Make them {FULL_SHARE}"
        )
    known = {skill.id for skill in skills}
    scored_ids = {row["skill_id"] for row in criteria}
    if scored_ids - known:
        problems.append("Choose another skill where the old one was removed")
    return problems + find_uncovered(step, skills, scored_ids)


def quote_name(step: CampaignStep) -> str:
    return f"“{step.name or KIND_NAMES[StepKind(step.kind)]}”"


def read_content[T](adapter: TypeAdapter[T], step: CampaignStep) -> T | None:
    return adapter.validate_python(step.content) if step.content else None


# Prepared answers for AI_PROVIDER=demo. They go through the same checks as the AI's


def prepare_plan(skills: Sequence[CampaignSkill]) -> SuggestedPlan:
    """One round for each way to prove the skills, and always an interview."""
    groups: dict[StepKind, list[CampaignSkill]] = {}
    for skill in skills:
        proof = Proof(skill.proof) if skill.proof else Proof.EXPLAIN
        groups.setdefault(KIND_OF_PROOF[proof], []).append(skill)
    groups.setdefault(StepKind.INTERVIEW, list(skills))
    # The order of the menu, and the most important ones when there are too many
    chosen = sorted(
        groups, key=lambda kind: -sum(skill.weight for skill in groups[kind])
    )[:MAX_ROUNDS]
    return SuggestedPlan(
        rounds=[
            SuggestedRound(
                kind=kind,
                name=KIND_NAMES[kind],
                reason="A prepared example. No AI was used.",
                skills=[skill.name for skill in groups[kind]],
                topics=[skill.name for skill in groups[kind]],
                minutes=20,
                weight=sum(skill.weight for skill in groups[kind]),
                pass_mark=DEFAULT_PASS_MARK,
            )
            for kind in StepKind
            if kind in chosen
        ]
    )


def prepare_test(template: CampaignTemplate, skills: Sequence[str]) -> SuggestedTest:
    _, prepared = question_utils.PREPARED_SUGGESTIONS[template]
    questions = [row for row in prepared.test_questions if row.skill in skills]
    ready = {row.skill for row in questions}
    questions += [
        prepare_test_question(skill, QuestionType.WRITTEN)
        for skill in skills
        if skill not in ready
    ]
    return SuggestedTest(questions=questions)


def prepare_test_question(skill: str, kind: QuestionType) -> SuggestedTestQuestion:
    is_choice = kind == QuestionType.CHOICE
    return SuggestedTestQuestion(
        type=kind,
        skill=skill,
        body=(
            f"What should you do first when a task needs {skill} and something is unclear?"
            if is_choice
            else f"Describe a task that needs {skill}, and how you would do it well."
        ),
        marks=5 if is_choice else 10,
        options=(
            [
                "Ask the right person",
                "Guess and continue",
                "Leave the task out",
                "Wait until someone notices",
            ]
            if is_choice
            else []
        ),
        correct_option=0 if is_choice else None,
        expected_points=(
            [] if is_choice else ["Names a real task", "Gives clear steps in order"]
        ),
        code=None,
    )


def prepare_interview(
    template: CampaignTemplate, skills: Sequence[str]
) -> SuggestedInterview:
    _, prepared = question_utils.PREPARED_SUGGESTIONS[template]
    questions = [row for row in prepared.interview_questions if row.skill in skills]
    ready = {row.skill for row in questions}
    questions += [
        prepare_interview_question(skill) for skill in skills if skill not in ready
    ]
    return SuggestedInterview(questions=questions)


def prepare_interview_question(skill: str) -> SuggestedInterviewQuestion:
    return SuggestedInterviewQuestion(
        asked_by=InterviewerRole.DOMAIN,
        skill=skill,
        body=f"Tell me about a time when {skill} was important in your work.",
        follow_up="What would you do differently now?",
        expected_points=["Describes a real situation", "Explains their own part"],
    )


def prepare_content(
    step: CampaignStep, skills: Sequence[str]
) -> SuggestedRoleplay | SuggestedWorkTask | SuggestedExternal:
    shares = to_hundred([1] * len(skills))
    criteria = [
        SuggestedCriterion(
            skill=skill, text=f"Shows {skill} clearly and without help", marks=marks
        )
        for skill, marks in zip(skills, shares, strict=True)
    ]
    if step.kind == StepKind.ROLEPLAY:
        return SuggestedRoleplay(
            situation="You meet a customer who is not sure about your offer. Talk with "
            "them and find out what they need.",
            character_name="The customer",
            character="A polite customer who had a bad experience before. They agree "
            "when their questions get a clear answer.",
            opening_line="I have heard promises like this before. Why should I trust you?",
            goal="Agree on a clear next step with the customer.",
            criteria=criteria,
        )
    if step.kind == StepKind.WORK_TASK:
        return SuggestedWorkTask(
            brief="Prepare a short example of the work this job needs. Explain your "
            "choices in a few sentences.",
            submit_as=[SubmitAs.TEXT, SubmitAs.FILE, SubmitAs.LINK],
            file_types=list(FileType),
            criteria=criteria,
        )
    return SuggestedExternal(
        instructions="Ask the candidate to show a typical task of this job. Prepare the "
        "tools and check that the place is safe. Watch the whole task, then fill in the "
        "scorecard.",
        criteria=criteria,
    )


def prepare_option(request: str, kind: StepKind) -> SuggestedOption:
    reason = (
        "Your team runs it outside Verviq and enters the scores here."
        if kind == StepKind.EXTERNAL
        else "The candidate gets a brief and hands in the result."
    )
    return SuggestedOption(kind=kind, name=request, reason=reason, skills=[])
