from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.campaigns import service as campaign_service
from src.campaigns.constants import CampaignStatus, StepKind
from src.campaigns.models import (
    Campaign,
    CampaignJob,
    CampaignSkill,
    CampaignStep,
)
from src.exceptions import NotFoundError
from src.jobs import service as campaign_job_service
from src.jobs.service import LinkedJob
from src.pagination import PaginatedData, PaginationParams
from src.questions.constants import (
    MAX_INTERVIEW_QUESTIONS,
    MAX_TEST_QUESTIONS,
    AuditAction,
    QuestionMessage,
    QuestionSource,
    QuestionType,
)
from src.questions.exceptions import (
    LastQuestionError,
    QuestionLimitError,
    QuestionListChangedError,
    QuestionNotValidError,
)
from src.questions.models import InterviewQuestion, SavedQuestion, TestQuestion
from src.questions.schemas import (
    ApprovedQuestions,
    CampaignVersion,
    FromSavedRequest,
    InterviewQuestionChanged,
    InterviewQuestionCreate,
    InterviewQuestionRead,
    InterviewQuestionUpdate,
    QuestionsRead,
    SavedQuestionRead,
    TestQuestionChanged,
    TestQuestionContent,
    TestQuestionCreate,
    TestQuestionRead,
    TestQuestionsChanged,
    TestQuestionUpdate,
)
from src.questions.utils import content_values, find_content_errors

SKILL_NOT_FOUND = "Choose a skill of this job."

# Lookups that other modules use


async def list_test_questions(
    session: AsyncSession,
    campaign_job_id: str,
    *,
    step_id: str | None = None,
    approved_only: bool = False,
) -> list[TestQuestion]:
    """The questions of every test of a job, or of one round."""
    query = select(TestQuestion).where(
        TestQuestion.campaign_job_id == campaign_job_id,
        # Old questions whose round was removed long ago
        TestQuestion.step_id.is_not(None),
        TestQuestion.deleted_at.is_(None),
    )
    if step_id is not None:
        query = query.where(TestQuestion.step_id == step_id)
    if approved_only:
        query = query.where(TestQuestion.approved_at.is_not(None))
    rows = await session.scalars(
        query.order_by(TestQuestion.position, TestQuestion.created_at, TestQuestion.id)
    )
    return list(rows)


async def list_interview_questions(
    session: AsyncSession, campaign_job_id: str, *, step_id: str | None = None
) -> list[InterviewQuestion]:
    """The questions of every interview of a job, or of one round."""
    query = select(InterviewQuestion).where(
        InterviewQuestion.campaign_job_id == campaign_job_id,
        InterviewQuestion.step_id.is_not(None),
        InterviewQuestion.deleted_at.is_(None),
    )
    if step_id is not None:
        query = query.where(InterviewQuestion.step_id == step_id)
    rows = await session.scalars(
        query.order_by(
            InterviewQuestion.position,
            InterviewQuestion.created_at,
            InterviewQuestion.id,
        )
    )
    return list(rows)


# Shared parts


async def _lock_job_of(
    session: AsyncSession,
    context: AuthContext,
    model: type[TestQuestion] | type[InterviewQuestion] | type[CampaignSkill],
    row_id: str,
) -> tuple[Campaign, LinkedJob] | None:
    """Lock the campaign and job of a question or skill, before the row is read.

    None when there is no such row in the organisation.
    """
    found = (
        await session.execute(
            select(CampaignJob.campaign_id, CampaignJob.job_id)
            .join(model, model.campaign_job_id == CampaignJob.id)
            .join(Campaign, Campaign.id == CampaignJob.campaign_id)
            .where(
                model.id == row_id,
                model.deleted_at.is_(None),
                CampaignJob.deleted_at.is_(None),
                Campaign.organisation_id == context.organisation_id,
                Campaign.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if found is None:
        return None
    campaign_id, job_id = found
    return await campaign_service.prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )


async def _load_test_question(
    session: AsyncSession, context: AuthContext, question_id: str
) -> tuple[Campaign, LinkedJob, TestQuestion]:
    locked = await _lock_job_of(session, context, TestQuestion, question_id)
    if locked is None:
        raise NotFoundError
    campaign, linked = locked
    question = await session.scalar(
        select(TestQuestion).where(
            TestQuestion.id == question_id,
            TestQuestion.campaign_job_id == linked.link.id,
            TestQuestion.deleted_at.is_(None),
        )
    )
    if question is None:
        raise NotFoundError
    return campaign, linked, question


async def _load_interview_question(
    session: AsyncSession, context: AuthContext, question_id: str
) -> tuple[Campaign, LinkedJob, InterviewQuestion]:
    locked = await _lock_job_of(session, context, InterviewQuestion, question_id)
    if locked is None:
        raise NotFoundError
    campaign, linked = locked
    question = await session.scalar(
        select(InterviewQuestion).where(
            InterviewQuestion.id == question_id,
            InterviewQuestion.campaign_job_id == linked.link.id,
            InterviewQuestion.deleted_at.is_(None),
        )
    )
    if question is None:
        raise NotFoundError
    return campaign, linked, question


async def _lock_job_of_skill(
    session: AsyncSession, context: AuthContext, campaign_id: str, skill_id: str
) -> tuple[Campaign, LinkedJob]:
    """A new question belongs to the job of its skill."""
    locked = await _lock_job_of(session, context, CampaignSkill, skill_id)
    if locked is None or locked[0].id != campaign_id:
        # Someone else's campaign is not found, whatever the skill is
        await campaign_service.get_campaign(session, context, campaign_id)
        raise QuestionNotValidError({"skill_id": SKILL_NOT_FOUND})
    # Again, because the skill could have been removed before the lock
    await _check_skill(session, locked[1].link.id, skill_id)
    return locked


async def _check_skill(
    session: AsyncSession, campaign_job_id: str, skill_id: str
) -> None:
    found = await session.scalar(
        select(CampaignSkill.id).where(
            CampaignSkill.id == skill_id,
            CampaignSkill.campaign_job_id == campaign_job_id,
            CampaignSkill.deleted_at.is_(None),
        )
    )
    if found is None:
        raise QuestionNotValidError({"skill_id": SKILL_NOT_FOUND})


async def _find_step(
    session: AsyncSession, campaign_job_id: str, kind: StepKind, step_id: str | None
) -> CampaignStep:
    """The round a new question goes to. It can be left out when there is only one."""
    found = [
        step
        for step in await campaign_service.list_job_steps(session, campaign_job_id)
        if step.kind == kind and step_id in (None, step.id)
    ]
    if len(found) != 1:
        raise QuestionNotValidError({"step_id": QuestionMessage.CHOOSE_ROUND})
    return found[0]


async def _reopen_round_of(
    session: AsyncSession,
    context: AuthContext,
    campaign: Campaign,
    link: CampaignJob,
    question: TestQuestion | InterviewQuestion,
) -> None:
    """The round of a changed question must be approved again."""
    step = await session.get(CampaignStep, question.step_id)
    if step is not None and step.deleted_at is None:
        await campaign_service.reopen_round(
            session, campaign, link, step, context.user.id
        )


async def _next_position(
    session: AsyncSession,
    model: type[TestQuestion] | type[InterviewQuestion],
    campaign_job_id: str,
    *,
    adding: int,
    limit: int,
) -> int:
    """Position for the next question. Refuses when the job would have too many."""
    count, last = (
        await session.execute(
            select(func.count(), func.max(model.position)).where(
                model.campaign_job_id == campaign_job_id, model.deleted_at.is_(None)
            )
        )
    ).one()
    if count + adding > limit:
        raise QuestionLimitError
    return 0 if last is None else last + 1


async def _check_not_last(
    session: AsyncSession,
    campaign: Campaign,
    link: CampaignJob,
    remaining: int,
) -> None:
    """A published round without questions could not be taken by anyone."""
    if not remaining and await campaign_service.must_stay_complete(
        session, campaign, link
    ):
        raise LastQuestionError


def _approve(question: TestQuestion, context: AuthContext) -> None:
    question.approved_by = context.user.id
    question.approved_at = datetime.now(UTC)
    question.mark_updated(context.user.id)


def _record(
    session: AsyncSession,
    context: AuthContext,
    campaign: Campaign,
    action: AuditAction,
    question_ids: list[str],
) -> None:
    """Record a change of the campaign's questions. Never their text."""
    campaign_service.touch_campaign(campaign, context.user.id)
    audit_service.record_event(
        session,
        action=action,
        entity_type=campaign.__tablename__,
        entity_id=campaign.id,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"question_ids": question_ids},
    )


def _test_question_changed(
    campaign: Campaign, question: TestQuestion
) -> TestQuestionChanged:
    return TestQuestionChanged(
        question=TestQuestionRead.model_validate(question),
        campaign_updated_at=campaign.updated_at,
    )


def _interview_question_changed(
    campaign: Campaign, question: InterviewQuestion
) -> InterviewQuestionChanged:
    return InterviewQuestionChanged(
        question=InterviewQuestionRead.model_validate(question),
        campaign_updated_at=campaign.updated_at,
    )


# Test questions


async def get_questions(
    session: AsyncSession, context: AuthContext, campaign_id: str, job_id: str | None
) -> QuestionsRead:
    campaign = await campaign_service.get_campaign(session, context, campaign_id)
    linked = await campaign_job_service.find_job(session, campaign.id, job_id)
    test_questions = await list_test_questions(session, linked.link.id)
    interview_questions = await list_interview_questions(session, linked.link.id)
    return QuestionsRead(
        job_id=linked.job.id,
        test_questions=[TestQuestionRead.model_validate(row) for row in test_questions],
        interview_questions=[
            InterviewQuestionRead.model_validate(row) for row in interview_questions
        ],
        locked=linked.link.scoring_locked_at is not None
        or campaign.status == CampaignStatus.CLOSED,
        campaign_updated_at=campaign.updated_at,
    )


async def add_test_question(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    data: TestQuestionCreate,
) -> TestQuestionChanged:
    if errors := find_content_errors(data):
        raise QuestionNotValidError(errors)
    campaign, linked = await _lock_job_of_skill(
        session, context, campaign_id, data.skill_id
    )
    step = await _find_step(session, linked.link.id, StepKind.TEST, data.step_id)
    question = TestQuestion(
        campaign_id=campaign.id,
        campaign_job_id=linked.link.id,
        step_id=step.id,
        skill_id=data.skill_id,
        source=QuestionSource.PERSON,
        position=await _next_position(
            session, TestQuestion, linked.link.id, adding=1, limit=MAX_TEST_QUESTIONS
        ),
        **content_values(data),
    )
    question.mark_created(context.user.id)
    _approve(question, context)
    session.add(question)
    await session.flush()
    await campaign_service.reopen_round(
        session, campaign, linked.link, step, context.user.id
    )
    _record(session, context, campaign, AuditAction.TEST_QUESTION_ADDED, [question.id])
    await session.commit()
    return _test_question_changed(campaign, question)


async def update_test_question(
    session: AsyncSession,
    context: AuthContext,
    question_id: str,
    data: TestQuestionUpdate,
) -> TestQuestionChanged:
    campaign, linked, question = await _load_test_question(
        session, context, question_id
    )
    changes = data.model_dump(exclude_unset=True)
    skill_id = changes.pop("skill_id", question.skill_id)
    if skill_id != question.skill_id:
        await _check_skill(session, linked.link.id, skill_id)

    current = {
        name: getattr(question, name)
        for name in TestQuestionContent.model_fields
        if name != "code"
    }
    content = TestQuestionContent.model_validate(
        {**current, "code": question.code or None, **changes}
    )
    errors = find_content_errors(content)
    if (
        content.type == QuestionType.CHOICE
        and "options" in changes
        and "correct_option" not in changes
    ):
        # The old index could now point to another option
        errors["correct_option"] = "Send the correct option together with the options."
    if errors:
        raise QuestionNotValidError(errors)

    question.skill_id = skill_id
    for name, value in content_values(content).items():
        setattr(question, name, value)
    _approve(question, context)
    await _reopen_round_of(session, context, campaign, linked.link, question)
    _record(
        session, context, campaign, AuditAction.TEST_QUESTION_UPDATED, [question.id]
    )
    await session.commit()
    return _test_question_changed(campaign, question)


async def approve_test_question(
    session: AsyncSession, context: AuthContext, question_id: str
) -> TestQuestionChanged:
    campaign, _, question = await _load_test_question(session, context, question_id)
    # A second click keeps the first approval
    if question.approved_at is None:
        _approve(question, context)
        _record(
            session,
            context,
            campaign,
            AuditAction.TEST_QUESTION_APPROVED,
            [question.id],
        )
        await session.commit()
    return _test_question_changed(campaign, question)


async def approve_test_questions(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    ids: list[str],
) -> ApprovedQuestions:
    """Approve the drafts a person has read. A draft that was added since stays one."""
    campaign, linked = await campaign_service.prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )
    drafts = [
        question
        for question in await list_test_questions(session, linked.link.id)
        if question.approved_at is None and question.id in ids
    ]
    approved_ids = [question.id for question in drafts]
    if drafts:
        for question in drafts:
            _approve(question, context)
        _record(
            session, context, campaign, AuditAction.TEST_QUESTION_APPROVED, approved_ids
        )
        await session.commit()
    return ApprovedQuestions(
        approved_ids=approved_ids, campaign_updated_at=campaign.updated_at
    )


async def remove_test_question(
    session: AsyncSession, context: AuthContext, question_id: str
) -> CampaignVersion:
    campaign, linked, question = await _load_test_question(
        session, context, question_id
    )
    others = await list_test_questions(
        session, linked.link.id, step_id=question.step_id, approved_only=True
    )
    await _check_not_last(
        session,
        campaign,
        linked.link,
        remaining=sum(other.id != question.id for other in others),
    )
    await _reopen_round_of(session, context, campaign, linked.link, question)
    question.mark_deleted(context.user.id)
    _record(
        session, context, campaign, AuditAction.TEST_QUESTION_REMOVED, [question.id]
    )
    await session.commit()
    return CampaignVersion(campaign_updated_at=campaign.updated_at)


async def order_test_questions(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    ids: list[str],
) -> TestQuestionsChanged:
    campaign, linked = await campaign_service.prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )
    questions = {
        question.id: question
        for question in await list_test_questions(session, linked.link.id)
    }
    # The round of the first question. The list must hold all of its questions
    step_id = questions[ids[0]].step_id if ids[0] in questions else None
    questions = {
        key: question
        for key, question in questions.items()
        if question.step_id == step_id
    }
    # Sorted lists, so an ID that is sent twice is refused too
    if sorted(ids) != sorted(questions):
        raise QuestionListChangedError
    ordered = [questions[question_id] for question_id in ids]
    for position, question in enumerate(ordered):
        if question.position != position:
            question.position = position
            question.mark_updated(context.user.id)
    campaign_service.touch_campaign(campaign, context.user.id)
    await session.commit()
    return TestQuestionsChanged(
        test_questions=[TestQuestionRead.model_validate(row) for row in ordered],
        campaign_updated_at=campaign.updated_at,
    )


# Interview questions


async def add_interview_question(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    data: InterviewQuestionCreate,
) -> InterviewQuestionChanged:
    campaign, linked = await _lock_job_of_skill(
        session, context, campaign_id, data.skill_id
    )
    step = await _find_step(session, linked.link.id, StepKind.INTERVIEW, data.step_id)
    question = InterviewQuestion(
        campaign_id=campaign.id,
        campaign_job_id=linked.link.id,
        step_id=step.id,
        source=QuestionSource.PERSON,
        position=await _next_position(
            session,
            InterviewQuestion,
            linked.link.id,
            adding=1,
            limit=MAX_INTERVIEW_QUESTIONS,
        ),
        **data.model_dump(exclude={"step_id"}),
    )
    question.mark_created(context.user.id)
    session.add(question)
    await session.flush()
    await campaign_service.reopen_round(
        session, campaign, linked.link, step, context.user.id
    )
    _record(
        session, context, campaign, AuditAction.INTERVIEW_QUESTION_ADDED, [question.id]
    )
    await session.commit()
    return _interview_question_changed(campaign, question)


async def update_interview_question(
    session: AsyncSession,
    context: AuthContext,
    question_id: str,
    data: InterviewQuestionUpdate,
) -> InterviewQuestionChanged:
    campaign, linked, question = await _load_interview_question(
        session, context, question_id
    )
    changes = data.model_dump(exclude_unset=True)
    if changes:
        if "skill_id" in changes:
            await _check_skill(session, linked.link.id, changes["skill_id"])
        for name, value in changes.items():
            setattr(question, name, value)
        question.mark_updated(context.user.id)
        await _reopen_round_of(session, context, campaign, linked.link, question)
        _record(
            session,
            context,
            campaign,
            AuditAction.INTERVIEW_QUESTION_UPDATED,
            [question.id],
        )
        await session.commit()
    return _interview_question_changed(campaign, question)


async def remove_interview_question(
    session: AsyncSession, context: AuthContext, question_id: str
) -> CampaignVersion:
    campaign, linked, question = await _load_interview_question(
        session, context, question_id
    )
    others = await list_interview_questions(
        session, linked.link.id, step_id=question.step_id
    )
    await _check_not_last(
        session,
        campaign,
        linked.link,
        remaining=len(others) - 1,
    )
    await _reopen_round_of(session, context, campaign, linked.link, question)
    question.mark_deleted(context.user.id)
    _record(
        session,
        context,
        campaign,
        AuditAction.INTERVIEW_QUESTION_REMOVED,
        [question.id],
    )
    await session.commit()
    return CampaignVersion(campaign_updated_at=campaign.updated_at)


# Saved questions


def _saved_question_read(saved: SavedQuestion) -> SavedQuestionRead:
    return SavedQuestionRead(
        id=saved.id,
        type=QuestionType(saved.type),
        skill=saved.skill,
        body=saved.body,
        **saved.data,
    )


async def list_saved_questions(
    session: AsyncSession,
    context: AuthContext,
    page: PaginationParams,
    *,
    search: str | None,
    question_type: QuestionType | None,
) -> PaginatedData[SavedQuestionRead]:
    query = select(SavedQuestion).where(
        SavedQuestion.organisation_id == context.organisation_id,
        SavedQuestion.deleted_at.is_(None),
    )
    if search and (text := search.strip()):
        query = query.where(
            or_(
                SavedQuestion.body.icontains(text, autoescape=True),
                SavedQuestion.skill.icontains(text, autoescape=True),
            )
        )
    if question_type is not None:
        query = query.where(SavedQuestion.type == question_type)
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    rows = await session.scalars(
        query.order_by(SavedQuestion.created_at.desc(), SavedQuestion.id)
        .offset((page.page - 1) * page.page_size)
        .limit(page.page_size)
    )
    return PaginatedData(
        items=[_saved_question_read(row) for row in rows],
        total=total or 0,
        page=page.page,
        page_size=page.page_size,
    )


async def save_question(
    session: AsyncSession, context: AuthContext, question_id: str
) -> SavedQuestionRead:
    """Keep a copy for later campaigns. The campaign itself does not change."""
    found = (
        await session.execute(
            select(TestQuestion, CampaignSkill.name)
            .join(Campaign, Campaign.id == TestQuestion.campaign_id)
            .join(CampaignSkill, CampaignSkill.id == TestQuestion.skill_id)
            .where(
                TestQuestion.id == question_id,
                TestQuestion.deleted_at.is_(None),
                CampaignSkill.deleted_at.is_(None),
                Campaign.organisation_id == context.organisation_id,
                Campaign.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if found is None:
        raise NotFoundError
    question, skill = found
    data: dict[str, Any] = {
        "marks": question.marks,
        "options": question.options,
        "correct_option": question.correct_option,
        "expected_points": question.expected_points,
        "code": question.code,
    }
    # Saving the same question again updates the copy, so the list has no duplicates
    saved = await session.scalar(
        select(SavedQuestion)
        .where(
            SavedQuestion.organisation_id == context.organisation_id,
            SavedQuestion.type == question.type,
            SavedQuestion.skill == skill,
            SavedQuestion.body == question.body,
            SavedQuestion.deleted_at.is_(None),
        )
        .limit(1)
    )
    if saved is None:
        saved = SavedQuestion(
            organisation_id=context.organisation_id,
            type=question.type,
            skill=skill,
            body=question.body,
            data=data,
        )
        saved.mark_created(context.user.id)
        session.add(saved)
    else:
        saved.data = data
        saved.mark_updated(context.user.id)
    await session.commit()
    return _saved_question_read(saved)


async def remove_saved_question(
    session: AsyncSession, context: AuthContext, saved_id: str
) -> None:
    saved = await session.scalar(
        select(SavedQuestion).where(
            SavedQuestion.id == saved_id,
            SavedQuestion.organisation_id == context.organisation_id,
            SavedQuestion.deleted_at.is_(None),
        )
    )
    if saved is None:
        raise NotFoundError
    saved.mark_deleted(context.user.id)
    await session.commit()


async def add_from_saved(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str | None,
    data: FromSavedRequest,
) -> TestQuestionsChanged:
    """Add copies of saved questions. Approved at once, because a person chose them."""
    campaign, linked = await campaign_service.prepare_setup_change(
        session, context, campaign_id, job_id=job_id, updated_at=None
    )
    ids = list(dict.fromkeys(data.ids))
    rows = await session.scalars(
        select(SavedQuestion).where(
            SavedQuestion.id.in_(ids),
            SavedQuestion.organisation_id == context.organisation_id,
            SavedQuestion.deleted_at.is_(None),
        )
    )
    saved = {row.id: row for row in rows}
    if len(saved) != len(ids):
        raise NotFoundError

    step = await _find_step(session, linked.link.id, StepKind.TEST, data.step_id)
    skills = await campaign_service.list_job_skills(session, linked.link.id)
    if data.skill_id and all(skill.id != data.skill_id for skill in skills):
        raise QuestionNotValidError({"skill_id": SKILL_NOT_FOUND})
    skill_ids = {skill.name.casefold(): skill.id for skill in skills}

    position = await _next_position(
        session,
        TestQuestion,
        linked.link.id,
        adding=len(ids),
        limit=MAX_TEST_QUESTIONS,
    )
    added: list[TestQuestion] = []
    for offset, saved_id in enumerate(ids):
        item = saved[saved_id]
        skill_id = skill_ids.get(item.skill.casefold(), data.skill_id)
        if skill_id is None:
            raise QuestionNotValidError(
                {
                    "skill_id": f"This job has no skill called {item.skill}. "
                    "Choose a skill for it."
                }
            )
        question = TestQuestion(
            campaign_id=campaign.id,
            campaign_job_id=linked.link.id,
            step_id=step.id,
            skill_id=skill_id,
            type=item.type,
            body=item.body,
            source=QuestionSource.BANK,
            position=position + offset,
            **item.data,
        )
        question.mark_created(context.user.id)
        _approve(question, context)
        added.append(question)
    session.add_all(added)
    await session.flush()
    await campaign_service.reopen_round(
        session, campaign, linked.link, step, context.user.id
    )
    _record(
        session,
        context,
        campaign,
        AuditAction.TEST_QUESTION_ADDED,
        [question.id for question in added],
    )
    questions = await list_test_questions(session, linked.link.id)
    await session.commit()
    return TestQuestionsChanged(
        test_questions=[TestQuestionRead.model_validate(row) for row in questions],
        campaign_updated_at=campaign.updated_at,
    )
