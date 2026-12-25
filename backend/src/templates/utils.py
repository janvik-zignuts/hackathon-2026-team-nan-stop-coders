"""The ready-made templates. They are part of the code, so no row can change them."""

from functools import cache
from uuid import NAMESPACE_URL, uuid5

from src.campaigns.constants import (
    CAMPAIGN_TEMPLATES,
    CampaignTemplate,
    Proof,
    StepKind,
    TemplateDefault,
)
from src.campaigns.schemas import NEW_INTERVIEW_SETUP, ScoreGuide
from src.questions import utils as question_utils
from src.questions.constants import QuestionSource
from src.questions.schemas import (
    CodeContent,
    CodeTest,
    SuggestedCode,
    SuggestedCodeTest,
)
from src.rounds.constants import KIND_NAMES
from src.rounds.utils import to_hundred
from src.templates.constants import READY_MADE_JOBS, ReadyMadeCode
from src.templates.schemas import (
    TemplateInterviewQuestion,
    TemplateJob,
    TemplateRound,
    TemplateSetup,
    TemplateSkill,
    TemplateTestQuestion,
)


def read_default(code: ReadyMadeCode) -> TemplateDefault:
    """Its title, its notes and the length of its rounds."""
    return next(row for row in CAMPAIGN_TEMPLATES if row.code == code)


@cache
def build_ready_made(code: ReadyMadeCode) -> TemplateSetup:
    """A test and an AI interview with sample questions. Do not change the result."""
    prepared, questions = question_utils.PREPARED_SUGGESTIONS[CampaignTemplate(code)]
    # Always the same ID for the same skill
    ids = {
        skill.name: str(uuid5(NAMESPACE_URL, f"verviq:template:{code}:{skill.name}"))
        for skill in prepared.skills
    }
    tests = [
        TemplateTestQuestion(
            **row.model_dump(exclude={"skill", "code"}),
            code=_read_code(row.code),
            skill_id=ids[row.skill],
            source=QuestionSource.BANK,
        )
        for row in questions.test_questions
    ]
    interview = [
        TemplateInterviewQuestion(
            **row.model_dump(exclude={"skill"}),
            skill_id=ids[row.skill],
            source=QuestionSource.PERSON,
        )
        for row in questions.interview_questions
    ]
    tested = {row.skill_id for row in tests}
    asked = {row.skill_id for row in interview}
    title, description = READY_MADE_JOBS[code]
    return TemplateSetup(
        job=TemplateJob(title=title, description=description),
        skills=[
            TemplateSkill(
                id=ids[skill.name],
                name=skill.name,
                need=skill.need,
                weight=skill.weight,
                reason=skill.reason,
                topics=skill.topics,
                proof=Proof.KNOW if ids[skill.name] in tested else skill.proof,
                score_guide=ScoreGuide(**skill.score_guide.model_dump()),
            )
            for skill in prepared.skills
        ],
        rounds=[
            TemplateRound(
                kind=step.kind,
                name=KIND_NAMES[step.kind],
                skill_ids=[
                    skill_id
                    for skill_id in ids.values()
                    if skill_id in (tested if step.kind == StepKind.TEST else asked)
                ],
                minutes=step.minutes,
                weight=step.weight,
                pass_mark=step.pass_mark,
                interview_setup=(
                    NEW_INTERVIEW_SETUP if step.kind == StepKind.INTERVIEW else None
                ),
                test_questions=tests if step.kind == StepKind.TEST else [],
                interview_questions=(
                    interview if step.kind == StepKind.INTERVIEW else []
                ),
            )
            for step in read_default(code).steps
        ],
    )


def _read_code(code: SuggestedCode | None) -> CodeContent | None:
    if code is None:
        return None

    def read(tests: list[SuggestedCodeTest]) -> list[CodeTest]:
        return [CodeTest(input=row.input, output=row.output) for row in tests]

    return CodeContent(
        starter={row.language: row.code for row in code.starter},
        sample_tests=read(code.sample_tests),
        hidden_tests=read(code.hidden_tests),
    )


def keep_interview(setup: TemplateSetup) -> TemplateSetup | None:
    """Only the first AI interview, with its skills. None when it has no questions."""
    row = next(
        (
            row
            for row in setup.rounds
            if row.kind == StepKind.INTERVIEW and row.interview_questions
        ),
        None,
    )
    if row is None:
        return None
    used = {
        *row.skill_ids,
        *(question.skill_id for question in row.interview_questions),
    }
    skills = [skill for skill in setup.skills if skill.id in used]
    shares = to_hundred([skill.weight for skill in skills])
    return TemplateSetup(
        job=setup.job,
        skills=[
            skill.model_copy(update={"weight": share})
            for skill, share in zip(skills, shares, strict=True)
        ],
        rounds=[row.model_copy(update={"weight": 100})],
    )
