"""Rules and helpers for rounds. No queries, so campaigns can use them too."""

from collections.abc import Collection, Sequence
from typing import Any

from pydantic import TypeAdapter

from src.campaigns.constants import (
    CALL_KINDS,
    FULL_SHARE,
    MAX_ROUNDS,
    CampaignTemplate,
    Proof,
    SkillNeed,
    StepKind,
)
from src.campaigns.models import CampaignSkill, CampaignStep
from src.campaigns.schemas import (
    NEW_INTERVIEW_SETUP,
    OLD_INTERVIEW_SETUP,
    InterviewSetup,
    StepRead,
)
from src.code_runs.utils import can_run as can_run_code
from src.code_runs.utils import list_hidden_tests, list_languages, list_problems
from src.group_discussions.constants import MAX_MINUTES as MAX_DISCUSSION
from src.group_discussions.constants import MIN_MINUTES as MIN_DISCUSSION
from src.group_discussions.constants import TopicSource
from src.projects.utils import can_run as can_run_project
from src.projects.utils import is_same_project
from src.questions import utils as question_utils
from src.questions.constants import (
    LANGUAGE_NAMES,
    CodeLanguage,
    InterviewerRole,
    QuestionType,
)
from src.questions.schemas import (
    SuggestedTest,
    SuggestedTestQuestion,
)
from src.rounds.constants import (
    DEFAULT_PASS_MARK,
    KIND_NAMES,
    KIND_OF_PROOF,
    MAX_CODE_PROBLEMS,
    MAX_RESUME_QUESTIONS,
    MAX_SUGGESTED_ROUNDS,
    MINUTES_PER_PROBLEM,
    MINUTES_PER_QUESTION,
    RUNNABLE_KINDS,
    FileType,
    RoundMessage,
    SubmitAs,
)
from src.rounds.schemas import (
    SuggestedCriterion,
    SuggestedDiscussion,
    SuggestedOption,
    SuggestedPlan,
    SuggestedRound,
    SuggestedWorkTask,
)
from voice_agent.contract import TopicCategory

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


def find_plan_problems(steps: Sequence[CampaignStep]) -> list[str]:
    """What the rounds of a job still need before a person can approve them.

    Skills are optional. A round without a choice uses every skill of the job.
    """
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
    problems += [
        f"Give {quote_name(step)} {MIN_DISCUSSION} to {MAX_DISCUSSION} minutes"
        for step in steps
        if step.kind == StepKind.GROUP_DISCUSSION
        and not MIN_DISCUSSION <= step.minutes <= MAX_DISCUSSION
    ]
    return problems


def find_run_problems(steps: Sequence[CampaignStep]) -> list[str]:
    """Why candidates could not take these rounds on Verviq today.

    Any order works, and a job can have several rounds of the same kind.
    """
    return [
        f"{KIND_NAMES[kind]} is not available for candidates yet"
        for kind in dict.fromkeys(StepKind(step.kind) for step in steps)
        if kind not in RUNNABLE_KINDS
    ]


def choose_interview_step(
    steps: Sequence[CampaignStep],
    current_step_id: str | None,
    second_tries: Collection[str] = (),
) -> CampaignStep | None:
    """The live call that is about to happen for a candidate, or happened last.

    It is an AI interview or a group discussion with AI people.

    One they may take again comes first, then the round they are in, then the next
    interview after it. `steps` are the rounds of their job, in order.
    """
    interviews = [step for step in steps if step.kind in CALL_KINDS]
    for step in interviews:
        if step.id in second_tries:
            return step
    current = next((step for step in steps if step.id == current_step_id), None)
    if current is None:
        return next(iter(interviews), None)
    for step in interviews:
        if step.position >= current.position:
            return step
    return interviews[-1] if interviews else None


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
    if step.kind == StepKind.GROUP_DISCUSSION:
        # Its form refuses anything that is not complete. It is scored by competencies
        return []
    criteria = step.content.get("criteria", [])
    if not criteria:
        return ["Add the scoring guide"]
    problems: list[str] = []
    total = sum(row["marks"] for row in criteria)
    if total != FULL_SHARE:
        problems.append(
            f"The marks of the scoring guide add up to {total}. Make them {FULL_SHARE}"
        )
    problems += _find_test_problems(step.content)
    problems += _find_failed_checks(step.content)
    known = {skill.id for skill in skills}
    scored_ids = {row["skill_id"] for row in criteria}
    if scored_ids - known:
        problems.append("Choose another skill where the old one was removed")
    return problems + find_uncovered(step, skills, scored_ids)


def _find_test_problems(content: dict[str, Any]) -> list[str]:
    submit_as = content.get("submit_as", [])
    if not {SubmitAs.CODE, SubmitAs.PROJECT} & set(submit_as):
        return []
    problems = []
    has_project = SubmitAs.PROJECT in submit_as
    project = content.get("project") if has_project else None
    if has_project and not project:
        problems.append("Choose a kit for the project")
    if project and not project["starter_files"]:
        problems.append("Add the files that the candidate starts with")
    code_problems = list_problems(content)
    if len(code_problems) > 1:
        problems += [
            f"Describe coding problem {number}"
            for number, row in enumerate(code_problems, start=1)
            if not row["description"]
        ]
    code_tests = list_hidden_tests(content)
    has_tests = bool(code_tests or (project and project["hidden_tests"]))
    lines = [row for row in content["criteria"] if row.get("by_tests")]
    is_used = bool(lines)
    chosen = {row.get("problem") for row in lines}
    for number in sorted(number for number in chosen if number is not None):
        if number > len(code_problems):
            problems.append(
                f"The scoring guide uses coding problem {number}, which does not exist"
            )
        elif number not in code_tests:
            problems.append(f"Add hidden tests to coding problem {number}")
    if is_used and None not in chosen:
        problems += [
            f"Choose which line of the scoring guide the hidden tests of coding problem "
            f"{number} mark"
            for number in code_tests
            if number not in chosen
        ]
    if is_used and not has_tests:
        problems.append(
            "Add hidden tests, because a line of the scoring guide uses them"
        )
    if has_tests and not is_used:
        problems.append("Choose which lines of the scoring guide the hidden tests mark")
    return problems


def _find_failed_checks(content: dict[str, Any]) -> list[str]:
    """Tests that a right solution does not pass would lower the marks of everyone."""
    problems = [
        f"Fix the tests or the solution of coding problem {number}. They do not fit "
        "together"
        for number, row in enumerate(list_problems(content), start=1)
        if row.get("check_problems")
    ]
    if SubmitAs.PROJECT in content.get("submit_as", []) and (
        content.get("project") or {}
    ).get("check_problems"):
        problems.append(
            "Fix the hidden tests or the solution of the project. They do not fit together"
        )
    return problems


def list_checkable_problems(content: dict[str, Any]) -> list[dict[str, Any]]:
    """The coding problems whose tests can be run with their solution right now."""
    return [
        row
        for row in list_problems(content)
        if row.get("hidden_tests")
        and (solution := row.get("solution"))
        and can_run_code(solution["language"])
    ]


def is_same_code_check(new: dict[str, Any], old: dict[str, Any]) -> bool:
    """Whether a check of the tests of one problem also counts for the other."""
    return all(
        (new.get(name) or None) == (old.get(name) or None)
        for name in ("sample_tests", "hidden_tests", "solution")
    )


def keep_checks(content: dict[str, Any], old: dict[str, Any]) -> bool:
    """Set what only the server knows about the tests. True when some need a new check."""
    is_changed = False
    old_problems = list_problems(old)
    for row in content.get("code_tasks", []):
        same = next((o for o in old_problems if is_same_code_check(row, o)), None)
        row["test_count"] = same.get("test_count") if same else None
        row["check_problems"] = same.get("check_problems", []) if same else []
        is_changed |= same is None and bool(row["hidden_tests"] and row["solution"])
    if project := content.get("project"):
        old_project = old.get("project") or {}
        is_same = is_same_project(project, old_project)
        project["test_count"] = old_project.get("test_count") if is_same else None
        project["check_problems"] = (
            old_project.get("check_problems", []) if is_same else []
        )
        is_changed |= not is_same and bool(
            project["hidden_tests"] and project["solution"]
        )
    return is_changed


def can_check(content: dict[str, Any]) -> bool:
    project = content.get("project")
    return bool(
        list_checkable_problems(content)
        or (
            project
            and project["hidden_tests"]
            and project["solution"]
            and can_run_project()
        )
    )


def find_work_task_warnings(step: CampaignStep) -> list[str]:
    content = step.content or {}
    submit_as = content.get("submit_as", [])
    warnings = []
    if SubmitAs.CODE in submit_as:
        warnings += _find_code_warnings(content, step.minutes)
    if SubmitAs.PROJECT in submit_as and content.get("project"):
        warnings += _find_project_warnings(content["project"])
    return warnings


def count_problems_that_fit(minutes: int) -> int:
    return clamp(minutes // MINUTES_PER_PROBLEM, 1, MAX_CODE_PROBLEMS)


def _find_code_warnings(content: dict[str, Any], minutes: int) -> list[str]:
    warnings = []
    problems = list_problems(content)
    if len(problems) > count_problems_that_fit(minutes):
        warnings.append(
            f"{len(problems)} coding problems need about "
            f"{len(problems) * MINUTES_PER_PROBLEM} minutes, and this round has "
            f"{minutes}. Add time or remove a problem"
        )
    tests = list_hidden_tests(content)
    if tests:
        warnings += [
            f"The tests of coding problem {number} are not checked yet. A wrong test "
            "lowers the marks of everyone, so read them carefully"
            for number, row in enumerate(problems, start=1)
            if number in tests
            and row.get("test_count") is None
            and not row.get("check_problems")
        ]
        warnings += [
            f"Coding problem {number} has no hidden tests, so AI only reads its code"
            for number in range(1, len(problems) + 1)
            if number not in tests
        ]
    else:
        warnings.append(
            "This task has no hidden tests for the code, so AI only reads it. Add some to "
            "check that it works"
        )
    offered = {
        language for problem in problems or [{}] for language in list_languages(problem)
    }
    names = [
        LANGUAGE_NAMES[language]
        for language in CodeLanguage
        if language in offered and not can_run_code(language)
    ]
    if names:
        warnings.append(
            f"Code in {', '.join(names)} cannot run right now. Candidates cannot try it, "
            "and a person has to mark what the hidden tests would check"
        )
    return warnings


def _find_project_warnings(project: dict[str, Any]) -> list[str]:
    warnings = []
    if project.get("check_problems"):
        warnings.append(
            "The hidden tests do not work with the solution. Fix the tests or the "
            "solution, and check again. A wrong test lowers the marks of everyone"
        )
    elif project["hidden_tests"] and project.get("test_count") is None:
        warnings.append(
            "The hidden tests were not checked with a right solution. A wrong test lowers "
            "the marks of everyone, so read them carefully"
        )
    if not can_run_project():
        warnings.append(
            "Projects cannot run right now. Candidates cannot test their work, and a "
            "person has to mark it"
        )
    return warnings


def new_interview_setup(kind: str) -> dict[str, object]:
    """The first choice for a new round. HR changes it before the questions."""
    if kind != StepKind.INTERVIEW:
        return {}
    return NEW_INTERVIEW_SETUP.model_dump(mode="json")


def read_interview_setup(step: CampaignStep) -> InterviewSetup:
    if not step.interview_setup:
        return OLD_INTERVIEW_SETUP
    return InterviewSetup.model_validate(step.interview_setup)


def choose_expert(roles: Sequence[InterviewerRole]) -> InterviewerRole:
    """Who asks about the work itself, when nobody else was chosen."""
    for role in (InterviewerRole.DOMAIN, InterviewerRole.TECHNICAL):
        if role in roles:
            return role
    return roles[0]


def count_resume_questions(setup: InterviewSetup, minutes: int) -> int:
    """How many questions about the resume a written interview gets."""
    if not setup.resume_percent:
        return 0
    wanted = round(minutes / MINUTES_PER_QUESTION * setup.resume_percent / 100)
    return clamp(wanted, 1, MAX_RESUME_QUESTIONS)


def find_section_problem(
    setup: InterviewSetup, skills: Sequence[CampaignSkill]
) -> str | None:
    """A chosen skill for the extra question that this job does not have."""
    known = {skill.name for skill in skills}
    for lead in setup.interviewers:
        if lead.extra_question_skill and lead.extra_question_skill not in known:
            return (
                f"“{lead.extra_question_skill}” is not a skill of this job. Choose "
                f"another skill for “{lead.section}”."
            )
    return None


def find_interview_warnings(step: CampaignStep) -> list[str]:
    """What a person should know, although the round can be approved like this."""
    setup = read_interview_setup(step)
    minutes = step.minutes
    warnings: list[str] = []
    chosen = sum(lead.minutes or 0 for lead in setup.interviewers)
    if chosen > minutes:
        warnings.append(
            f"The sections take {chosen} minutes, and this interview has {minutes}. "
            "Every section will be a little shorter"
        )
    voices = [lead.voice for lead in setup.interviewers if lead.voice]
    if len(set(voices)) < len(voices):
        warnings.append("Two interviewers have the same voice")
    return warnings


def quote_name(step: CampaignStep) -> str:
    return f"“{step.name or KIND_NAMES[StepKind(step.kind)]}”"


def read_content[T](adapter: TypeAdapter[T], step: CampaignStep) -> T | None:
    return adapter.validate_python(step.content) if step.content else None


def read_submit_as(step: CampaignStep) -> list[SubmitAs]:
    """How the work is handed in. Older rounds have it only in their content."""
    if step.kind != StepKind.WORK_TASK:
        return []
    saved = step.submit_as or (step.content or {}).get("submit_as") or []
    return [SubmitAs(value) for value in saved]


def read_step(step: CampaignStep) -> StepRead:
    return StepRead.model_validate(step).model_copy(
        update={"submit_as": read_submit_as(step)}
    )


def find_submit_as_problem(kind: StepKind, chosen: Collection[SubmitAs]) -> str | None:
    """Why a new choice cannot be saved."""
    if kind != StepKind.WORK_TASK:
        return RoundMessage.SUBMIT_AS_ONLY_WORK_TASK if chosen else None
    if len(set(chosen)) > 1 and {SubmitAs.CODE, SubmitAs.PROJECT} & set(chosen):
        return RoundMessage.SUBMIT_AS_ALONE
    if SubmitAs.PROJECT in chosen and not can_run_project():
        return RoundMessage.PROJECTS_NOT_READY
    return None


def simplify_submit_as(chosen: Sequence[SubmitAs]) -> list[SubmitAs]:
    """AI writes one kind of task, so code or a project is never mixed."""
    for alone in (SubmitAs.PROJECT, SubmitAs.CODE):
        if alone in chosen:
            return [alone]
    return list(dict.fromkeys(chosen))


# Prepared answers for AI_PROVIDER=demo. They go through the same checks as the AI's

PREPARED_SUBMIT_AS = [SubmitAs.TEXT, SubmitAs.FILE, SubmitAs.LINK]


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
    )[:MAX_SUGGESTED_ROUNDS]
    return SuggestedPlan(
        rounds=[
            SuggestedRound(
                kind=kind,
                name=KIND_NAMES[kind],
                reason="A prepared example. No AI was used.",
                skills=[skill.name for skill in groups[kind]],
                topics=[skill.name for skill in groups[kind]],
                submit_as=PREPARED_SUBMIT_AS if kind == StepKind.WORK_TASK else [],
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


def prepare_content(
    skills: Sequence[str], submit_as: Sequence[SubmitAs] = ()
) -> SuggestedWorkTask:
    shares = to_hundred([1] * len(skills))
    return SuggestedWorkTask(
        brief="Prepare a short example of the work this job needs. Explain your "
        "choices in a few sentences.",
        submit_as=list(submit_as) or PREPARED_SUBMIT_AS,
        kind_note="",
        file_types=list(FileType),
        code_tasks=[],
        project=None,
        criteria=[
            SuggestedCriterion(
                by_tests=False,
                problem=None,
                skill=skill,
                text=f"Shows {skill} clearly and without help",
                marks=marks,
            )
            for skill, marks in zip(skills, shares, strict=True)
        ],
    )


def prepare_discussion() -> SuggestedDiscussion:
    return SuggestedDiscussion(
        topic="Should every team decide on its own how it works?",
        brief="Some companies let each team choose its own way of working. Others have "
        "one way for everyone. Discuss both sides, and try to agree on one advice.",
        category=TopicCategory.BUSINESS,
    )


def find_discussion_warnings(step: CampaignStep) -> list[str]:
    if (step.content or {}).get("topic_source") != TopicSource.CHOOSE_AT_PLAN:
        return []
    warning = (
        "Choose the topic for each candidate after you set their time. Without a topic "
        "they cannot start"
    )
    return [warning]


def prepare_option(request: str) -> SuggestedOption:
    return SuggestedOption(
        kind=StepKind.WORK_TASK,
        name=request,
        reason="The candidate gets a brief and hands in the result.",
        skills=[],
    )
