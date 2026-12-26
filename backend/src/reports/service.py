from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Select, and_, case, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts import service as attempt_service
from src.attempts.constants import (
    MARK_ATTEMPT_JOB,
    AttemptMode,
    AttemptState,
    MarkedBy,
    SubmittedBy,
    WarningReview,
)
from src.attempts.models import Attempt, AttemptWarning, Mark, SecondTry, TestAnswer
from src.audit import service as audit_service
from src.audit.models import AuditEvent
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.background_jobs import schemas as job_schemas
from src.background_jobs import service as job_service
from src.background_jobs.constants import JobStatus
from src.background_jobs.models import BackgroundJob
from src.campaigns import service as campaign_service
from src.campaigns.constants import CampaignStatus, StepKind
from src.campaigns.models import (
    Campaign,
    CampaignReviewer,
    CampaignSkill,
    CampaignStep,
)
from src.candidate_portal.constants import DeletionStatus, HelpStatus, HelpType
from src.candidate_portal.models import DeletionRequest, HelpRequest
from src.candidates import service as candidate_service
from src.candidates.constants import (
    FINAL_STAGES,
    CandidateSource,
    CandidateType,
    MatchStatus,
    RuleResult,
    Stage,
)
from src.candidates.models import Application, Candidate, Resume
from src.code_runs import service as code_run_service
from src.code_runs.schemas import ProblemResult
from src.code_runs.utils import list_problems
from src.exceptions import NotFoundError
from src.gd_evaluations.constants import EvaluationStatus as DiscussionStatus
from src.gd_evaluations.models import DiscussionEvaluation
from src.gd_evaluations.utils import to_mark
from src.interviews.constants import TurnKind
from src.interviews.models import CandidateQuestion, InterviewTurn, InterviewWindow
from src.jobs.models import Job
from src.jobs.schemas import JobBrief
from src.pagination import PaginatedData, PaginationParams
from src.proctoring import service as proctoring_service
from src.projects import service as project_service
from src.projects.schemas import ProjectResult
from src.questions.constants import InterviewerRole, QuestionType
from src.questions.models import InterviewQuestion, TestQuestion
from src.reports.constants import (
    EXPLORE_BELOW,
    INTERVIEWER_ACTIONS,
    LEVEL_TEXTS,
    MAX_BOARD_CARDS,
    MAX_COMPUTED_APPLICATIONS,
    MAX_EXPORT_ROWS,
    MAX_HOME_ACTIONS,
    RECOMMEND_JOB,
    RECOMMENDATION_NOTE,
    RECOMMENDATION_TEXTS,
    REPORT_NOTE,
    SOURCE_TEXTS,
    STRENGTH_FROM,
    ActionCode,
    ActionOwner,
    AnswerSource,
    ApplicationSort,
    AuditAction,
    CheckSource,
    Confidence,
    ReasonKind,
    RecommendationLabel,
    ReportState,
    RequestKind,
    ScoreStatus,
    SkillGroup,
)
from src.reports.exceptions import NotComparableError, NothingFinishedError
from src.reports.models import Recommendation
from src.reports.schemas import (
    AllowedActions,
    ApplicationAnswers,
    ApplicationDetail,
    ApplicationItem,
    ApplicationRatings,
    ApplicationReport,
    AttemptAnswers,
    AttemptRead,
    Board,
    BoardColumn,
    CampaignExport,
    ComparedCandidate,
    ComparedSkill,
    ComparedStep,
    Comparison,
    CriterionRead,
    DecisionRead,
    HistoryItem,
    HomeAction,
    HomeActions,
    MarkRead,
    NextAction,
    NotAskedQuestion,
    NoteRead,
    PersonRatings,
    RecommendationRead,
    RecommendationReason,
    ReportCheck,
    ReportRound,
    ReportSkill,
    ReportText,
    ReviewedRead,
    RuleRead,
    SecondTryRead,
    SkillFinding,
    SkillLevel,
    SkillRating,
    SkillRef,
    StepRef,
    StepResult,
    Support,
    TeamRating,
    TeamRequest,
    TestAnswerRead,
    TurnRead,
    WarningList,
    WarningRead,
    WindowRead,
)
from src.reports.utils import (
    WORKING,
    ApplicationFacts,
    ApplicationOverview,
    AttemptFacts,
    DiscussionFact,
    SkillTally,
    calculate_score,
    choose_next_action,
    export_filename,
    find_current_step,
    find_next_step,
    find_report_state,
    has_answer,
    is_time_missed,
    label_action,
    list_next_steps,
    list_shares,
    tally_criteria,
    to_level,
    write_csv,
)
from src.reviews.models import Decision, Rating, StepLeftOut, TeamNote
from src.rounds.constants import KIND_NAMES
from src.voice_interviews.constants import EvaluationStatus
from src.voice_interviews.models import (
    InterviewEvaluation,
    InterviewEvent,
    VoiceSession,
)
from src.work_tasks import service as work_task_service
from voice_agent.contract import EventType, QuestionOrigin

MAIN_TURNS = (TurnKind.QUESTION, TurnKind.OWN_ANSWER)


# Functions that other modules use


async def load_overviews(
    session: AsyncSession,
    applications: Sequence[Application],
    steps: Sequence[CampaignStep],
    skills: Sequence[CampaignSkill],
) -> dict[str, ApplicationOverview]:
    """Score, open warnings and next action, by application ID.

    The number of queries is the same for one or thousands of applications. They may
    belong to several jobs, when the steps and skills of all of them are given.
    """
    if not applications:
        return {}
    facts = await _load_facts(session, [row.id for row in applications], steps, skills)
    steps_by_job = campaign_service.group_by_job(steps)
    skills_by_job = campaign_service.group_by_job(skills)
    now = datetime.now(UTC)
    overviews = {}
    for application in applications:
        own = facts[application.id]
        own_steps = steps_by_job.get(application.campaign_job_id, [])
        overviews[application.id] = ApplicationOverview(
            score=calculate_score(
                own, own_steps, skills_by_job.get(application.campaign_job_id, [])
            ),
            warnings_to_check=own.warnings_to_check,
            next_action=choose_next_action(application, own, own_steps, now),
            next_step=find_next_step(application, own, own_steps),
            current_step=find_current_step(application, own_steps),
            interviewer_action=choose_next_action(
                application, own, own_steps, now, with_help_requests=False
            ),
            facts=own,
        )
    return overviews


async def can_see_marks(
    session: AsyncSession, context: AuthContext, application: Application
) -> bool:
    """HR always can. An interviewer rates first, so the AI does not influence them."""
    return _is_hr(context) or bool(
        await _list_rated(session, context, [application.id])
    )


async def queue_report_when_finished(
    session: AsyncSession, application: Application, *, actor_id: str | None
) -> None:
    """Make the report once every round that counts is finished. Does not commit."""
    if application.campaign_job_id is None:
        return
    await session.flush()
    overview, steps, _ = await _load_overview(session, application)
    if _has_finished_all(overview.facts, steps):
        await job_service.add_job(
            session,
            kind=RECOMMEND_JOB,
            subject_type=Application.__tablename__,
            subject_id=application.id,
            organisation_id=application.organisation_id,
            actor_id=actor_id,
        )


async def _load_facts(
    session: AsyncSession,
    application_ids: Collection[str],
    steps: Sequence[CampaignStep],
    skills: Sequence[CampaignSkill],
) -> dict[str, ApplicationFacts]:
    facts = {application_id: ApplicationFacts() for application_id in application_ids}

    attempts = await session.execute(
        select(
            Attempt.application_id,
            Attempt.id,
            Attempt.step_id,
            Attempt.number,
            Attempt.state,
        )
        .where(
            Attempt.application_id.in_(application_ids), Attempt.deleted_at.is_(None)
        )
        .order_by(Attempt.number)
    )
    for application_id, attempt_id, step_id, number, state in attempts:
        facts[application_id].attempts.append(
            AttemptFacts(id=attempt_id, step_id=step_id, number=number, state=state)
        )

    finished = (
        Attempt.application_id.in_(application_ids),
        Attempt.state == AttemptState.SUBMITTED,
        Attempt.deleted_at.is_(None),
    )
    test_marks = await session.execute(
        select(
            Attempt.application_id,
            Attempt.id,
            TestQuestion.skill_id,
            func.count(Mark.id),
            func.count(Mark.score),
            func.coalesce(func.sum(Mark.score * TestQuestion.marks), 0),
            # Only marked answers; a skill with an unmarked one has no score anyway
            func.coalesce(
                func.sum(case((Mark.score.is_not(None), TestQuestion.marks))), 0
            ),
            func.coalesce(func.sum(Mark.score), 0),
        )
        .join(Mark, and_(Mark.attempt_id == Attempt.id, Mark.deleted_at.is_(None)))
        .join(
            TestQuestion,
            and_(
                TestQuestion.id == Mark.question_id, TestQuestion.deleted_at.is_(None)
            ),
        )
        .where(*finished)
        .group_by(Attempt.application_id, Attempt.id, TestQuestion.skill_id)
    )
    for row in test_marks:
        application_id, attempt_id, skill_id, answers, marked, *sums = row
        weighted_sum, weight, plain_sum = (int(value) for value in sums)
        facts[application_id].tallies.setdefault(attempt_id, []).append(
            SkillTally(
                skill_id=skill_id,
                answers=answers,
                marked=marked,
                weighted_sum=weighted_sum,
                weight=weight,
                plain_sum=plain_sum,
            )
        )

    criteria_marks = await session.execute(
        select(
            Attempt.application_id,
            Attempt.id,
            Attempt.step_id,
            Mark.criterion,
            Mark.score,
        )
        .join(Mark, and_(Mark.attempt_id == Attempt.id, Mark.deleted_at.is_(None)))
        .where(*finished, Mark.criterion.is_not(None))
    )
    criteria_scores: dict[tuple[str, str, str], dict[int, int | None]] = {}
    for application_id, attempt_id, step_id, criterion, score in criteria_marks:
        criteria_scores.setdefault((application_id, attempt_id, step_id), {})[
            criterion or 0
        ] = score
    steps_by_id = {step.id: step for step in steps}
    for (application_id, attempt_id, step_id), scores in criteria_scores.items():
        if step_id in steps_by_id:
            facts[application_id].tallies[attempt_id] = tally_criteria(
                steps_by_id[step_id], scores
            )

    # From the turns, so a question without a mark row also counts as not marked
    interview_marks = await session.execute(
        select(
            Attempt.application_id,
            Attempt.id,
            InterviewTurn.skill_id,
            InterviewTurn.asked_by,
            func.count(InterviewTurn.id),
            func.count(Mark.score),
            func.coalesce(func.sum(Mark.score), 0),
        )
        .join(
            InterviewTurn,
            and_(
                InterviewTurn.attempt_id == Attempt.id,
                InterviewTurn.kind.in_(MAIN_TURNS),
                InterviewTurn.deleted_at.is_(None),
            ),
        )
        .outerjoin(
            Mark, and_(Mark.turn_id == InterviewTurn.id, Mark.deleted_at.is_(None))
        )
        .where(*finished)
        .group_by(
            Attempt.application_id,
            Attempt.id,
            InterviewTurn.skill_id,
            InterviewTurn.asked_by,
        )
    )
    shares = {skill.id: skill.weight for skill in skills}
    for row in interview_marks:
        application_id, attempt_id, skill_id, role, answers, marked, plain_sum = row
        share = shares.get(skill_id, 0)
        facts[application_id].tallies.setdefault(attempt_id, []).append(
            SkillTally(
                skill_id=skill_id,
                answers=answers,
                marked=marked,
                weighted_sum=int(plain_sum) * share,
                weight=marked * share,
                plain_sum=int(plain_sum),
                asked_by=role,
            )
        )

    not_asked = await session.execute(
        select(Attempt.application_id, Attempt.id, func.count(InterviewQuestion.id))
        .join(InterviewQuestion, InterviewQuestion.step_id == Attempt.step_id)
        .where(*finished, _was_not_asked())
        .group_by(Attempt.application_id, Attempt.id)
    )
    for application_id, attempt_id, number in not_asked:
        facts[application_id].not_asked[attempt_id] = number

    discussions = await session.execute(
        select(
            VoiceSession.application_id,
            VoiceSession.attempt_id,
            DiscussionEvaluation.status,
            DiscussionEvaluation.overall,
            DiscussionEvaluation.round_weight,
            DiscussionEvaluation.is_counted,
        )
        .join(DiscussionEvaluation, DiscussionEvaluation.session_id == VoiceSession.id)
        .where(
            VoiceSession.application_id.in_(application_ids),
            VoiceSession.deleted_at.is_(None),
            DiscussionEvaluation.is_current,
            DiscussionEvaluation.round_weight > 0,
            # Too little to judge is not a low score, so nothing of it counts
            or_(
                DiscussionEvaluation.status != DiscussionStatus.INSUFFICIENT,
                DiscussionEvaluation.is_counted.is_(False),
            ),
            DiscussionEvaluation.deleted_at.is_(None),
        )
    )
    for (
        application_id,
        attempt_id,
        status,
        overall,
        weight,
        is_counted,
    ) in discussions:
        if not is_counted:
            facts[application_id].excluded_discussions.add(attempt_id)
            continue
        facts[application_id].discussions[attempt_id] = DiscussionFact(
            weight=weight,
            mark=to_mark(overall) if overall is not None else None,
            has_failed=status == DiscussionStatus.FAILED,
        )

    warnings = await session.execute(
        select(Attempt.application_id, func.count(AttemptWarning.id))
        .join(AttemptWarning, AttemptWarning.attempt_id == Attempt.id)
        .where(
            Attempt.application_id.in_(application_ids),
            Attempt.deleted_at.is_(None),
            AttemptWarning.review.is_(None),
            AttemptWarning.deleted_at.is_(None),
        )
        .group_by(Attempt.application_id)
    )
    for application_id, number in warnings:
        facts[application_id].warnings_to_check = number

    help_requests = await session.execute(
        select(HelpRequest.application_id, func.count(HelpRequest.id))
        .where(
            HelpRequest.application_id.in_(application_ids),
            HelpRequest.status == HelpStatus.WAITING,
            HelpRequest.deleted_at.is_(None),
        )
        .group_by(HelpRequest.application_id)
    )
    for application_id, number in help_requests:
        facts[application_id].help_waiting = number

    windows = await session.execute(
        select(
            InterviewWindow.application_id,
            InterviewWindow.step_id,
            InterviewWindow.ends_at,
            InterviewWindow.new_time_request,
        ).where(
            InterviewWindow.application_id.in_(application_ids),
            InterviewWindow.deleted_at.is_(None),
        )
    )
    for application_id, step_id, ends_at, request in windows:
        facts[application_id].window_step_id = step_id
        facts[application_id].window_ends_at = ends_at
        facts[application_id].new_time_requested = request is not None

    second_tries = await session.execute(
        select(SecondTry.application_id, SecondTry.step_id).where(
            SecondTry.application_id.in_(application_ids),
            SecondTry.used_at.is_(None),
            SecondTry.deleted_at.is_(None),
        )
    )
    for application_id, step_id in second_tries:
        facts[application_id].second_tries.add(step_id)

    left_out = await session.execute(
        select(StepLeftOut.application_id, StepLeftOut.step_id).where(
            StepLeftOut.application_id.in_(application_ids),
            StepLeftOut.deleted_at.is_(None),
        )
    )
    for application_id, step_id in left_out:
        facts[application_id].left_out.add(step_id)
    return facts


def _was_not_asked() -> ColumnElement[bool]:
    """A must-ask question without a turn in the attempt.

    None in an interview that used no saved question, because AI wrote them all.
    """
    return and_(
        InterviewQuestion.deleted_at.is_(None),
        exists().where(
            InterviewTurn.attempt_id == Attempt.id,
            InterviewTurn.question_id.is_not(None),
            InterviewTurn.deleted_at.is_(None),
        ),
        ~exists().where(
            InterviewTurn.attempt_id == Attempt.id,
            InterviewTurn.question_id == InterviewQuestion.id,
            InterviewTurn.deleted_at.is_(None),
        ),
    )


# What the signed-in person may see


def _is_hr(context: AuthContext) -> bool:
    return "candidates.read" in context.permissions


async def _list_rated(
    session: AsyncSession, context: AuthContext, application_ids: Collection[str]
) -> set[str]:
    """Which of these applications the person has rated. All skills are rated at once."""
    if not application_ids:
        return set()
    rows = await session.scalars(
        select(Rating.application_id)
        .where(
            Rating.application_id.in_(application_ids),
            Rating.user_id == context.user.id,
            Rating.deleted_at.is_(None),
        )
        .distinct()
    )
    return set(rows)


def _can_rate(
    application: Application, overview: ApplicationOverview, *, has_rated: bool
) -> bool:
    """For a person who is assigned to the campaign."""
    return (
        overview.facts.has_finished_step
        and not has_rated
        and application.withdrawn_at is None
        and application.stage not in FINAL_STAGES
    )


def _choose_action(
    context: AuthContext,
    application: Application,
    overview: ApplicationOverview,
    rated: Collection[str],
) -> NextAction:
    if _is_hr(context):
        return overview.next_action
    # An interviewer only gets here for campaigns they are assigned to
    if _can_rate(application, overview, has_rated=application.id in rated):
        return NextAction(
            code=ActionCode.ADD_RATINGS, text="Add your ratings", who=ActionOwner.TEAM
        )
    return overview.interviewer_action


def _needs_action(context: AuthContext, action: NextAction) -> bool:
    if _is_hr(context):
        return action.who == ActionOwner.TEAM
    return action.code in INTERVIEWER_ACTIONS


async def _get_campaign(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> Campaign:
    """A campaign whose candidates this person can see."""
    campaign = await campaign_service.get_campaign(session, context, campaign_id)
    # `campaigns.read` opens every campaign, but not the candidates in it
    if not _is_hr(context) and not await campaign_service.is_reviewer(
        session, campaign_id, context.user.id
    ):
        raise NotFoundError
    return campaign


async def _load_names(
    session: AsyncSession, user_ids: Iterable[str | None]
) -> dict[str | None, str]:
    known = {user_id for user_id in user_ids if user_id}
    if not known:
        return {}
    rows = await session.execute(
        select(AppUser.id, AppUser.name).where(
            AppUser.id.in_(known), AppUser.deleted_at.is_(None)
        )
    )
    return {user_id: name for user_id, name in rows}


# Lists


@dataclass
class ListedApplication:
    application: Application
    candidate: Candidate
    job: Job

    @property
    def email(self) -> str:
        return self.candidate.email


def _select_applications(
    context: AuthContext, campaign_id: str, *, search: str | None = None
) -> Select[tuple[Application, Candidate, Job]]:
    query = (
        select(Application, Candidate, Job)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(Job, Job.id == Application.job_id)
        .where(
            Application.campaign_id == campaign_id,
            Application.organisation_id == context.organisation_id,
            Application.deleted_at.is_(None),
            Candidate.deleted_at.is_(None),
        )
    )
    if search and search.strip():
        text = search.strip()
        query = query.where(
            or_(
                Application.name.icontains(text, autoescape=True),
                Candidate.email.icontains(text, autoescape=True),
            )
        )
    return query


async def _fetch_applications(
    session: AsyncSession, query: Select[tuple[Application, Candidate, Job]]
) -> list[ListedApplication]:
    rows = await session.execute(query)
    return [
        ListedApplication(application, candidate, job)
        for application, candidate, job in rows
    ]


def _read_ref(step: CampaignStep | None) -> StepRef | None:
    if step is None:
        return None
    return StepRef(id=step.id, kind=StepKind(step.kind), name=step.name)


async def _build_items(
    session: AsyncSession,
    context: AuthContext,
    listed: Sequence[ListedApplication],
    overviews: dict[str, ApplicationOverview],
    rated: Collection[str],
) -> list[ApplicationItem]:
    if not listed:
        return []
    is_hr = _is_hr(context)
    resumes = await session.execute(
        select(Resume.application_id, Resume.match_status, Resume.match_score).where(
            Resume.application_id.in_([row.application.id for row in listed]),
            Resume.deleted_at.is_(None),
        )
    )
    match_scores = {
        application_id: score if status == MatchStatus.READY else None
        for application_id, status, score in resumes
    }
    items = []
    for row in listed:
        application = row.application
        overview = overviews[application.id]
        marks_hidden = not is_hr and application.id not in rated
        items.append(
            ApplicationItem(
                id=application.id,
                name=application.name,
                email=row.email,
                applied_at=application.created_at,
                job=JobBrief(job_id=row.job.id, title=row.job.title),
                type=CandidateType(application.type),
                source=CandidateSource(application.source),
                candidate_type=CandidateType(row.candidate.type),
                candidate_source=CandidateSource(row.candidate.source),
                stage=Stage(application.stage),
                current_step=_read_ref(overview.current_step),
                on_hold=application.on_hold,
                version=application.version,
                rule_result=RuleResult(application.rule_result),
                withdrawn=application.withdrawn_at is not None,
                has_resume=application.id in match_scores,
                resume_match_score=match_scores.get(application.id) if is_hr else None,
                score=None if marks_hidden else overview.score,
                marks_hidden=marks_hidden,
                warnings_to_check=overview.warnings_to_check,
                next_action=_choose_action(context, application, overview, rated),
            )
        )
    return items


async def list_applications(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    params: PaginationParams,
    *,
    search: str | None,
    stage: Stage | None,
    on_hold: bool | None,
    rule_result: RuleResult | None,
    job_id: str | None,
    source: CandidateSource | None,
    candidate_type: CandidateType | None,
    candidate_source: CandidateSource | None,
    needs_action: bool | None,
    include_withdrawn: bool,
    sort: ApplicationSort,
) -> PaginatedData[ApplicationItem]:
    await _get_campaign(session, context, campaign_id)
    query = _select_applications(context, campaign_id, search=search)
    if stage is not None:
        query = query.where(Application.stage == stage)
    if on_hold is not None:
        query = query.where(Application.on_hold.is_(on_hold))
    if rule_result is not None:
        query = query.where(Application.rule_result == rule_result)
    if job_id is not None:
        query = query.where(Application.job_id == job_id)
    if source is not None:
        query = query.where(Application.source == source)
    if candidate_type is not None:
        query = query.where(Candidate.type == candidate_type)
    if candidate_source is not None:
        query = query.where(Candidate.source == candidate_source)
    if not include_withdrawn:
        query = query.where(Application.withdrawn_at.is_(None))
    newest_first = query.order_by(Application.created_at.desc(), Application.id.desc())
    # The order would tell an interviewer who has the best marks
    by_score = sort == ApplicationSort.SCORE and _is_hr(context)
    first = (params.page - 1) * params.page_size
    steps = await campaign_service.list_campaign_steps(session, [campaign_id])
    skills = await campaign_service.list_campaign_skills(session, [campaign_id])

    if needs_action is None and not by_score:
        total = (
            await session.scalar(select(func.count()).select_from(query.subquery()))
            or 0
        )
        listed = await _fetch_applications(
            session, newest_first.offset(first).limit(params.page_size)
        )
        applications = [row.application for row in listed]
        overviews = await load_overviews(session, applications, steps, skills)
        rated = await _list_rated(session, context, list(overviews))
    else:
        # Both are calculated, so the page can only be cut after loading everyone
        listed = await _fetch_applications(
            session, newest_first.limit(MAX_COMPUTED_APPLICATIONS)
        )
        applications = [row.application for row in listed]
        overviews = await load_overviews(session, applications, steps, skills)
        rated = await _list_rated(session, context, list(overviews))
        if needs_action is not None:
            listed = [
                row
                for row in listed
                if _needs_action(
                    context,
                    _choose_action(
                        context,
                        row.application,
                        overviews[row.application.id],
                        rated,
                    ),
                )
                == needs_action
            ]
        if by_score:
            # A stable sort, so equal and missing scores stay newest first
            listed.sort(key=lambda row: _score_rank(overviews[row.application.id]))
        total = len(listed)
        listed = listed[first : first + params.page_size]

    return PaginatedData(
        items=await _build_items(session, context, listed, overviews, rated),
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


def _score_rank(overview: ApplicationOverview) -> int:
    """Highest total first, everyone without a total last."""
    return 1 if overview.score.total is None else -overview.score.total


async def get_board(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    *,
    search: str | None,
    job_id: str | None,
) -> Board:
    await _get_campaign(session, context, campaign_id)
    steps = await campaign_service.list_campaign_steps(session, [campaign_id])
    skills = await campaign_service.list_campaign_skills(session, [campaign_id])
    query = _select_applications(context, campaign_id, search=search).where(
        Application.withdrawn_at.is_(None)
    )
    if job_id is not None:
        query = query.where(Application.job_id == job_id)
    ranked = query.with_only_columns(
        Application.id,
        func.row_number()
        .over(
            partition_by=Application.stage,
            order_by=(Application.created_at.desc(), Application.id.desc()),
        )
        .label("place"),
    ).subquery()
    shown = select(ranked.c.id).where(ranked.c.place <= MAX_BOARD_CARDS)
    listed = await _fetch_applications(
        session,
        query.where(Application.id.in_(shown)).order_by(
            Application.created_at.desc(), Application.id.desc()
        ),
    )
    counts = await session.execute(
        query.with_only_columns(Application.stage, func.count(Application.id)).group_by(
            Application.stage
        )
    )
    totals = {stage: number for stage, number in counts}

    overviews = await load_overviews(
        session, [row.application for row in listed], steps, skills
    )
    items = await _build_items(session, context, listed, overviews, set())
    kinds = {step.kind for step in steps}
    return Board(
        columns=[
            BoardColumn(
                stage=stage,
                total=totals.get(stage, 0),
                items=[item for item in items if item.stage == stage],
            )
            for stage in Stage
            if stage not in set(StepKind) or stage in kinds or totals.get(stage)
        ]
    )


async def compare_applications(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    job_id: str,
    application_ids: Sequence[str],
) -> Comparison:
    """A few people of one job, with the same rounds and skills next to each other."""
    await _get_campaign(session, context, campaign_id)
    wanted = list(dict.fromkeys(application_ids))
    listed = {
        row.application.id: row
        for row in await _fetch_applications(
            session,
            _select_applications(context, campaign_id).where(
                Application.id.in_(wanted),
                Application.job_id == job_id,
                Application.withdrawn_at.is_(None),
            ),
        )
    }
    if len(listed) != len(wanted):
        raise NotComparableError
    rows = [listed[application_id] for application_id in wanted]
    applications = [row.application for row in rows]
    link_id = applications[0].campaign_job_id
    steps = await campaign_service.list_job_steps(session, link_id)
    skills = await campaign_service.list_job_skills(session, link_id)
    overviews = await load_overviews(session, applications, steps, skills)
    items = await _build_items(session, context, rows, overviews, set())
    ratings: dict[str, list[TeamRating]] = {}
    for application_id, skill_id, average, people in await session.execute(
        select(
            Rating.application_id,
            Rating.skill_id,
            func.avg(Rating.value),
            func.count(Rating.id),
        )
        .where(Rating.application_id.in_(wanted), Rating.deleted_at.is_(None))
        .group_by(Rating.application_id, Rating.skill_id)
    ):
        ratings.setdefault(application_id, []).append(
            TeamRating(
                skill_id=skill_id, average=round(float(average), 1), people=people
            )
        )
    candidates = []
    # At most four people, so a few queries for each are fine
    for application, item in zip(applications, items, strict=True):
        overview = overviews[application.id]
        candidates.append(
            ComparedCandidate(
                application=item,
                experience_years=_to_float(application.experience_years),
                location=application.location,
                skills=await _find_skills(session, overview, steps, skills),
                recommendation=await _read_recommendation(
                    session,
                    application.id,
                    _list_counted(overview.facts, steps),
                    skills,
                ),
                ratings=ratings.get(application.id, []),
            )
        )
    return Comparison(
        job=JobBrief(job_id=rows[0].job.id, title=rows[0].job.title),
        steps=[
            ComparedStep(
                step_id=step.id,
                kind=StepKind(step.kind),
                name=step.name,
                weight=step.weight,
                pass_mark=step.pass_mark,
            )
            for step in steps
        ],
        skills=[
            ComparedSkill(skill_id=skill.id, name=skill.name, weight=skill.weight)
            for skill in skills
        ],
        candidates=candidates,
    )


async def set_reviewed(
    session: AsyncSession, context: AuthContext, application_id: str, *, reviewed: bool
) -> ReviewedRead:
    """A label for the team: someone read the report. It never moves the candidate."""
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    if application.withdrawn_at is not None:
        raise NotFoundError
    if reviewed != (application.reviewed_at is not None):
        application.reviewed_at = datetime.now(UTC) if reviewed else None
        application.reviewed_by = context.user.id if reviewed else None
        application.mark_updated(context.user.id)
        audit_service.record_event(
            session,
            action=AuditAction.REVIEWED if reviewed else AuditAction.REVIEW_REMOVED,
            entity_type=Application.__tablename__,
            entity_id=application.id,
            organisation_id=application.organisation_id,
            actor_id=context.user.id,
            actor_label=context.user.name,
        )
    names = await _load_names(session, [application.reviewed_by])
    result = ReviewedRead(
        reviewed_at=application.reviewed_at,
        reviewed_by=names.get(application.reviewed_by),
    )
    await session.commit()
    return result


async def export_campaign(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> CampaignExport:
    campaign = await _get_campaign(session, context, campaign_id)
    steps = await campaign_service.list_campaign_steps(session, [campaign_id])
    skills = await campaign_service.list_campaign_skills(session, [campaign_id])
    listed = await _fetch_applications(
        session,
        _select_applications(context, campaign_id)
        .where(Application.withdrawn_at.is_(None))
        .order_by(Application.created_at.desc(), Application.id.desc())
        # One more than the limit is enough to see that rows are missing
        .limit(MAX_EXPORT_ROWS + 1),
    )
    truncated = len(listed) > MAX_EXPORT_ROWS
    listed = listed[:MAX_EXPORT_ROWS]
    overviews = await load_overviews(
        session, [row.application for row in listed], steps, skills
    )
    items = await _build_items(session, context, listed, overviews, set())
    # Jobs have their own steps and skills. The same kind or name shares one column, and
    # a second round of a kind gets its own, such as `test_2_score`
    columns_by_step: dict[str, str] = {}
    for own_steps in campaign_service.group_by_job(steps).values():
        seen: dict[str, int] = {}
        for step in own_steps:
            seen[step.kind] = number = seen.get(step.kind, 0) + 1
            columns_by_step[step.id] = (
                f"{step.kind}_score" if number == 1 else f"{step.kind}_{number}_score"
            )
    order = {kind.value: place for place, kind in enumerate(StepKind)}
    kind_of = {columns_by_step[step.id]: step.kind for step in steps}
    step_columns = sorted(
        kind_of, key=lambda name: (order[kind_of[name]], len(name), name)
    )
    skill_names: dict[str, str] = {}
    for skill in skills:
        skill_names.setdefault(skill.name.lower(), skill.name)

    columns = [
        "name",
        "email",
        "phone",
        "degree",
        "graduation_year",
        "marks_percent",
        "experience_years",
        "location",
        "job",
        "type",
        "source",
        "candidate_type",
        "candidate_source",
        "applied_at",
        "stage",
        "on_hold",
        "rule_result",
        "score_status",
        "overall_score",
        *step_columns,
        "below_pass_mark",
        *(f"skill: {name}" for name in skill_names.values()),
        "resume_match_score",
        "warnings_to_check",
        "next_action",
    ]
    rows = []
    for row, item in zip(listed, items, strict=True):
        application = row.application
        score = overviews[application.id].score
        step_scores = {
            columns_by_step[step.step_id]: step.score for step in score.steps
        }
        skill_scores = {skill.name.lower(): skill.score for skill in score.skills}
        rows.append(
            [
                application.name,
                row.email,
                application.phone,
                application.degree,
                application.graduation_year,
                application.marks_percent,
                application.experience_years,
                application.location,
                row.job.title,
                application.type,
                application.source,
                row.candidate.type,
                row.candidate.source,
                application.created_at.isoformat(timespec="seconds"),
                application.stage,
                "yes" if application.on_hold else "no",
                application.rule_result,
                score.status.value,
                score.total,
                *(step_scores.get(name) for name in step_columns),
                ", ".join(score.below_pass_mark),
                *(skill_scores.get(name) for name in skill_names),
                item.resume_match_score,
                item.warnings_to_check,
                item.next_action.text,
            ]
        )

    audit_service.record_event(
        session,
        action=AuditAction.EXPORTED,
        entity_type="campaign",
        entity_id=campaign.id,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"count": len(rows)},
    )
    export = CampaignExport(
        filename=export_filename(campaign.name, datetime.now(UTC).date().isoformat()),
        content=write_csv(columns, rows),
        rows=len(rows),
        truncated=truncated,
    )
    await session.commit()
    return export


async def list_home_actions(session: AsyncSession, context: AuthContext) -> HomeActions:
    query = (
        select(Application, Campaign.name, Job.title)
        .join(Campaign, Campaign.id == Application.campaign_id)
        .join(Job, Job.id == Application.job_id)
        .where(
            Campaign.organisation_id == context.organisation_id,
            Campaign.status.in_((CampaignStatus.PUBLISHED, CampaignStatus.PAUSED)),
            Campaign.deleted_at.is_(None),
            Application.organisation_id == context.organisation_id,
            Application.stage.not_in(FINAL_STAGES),
            Application.withdrawn_at.is_(None),
            Application.deleted_at.is_(None),
        )
        .order_by(Application.created_at, Application.id)
        .limit(MAX_COMPUTED_APPLICATIONS)
    )
    if not _is_hr(context):
        query = query.where(
            exists().where(
                CampaignReviewer.campaign_id == Campaign.id,
                CampaignReviewer.user_id == context.user.id,
                CampaignReviewer.deleted_at.is_(None),
            )
        )
    rows = [
        (application, campaign_name, job_title)
        for application, campaign_name, job_title in await session.execute(query)
    ]
    campaign_ids = {application.campaign_id for application, _, _ in rows}
    if not campaign_ids:
        return HomeActions(items=[], total=0)
    steps = await campaign_service.list_campaign_steps(session, campaign_ids)
    skills = await campaign_service.list_campaign_skills(session, campaign_ids)
    overviews = await load_overviews(
        session, [application for application, _, _ in rows], steps, skills
    )
    rated = await _list_rated(session, context, list(overviews))
    waiting = []
    for application, campaign_name, job_title in rows:
        action = _choose_action(context, application, overviews[application.id], rated)
        if _needs_action(context, action):
            waiting.append((application, campaign_name, job_title, action))
    order = {code: place for place, code in enumerate(ActionCode)}
    # A stable sort, so the oldest stay first within one kind
    waiting.sort(key=lambda entry: order[entry[3].code])
    return HomeActions(
        items=[
            HomeAction(
                application_id=application.id,
                campaign_id=application.campaign_id,
                campaign_name=campaign_name,
                job_title=job_title,
                name=application.name,
                stage=application.stage,
                on_hold=application.on_hold,
                applied_at=application.created_at,
                next_action=action,
            )
            for application, campaign_name, job_title, action in waiting[
                :MAX_HOME_ACTIONS
            ]
        ],
        total=len(waiting),
    )


# One candidate


async def _load_overview(
    session: AsyncSession, application: Application
) -> tuple[ApplicationOverview, list[CampaignStep], list[CampaignSkill]]:
    steps = await campaign_service.list_job_steps(session, application.campaign_job_id)
    skills = await campaign_service.list_job_skills(
        session, application.campaign_job_id
    )
    overviews = await load_overviews(session, [application], steps, skills)
    return overviews[application.id], steps, skills


async def _list_attempts(session: AsyncSession, application_id: str) -> list[Attempt]:
    rows = await session.scalars(
        select(Attempt)
        .where(Attempt.application_id == application_id, Attempt.deleted_at.is_(None))
        .order_by(Attempt.started_at, Attempt.number)
    )
    return list(rows)


def _read_attempt(
    attempt: Attempt, facts: ApplicationFacts, kinds: dict[str, str]
) -> AttemptRead:
    counted = facts.counted(attempt.step_id)
    return AttemptRead(
        id=attempt.id,
        step_id=attempt.step_id,
        step_kind=StepKind(kinds[attempt.step_id]),
        number=attempt.number,
        state=AttemptState(attempt.state),
        mode=AttemptMode(attempt.mode),
        started_at=attempt.started_at,
        deadline_at=attempt_service.get_deadline(
            attempt, kinds[attempt.step_id], datetime.now(UTC)
        ),
        submitted_at=attempt.submitted_at,
        submitted_by=SubmittedBy(attempt.submitted_by)
        if attempt.submitted_by
        else None,
        counted=counted is not None and counted.id == attempt.id,
    )


async def _find_neighbour(
    session: AsyncSession,
    context: AuthContext,
    application: Application,
    *,
    newer: bool,
) -> str | None:
    query = select(Application.id).where(
        Application.campaign_id == application.campaign_id,
        Application.organisation_id == context.organisation_id,
        Application.withdrawn_at.is_(None),
        Application.deleted_at.is_(None),
    )
    created_at, own_id = application.created_at, application.id
    if newer:
        query = query.where(
            or_(
                Application.created_at > created_at,
                and_(Application.created_at == created_at, Application.id > own_id),
            )
        ).order_by(Application.created_at, Application.id)
    else:
        query = query.where(
            or_(
                Application.created_at < created_at,
                and_(Application.created_at == created_at, Application.id < own_id),
            )
        ).order_by(Application.created_at.desc(), Application.id.desc())
    return await session.scalar(query.limit(1))


def _index_criteria(
    facts: ApplicationFacts, steps: Sequence[CampaignStep]
) -> dict[tuple[str, int], tuple[str, str]]:
    """Skill and text of each line of the scoring guides, by attempt and number."""
    return {
        (attempt.id, number): (line["skill_id"], line["text"])
        for step in steps
        if (attempt := facts.counted(step.id)) is not None
        for number, line in enumerate(step.content.get("criteria", []))
    }


async def _find_skills(
    session: AsyncSession,
    overview: ApplicationOverview,
    steps: Sequence[CampaignStep],
    skills: Sequence[CampaignSkill],
) -> list[SkillFinding]:
    """Score per skill, with the best quote and the answer it comes from."""
    facts = overview.facts
    counted = _list_counted(facts, steps)
    quotes: dict[str, tuple[Mark, str]] = {}
    criteria = _index_criteria(facts, steps)
    if counted:
        rows = await session.execute(
            select(
                Mark,
                func.coalesce(TestQuestion.skill_id, InterviewTurn.skill_id),
                func.coalesce(TestQuestion.body, InterviewTurn.body),
            )
            .outerjoin(
                TestQuestion,
                and_(
                    TestQuestion.id == Mark.question_id,
                    TestQuestion.deleted_at.is_(None),
                ),
            )
            .outerjoin(
                InterviewTurn,
                and_(
                    InterviewTurn.id == Mark.turn_id,
                    InterviewTurn.deleted_at.is_(None),
                ),
            )
            .where(
                Mark.attempt_id.in_(counted),
                Mark.quote != "",
                Mark.score.is_not(None),
                Mark.deleted_at.is_(None),
            )
            .order_by(Mark.score.desc(), Mark.id)
        )
        for mark, skill_id, body in rows:
            if mark.criterion is not None:
                skill_id, body = criteria.get(
                    (mark.attempt_id, mark.criterion), ("", "")
                )
            quotes.setdefault(skill_id, (mark, body))

    with_answers = {
        tally.skill_id
        for attempt_id in counted
        for tally in facts.tallies.get(attempt_id, [])
    }
    scores = {skill.skill_id: skill.score for skill in overview.score.skills}
    findings = []
    for skill in skills:
        score = scores.get(skill.id)
        no_evidence = skill.id not in with_answers
        group = None
        if score is not None and score >= STRENGTH_FROM:
            group = SkillGroup.STRENGTH
        elif (score is not None and score < EXPLORE_BELOW) or (
            no_evidence and overview.score.status != ScoreStatus.NOT_STARTED
        ):
            group = SkillGroup.WORTH_EXPLORING
        mark, question = quotes.get(skill.id, (None, None))
        findings.append(
            SkillFinding(
                skill_id=skill.id,
                name=skill.name,
                weight=skill.weight,
                score=score,
                group=group,
                no_evidence=no_evidence,
                quote=mark.quote if mark else None,
                reason=(mark.reason or None) if mark else None,
                attempt_id=mark.attempt_id if mark else None,
                question_id=mark.question_id if mark else None,
                turn_id=mark.turn_id if mark else None,
                criterion=mark.criterion if mark else None,
                question=question,
            )
        )
    return findings


# What AI recommends


@dataclass(frozen=True)
class AnswerEvidence:
    kind: str
    skill: str
    question: str
    score: int | None
    reason: str
    quote: str
    covered_points: list[str] | None
    missed_points: list[str] | None
    attempt_id: str
    question_id: str | None
    turn_id: str | None
    criterion: int | None


@dataclass(frozen=True)
class Evidence:
    """Everything a recommendation may be based on."""

    job_title: str
    skills: list[CampaignSkill]
    not_covered: list[CampaignSkill]
    total: int | None
    below_pass_mark: list[str]
    answers: list[AnswerEvidence]


def _list_counted(facts: ApplicationFacts, steps: Sequence[CampaignStep]) -> list[str]:
    """The tries that count for the score, by ID."""
    return [
        attempt.id
        for step in steps
        if step.id not in facts.left_out
        and (attempt := facts.counted(step.id)) is not None
    ]


def _has_finished_all(facts: ApplicationFacts, steps: Sequence[CampaignStep]) -> bool:
    active = [step for step in steps if step.id not in facts.left_out]
    return bool(active) and len(_list_counted(facts, steps)) == len(active)


async def load_evidence(session: AsyncSession, application: Application) -> Evidence:
    overview, steps, skills = await _load_overview(session, application)
    counted = _list_counted(overview.facts, steps)
    names = {skill.id: skill.name for skill in skills}
    kinds = {
        attempt.id: step.kind
        for step in steps
        if (attempt := overview.facts.counted(step.id)) is not None
    }
    rows = await session.execute(
        select(Mark, TestQuestion, InterviewTurn)
        .outerjoin(TestQuestion, TestQuestion.id == Mark.question_id)
        .outerjoin(InterviewTurn, InterviewTurn.id == Mark.turn_id)
        .where(Mark.attempt_id.in_(counted), Mark.deleted_at.is_(None))
        .order_by(
            TestQuestion.position, InterviewTurn.position, Mark.criterion, Mark.id
        )
    )
    criteria = _index_criteria(overview.facts, steps)
    answers: list[AnswerEvidence] = []
    covered: set[str] = set()
    for mark, question, turn in rows:
        if mark.criterion is not None:
            skill_id, body = criteria.get((mark.attempt_id, mark.criterion), ("", ""))
        else:
            source = question or turn
            skill_id, body = source.skill_id, source.body
        # A skipped interview question says nothing about the skill
        if skill_id not in names or (turn is not None and not turn.answer):
            continue
        covered.add(skill_id)
        answers.append(
            AnswerEvidence(
                kind=kinds[mark.attempt_id],
                skill=names[skill_id],
                question=body,
                score=mark.score,
                reason=mark.reason,
                quote=mark.quote,
                covered_points=mark.covered_points,
                missed_points=mark.missed_points,
                attempt_id=mark.attempt_id,
                question_id=mark.question_id,
                turn_id=mark.turn_id,
                criterion=mark.criterion,
            )
        )
    job_title = await session.scalar(
        select(Job.title).where(Job.id == application.job_id)
    )
    return Evidence(
        job_title=job_title or "",
        skills=skills,
        not_covered=[skill for skill in skills if skill.id not in covered],
        total=overview.score.total,
        below_pass_mark=overview.score.below_pass_mark,
        answers=answers,
    )


async def find_recommendation(
    session: AsyncSession, application_id: str
) -> Recommendation | None:
    return await session.scalar(
        select(Recommendation).where(
            Recommendation.application_id == application_id,
            Recommendation.deleted_at.is_(None),
        )
    )


async def request_recommendation(
    session: AsyncSession, context: AuthContext, application_id: str
) -> BackgroundJob:
    """Ask AI again, for example after a mark was changed."""
    application = await candidate_service.get_application(
        session, context, application_id
    )
    if application.campaign_job_id is None or application.withdrawn_at is not None:
        raise NotFoundError
    overview, steps, _ = await _load_overview(session, application)
    counted = _list_counted(overview.facts, steps)
    if not counted:
        raise NothingFinishedError
    job = None
    if _has_finished_all(overview.facts, steps):
        # Marks that could not be made come first. The report follows by itself
        marking = await campaign_service.list_background_jobs(
            session, application.organisation_id, MARK_ATTEMPT_JOB, counted
        )
        for attempt_id, row in marking.items():
            if row.status == JobStatus.FAILED:
                job = await job_service.add_job(
                    session,
                    kind=MARK_ATTEMPT_JOB,
                    subject_type=Attempt.__tablename__,
                    subject_id=attempt_id,
                    organisation_id=application.organisation_id,
                    actor_id=context.user.id,
                )
    if job is None:
        job = await job_service.add_job(
            session,
            kind=RECOMMEND_JOB,
            subject_type=Application.__tablename__,
            subject_id=application.id,
            organisation_id=application.organisation_id,
            actor_id=context.user.id,
        )
    audit_service.record_event(
        session,
        action=AuditAction.RECOMMENDATION_REQUESTED,
        entity_type=Application.__tablename__,
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"job_id": job.id},
    )
    await session.commit()
    return job


async def _read_recommendation(
    session: AsyncSession,
    application_id: str,
    counted: Sequence[str],
    skills: Sequence[CampaignSkill],
) -> RecommendationRead | None:
    found = await find_recommendation(session, application_id)
    if found is None:
        return None
    # `updated_at` of a mark also changes when a new try is marked
    changed = await session.scalar(
        select(
            exists().where(
                Mark.attempt_id.in_(counted),
                Mark.updated_at > found.based_on_at,
                Mark.deleted_at.is_(None),
            )
        )
    )
    label = RecommendationLabel(found.label)
    return RecommendationRead(
        label=label,
        label_text=RECOMMENDATION_TEXTS[label],
        confidence=Confidence(found.confidence),
        headline=found.headline,
        summary=found.summary,
        next_questions=found.next_questions,
        reasons=[RecommendationReason.model_validate(row) for row in found.reasons],
        skills_not_covered=[
            SkillRef(skill_id=skill.id, name=skill.name)
            for skill in skills
            if skill.id in found.skill_ids_not_covered
        ],
        note=RECOMMENDATION_NOTE,
        is_outdated=bool(changed)
        or bool({row["attempt_id"] for row in found.reasons} - set(counted)),
        is_simulated=found.is_simulated,
        created_at=found.created_at,
    )


async def _list_requests(
    session: AsyncSession,
    application: Application,
    attempts: Sequence[Attempt],
    overview: ApplicationOverview,
    window: InterviewWindow | None,
    kinds: dict[str, str],
    *,
    is_missed: bool,
) -> list[TeamRequest]:
    """What waits for HR at the top of the page, then help requests already answered."""
    help_requests = await session.scalars(
        select(HelpRequest)
        .where(
            HelpRequest.application_id == application.id,
            HelpRequest.deleted_at.is_(None),
        )
        .order_by(HelpRequest.created_at)
    )
    requests = [
        TeamRequest(
            kind=RequestKind.HELP_REQUEST,
            id=row.id,
            is_open=row.status in (HelpStatus.WAITING, HelpStatus.TALKING),
            created_at=row.created_at,
            help_type=HelpType(row.type),
            help_status=HelpStatus(row.status),
            note=row.note,
            reply=row.reply,
            meeting_url=row.meeting_url,
        )
        for row in help_requests
    ]
    requests.extend(
        TeamRequest(
            kind=RequestKind.SESSION_STOPPED,
            id=attempt.id,
            is_open=True,
            created_at=attempt.dropped_at or attempt.last_seen_at,
            step_kind=StepKind(kinds[attempt.step_id]),
        )
        for attempt in attempts
        if attempt.state == AttemptState.NEEDS_TEAM
        and attempt.step_id not in overview.facts.left_out
    )
    if window is not None and window.new_time_request is not None:
        requests.append(
            TeamRequest(
                kind=RequestKind.NEW_TIME_REQUESTED,
                id=None,
                is_open=True,
                created_at=window.updated_at,
                note=window.new_time_request,
                step_kind=StepKind(kinds.get(window.step_id or "", StepKind.INTERVIEW)),
            )
        )
    if window is not None and is_missed:
        requests.append(
            TeamRequest(
                kind=RequestKind.MISSED_TIME,
                id=None,
                is_open=True,
                created_at=window.ends_at,
                step_kind=StepKind(kinds.get(window.step_id or "", StepKind.INTERVIEW)),
            )
        )
    deletion = await session.scalar(
        select(DeletionRequest).where(
            DeletionRequest.application_id == application.id,
            DeletionRequest.status == DeletionStatus.ASKED,
            DeletionRequest.deleted_at.is_(None),
        )
    )
    if deletion is not None:
        requests.append(
            TeamRequest(
                kind=RequestKind.DELETION_REQUEST,
                id=deletion.id,
                is_open=True,
                created_at=deletion.created_at,
            )
        )
    return sorted(requests, key=lambda row: (not row.is_open, row.created_at))


def _to_float(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


async def get_application_detail(
    session: AsyncSession, context: AuthContext, application_id: str
) -> ApplicationDetail:
    application = await candidate_service.get_application(
        session, context, application_id
    )
    is_hr = _is_hr(context)
    row = (
        await session.execute(
            select(Campaign, Candidate, Job)
            .select_from(Application)
            .join(Campaign, Campaign.id == Application.campaign_id)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .join(Job, Job.id == Application.job_id)
            .where(
                Application.id == application.id,
                Campaign.organisation_id == context.organisation_id,
                Campaign.deleted_at.is_(None),
                Candidate.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None:
        raise NotFoundError
    campaign, candidate, job = row
    overview, steps, skills = await _load_overview(session, application)
    facts = overview.facts
    kinds = {step.id: step.kind for step in steps}
    attempts = await _list_attempts(session, application_id)
    rated = await _list_rated(session, context, [application_id])
    has_rated = application_id in rated
    marks_hidden = not is_hr and not has_rated
    is_assigned = await campaign_service.is_reviewer(
        session, campaign.id, context.user.id
    )

    window = await session.scalar(
        select(InterviewWindow).where(
            InterviewWindow.application_id == application_id,
            InterviewWindow.deleted_at.is_(None),
        )
    )
    is_missed = is_time_missed(application, facts, steps, datetime.now(UTC))
    second_tries = list(
        await session.scalars(
            select(SecondTry)
            .where(
                SecondTry.application_id == application_id,
                SecondTry.used_at.is_(None),
                SecondTry.deleted_at.is_(None),
            )
            .order_by(SecondTry.created_at)
        )
    )
    left_out = {
        entry.step_id: entry
        for entry in await session.scalars(
            select(StepLeftOut).where(
                StepLeftOut.application_id == application_id,
                StepLeftOut.deleted_at.is_(None),
            )
        )
    }
    requests = (
        await _list_requests(
            session,
            application,
            attempts,
            overview,
            window,
            kinds,
            is_missed=is_missed,
        )
        if is_hr
        else []
    )
    names = await _load_names(
        session,
        [
            application.rule_override_by,
            application.reviewed_by,
            *(entry.offered_by for entry in second_tries),
            *(entry.user_id for entry in left_out.values()),
        ],
    )

    step_scores = {step.step_id: step for step in overview.score.steps}
    step_results = []
    for step in steps:
        result = None if marks_hidden else step_scores.get(step.id)
        entry = left_out.get(step.id)
        step_results.append(
            StepResult(
                step_id=step.id,
                kind=StepKind(step.kind),
                name=step.name,
                minutes=step.minutes,
                weight=step.weight,
                pass_mark=step.pass_mark,
                score=result.score if result else None,
                parts=result.parts if result else None,
                below_pass_mark=result is not None and result.below_pass_mark,
                finished=facts.counted(step.id) is not None,
                answers_to_mark=facts.answers_to_mark(step.id),
                not_asked=facts.not_asked.get(counted.id, 0)
                if (counted := facts.counted(step.id))
                else 0,
                left_out=entry is not None,
                # It can tell about private help, such as a human interview
                left_out_reason=entry.reason if entry and is_hr else None,
                left_out_by=names.get(entry.user_id) if entry else None,
                left_out_at=entry.created_at if entry else None,
            )
        )

    recommendation_job = None
    if is_hr:
        jobs = await campaign_service.list_background_jobs(
            session, application.organisation_id, RECOMMEND_JOB, [application.id]
        )
        if found := jobs.get(application.id):
            recommendation_job = job_schemas.JobRead.model_validate(found)

    is_active = application.withdrawn_at is None
    can_update = "candidates.update" in context.permissions and is_active
    return ApplicationDetail(
        id=application.id,
        campaign_id=campaign.id,
        campaign_name=campaign.name,
        campaign_status=campaign.status,
        name=application.name,
        email=candidate.email,
        phone=application.phone,
        degree=application.degree,
        graduation_year=application.graduation_year,
        marks_percent=_to_float(application.marks_percent),
        experience_years=_to_float(application.experience_years),
        location=application.location,
        job=JobBrief(job_id=job.id, title=job.title),
        type=CandidateType(application.type),
        source=CandidateSource(application.source),
        candidate_type=CandidateType(candidate.type),
        candidate_source=CandidateSource(candidate.source),
        applied_at=application.created_at,
        data_notice_accepted_at=application.data_notice_accepted_at,
        withdrawn_at=application.withdrawn_at,
        stage=Stage(application.stage),
        current_step=_read_ref(overview.current_step),
        on_hold=application.on_hold,
        version=application.version,
        rule=RuleRead(
            result=RuleResult(application.rule_result),
            reasons=application.rule_reasons,
            override_reason=application.rule_override_reason,
            override_by=names.get(application.rule_override_by),
        ),
        support=Support(
            extra_time=application.extra_time,
            text_only=application.text_only,
            camera_off=application.camera_off,
        )
        if is_hr
        else None,
        next_action=_choose_action(context, application, overview, rated),
        marks_hidden=marks_hidden,
        score=None if marks_hidden else overview.score,
        steps=step_results,
        skills=[]
        if marks_hidden
        else await _find_skills(session, overview, steps, skills),
        recommendation=None
        if marks_hidden
        else await _read_recommendation(
            session, application.id, _list_counted(facts, steps), skills
        ),
        recommendation_job=recommendation_job,
        warnings_to_check=overview.warnings_to_check,
        reviewed_at=application.reviewed_at,
        reviewed_by=names.get(application.reviewed_by),
        attempts=[_read_attempt(attempt, facts, kinds) for attempt in attempts],
        requests=requests,
        window=WindowRead(
            step_id=window.step_id,
            starts_at=window.starts_at,
            ends_at=window.ends_at,
            time_zone=window.time_zone,
            missed=is_missed,
        )
        if window
        else None,
        second_tries=[
            SecondTryRead(
                step_id=entry.step_id,
                step_kind=StepKind(kinds[entry.step_id]),
                offered_by=names.get(entry.offered_by),
                offered_at=entry.created_at,
            )
            for entry in second_tries
        ],
        allowed=AllowedActions(
            can_decide="reports.decide" in context.permissions
            and is_active
            and application.stage not in FINAL_STAGES,
            can_rate=is_assigned
            and _can_rate(application, overview, has_rated=has_rated),
            can_change_marks=can_update,
            can_update=can_update,
            can_complete_deletion=context.is_owner
            and any(row.kind == RequestKind.DELETION_REQUEST for row in requests),
            next_step=_read_ref(overview.next_step),
        ),
        previous_id=await _find_neighbour(session, context, application, newer=True),
        next_id=await _find_neighbour(session, context, application, newer=False),
    )


# The report


async def get_report(
    session: AsyncSession, context: AuthContext, application_id: str
) -> ApplicationReport:
    """What a person needs to read before deciding, put together from saved results."""
    detail = await get_application_detail(session, context, application_id)
    application = await candidate_service.get_application(
        session, context, application_id
    )
    active = {step.step_id for step in detail.steps if not step.left_out}
    counted = [row for row in detail.attempts if row.counted and row.step_id in active]
    counted_ids = [row.id for row in counted]
    marking = await campaign_service.list_background_jobs(
        session, application.organisation_id, MARK_ATTEMPT_JOB, counted_ids
    )
    writing = (
        await campaign_service.list_background_jobs(
            session, application.organisation_id, RECOMMEND_JOB, [application.id]
        )
    ).get(application.id)
    is_scoring = await _is_scoring_discussion(session, counted_ids)
    state = find_report_state(
        detail,
        has_text=await find_recommendation(session, application.id) is not None,
        is_scoring=is_scoring,
        marking=[row.status for row in marking.values()],
        writing=writing.status if writing else None,
    )
    is_updating = (
        state == ReportState.READY and writing is not None and writing.status in WORKING
    )
    error_code = None
    if state == ReportState.FAILED and _is_hr(context):
        failed = [
            row
            for row in (writing, *marking.values())
            if row is not None and row.status == JobStatus.FAILED
        ]
        error_code = failed[0].error_code or None if failed else None

    limitations: list[str] = []
    hints_used = 0
    if not detail.marks_hidden:
        limitations, hints_used = await _load_voice_notes(session, counted_ids)
    answered, asked = await _count_answers(session, counted_ids)
    checks = await _list_checks(session, context, application)
    camera_checks = await proctoring_service.list_camera_checks(
        session, application.organisation_id, application.id
    )
    to_review = sum(check.review is None for check in checks)
    text = _read_report_text(detail.recommendation) if detail.recommendation else None
    return ApplicationReport(
        id=detail.id,
        campaign_id=detail.campaign_id,
        name=detail.name,
        job=detail.job,
        type=detail.type,
        stage=detail.stage,
        on_hold=detail.on_hold,
        version=detail.version,
        state=state,
        is_updating=is_updating,
        error_code=error_code,
        can_make_again="reports.create" in context.permissions
        and bool(counted)
        and not is_updating
        and state
        not in (ReportState.PREPARING, ReportState.NO_ANSWERS, ReportState.REMOVED),
        marks_hidden=detail.marks_hidden,
        text=text,
        finished_at=max(
            (row.submitted_at for row in counted if row.submitted_at), default=None
        ),
        questions_answered=answered,
        questions_total=asked
        + sum(step.not_asked for step in detail.steps if not step.left_out),
        score=detail.score,
        skills=[_read_report_skill(skill) for skill in detail.skills],
        rounds=_list_rounds(detail),
        limitations=limitations,
        hints_used=hints_used,
        checks=checks,
        checks_to_review=to_review,
        camera_checks=camera_checks,
        next_steps=list_next_steps(
            detail, text, checks_to_review=to_review, is_scoring=is_scoring
        )
        if text
        else [],
        next_action=detail.next_action,
        reviewed_at=detail.reviewed_at,
        reviewed_by=detail.reviewed_by,
        allowed=detail.allowed,
    )


def _read_report_text(found: RecommendationRead) -> ReportText:
    return ReportText(
        headline=found.headline,
        summary=found.summary,
        strengths=[row for row in found.reasons if row.kind == ReasonKind.STRENGTH],
        to_explore=[row for row in found.reasons if row.kind == ReasonKind.EXPLORE],
        skills_not_covered=found.skills_not_covered,
        next_questions=found.next_questions,
        note=REPORT_NOTE,
        # One from before reasons had a kind cannot fill the report
        is_outdated=found.is_outdated or any(row.kind is None for row in found.reasons),
        is_simulated=found.is_simulated,
        created_at=found.created_at,
    )


def _read_report_skill(skill: SkillFinding) -> ReportSkill:
    level = to_level(skill.score)
    if level is not None:
        level_text = LEVEL_TEXTS[level]
    else:
        level_text = "Not tested" if skill.no_evidence else "Not marked yet"
    return ReportSkill(**skill.model_dump(), level=level, level_text=level_text)


def _list_rounds(detail: ApplicationDetail) -> list[ReportRound]:
    active = [step for step in detail.steps if not step.left_out]
    shares = dict(
        zip(
            [step.step_id for step in active],
            list_shares([step.weight for step in active]),
            strict=True,
        )
    )
    minutes = {
        row.step_id: round((row.submitted_at - row.started_at).total_seconds() / 60)
        for row in detail.attempts
        if row.counted and row.submitted_at is not None
    }
    has_total = detail.score is not None and detail.score.total is not None
    rounds = []
    for step in detail.steps:
        share = shares.get(step.step_id, 0.0)
        points = None
        if has_total and step.score is not None and not step.left_out:
            points = round(step.score * share / 100, 1)
        rounds.append(
            ReportRound(
                step_id=step.step_id,
                kind=step.kind,
                name=step.name or KIND_NAMES[step.kind],
                finished=step.finished,
                left_out=step.left_out,
                share=share,
                score=step.score,
                points=points,
                parts=step.parts,
                pass_mark=step.pass_mark,
                below_pass_mark=step.below_pass_mark,
                minutes=minutes.get(step.step_id),
                answers_to_mark=step.answers_to_mark,
                not_asked=step.not_asked,
            )
        )
    return rounds


async def _is_scoring_discussion(
    session: AsyncSession, attempt_ids: Sequence[str]
) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    VoiceSession.attempt_id.in_(attempt_ids),
                    VoiceSession.deleted_at.is_(None),
                    DiscussionEvaluation.session_id == VoiceSession.id,
                    DiscussionEvaluation.is_current,
                    DiscussionEvaluation.status == DiscussionStatus.PROCESSING,
                    DiscussionEvaluation.deleted_at.is_(None),
                )
            )
        )
    )


async def _count_answers(
    session: AsyncSession, attempt_ids: Sequence[str]
) -> tuple[int, int]:
    """Answered and all questions of these tries. Follow-ups are part of a question."""
    if not attempt_ids:
        return 0, 0
    answered_turns, turns = (
        await session.execute(
            select(
                func.count(InterviewTurn.id).filter(InterviewTurn.answer != ""),
                func.count(InterviewTurn.id),
            ).where(
                InterviewTurn.attempt_id.in_(attempt_ids),
                InterviewTurn.kind.in_(MAIN_TURNS),
                InterviewTurn.deleted_at.is_(None),
            )
        )
    ).one()
    # A finished test has a mark for each of its questions, also for skipped ones
    test_questions = await session.scalar(
        select(func.count(Mark.id)).where(
            Mark.attempt_id.in_(attempt_ids),
            Mark.question_id.is_not(None),
            Mark.deleted_at.is_(None),
        )
    )
    values = await session.scalars(
        select(TestAnswer.value).where(
            TestAnswer.attempt_id.in_(attempt_ids), TestAnswer.deleted_at.is_(None)
        )
    )
    return (
        answered_turns + sum(has_answer(value) for value in values),
        turns + (test_questions or 0),
    )


async def _load_voice_notes(
    session: AsyncSession, attempt_ids: Sequence[str]
) -> tuple[list[str], int]:
    """What the assessment of a voice interview adds: its limits and the hints.

    Its levels stay out of the report, so each answer has one score: the mark.
    """
    rows = (
        await session.execute(
            select(InterviewEvaluation.limitations, InterviewEvaluation.hints_used)
            .join(VoiceSession, VoiceSession.id == InterviewEvaluation.session_id)
            .where(
                VoiceSession.attempt_id.in_(attempt_ids),
                VoiceSession.evaluation_status == EvaluationStatus.READY,
                VoiceSession.deleted_at.is_(None),
                InterviewEvaluation.deleted_at.is_(None),
            )
        )
    ).all()
    limitations = dict.fromkeys(text for texts, _ in rows for text in texts)
    return list(limitations), sum(hints for _, hints in rows)


async def _list_checks(
    session: AsyncSession, context: AuthContext, application: Application
) -> list[ReportCheck]:
    """Warnings of the browser and events of voice interviews, in one list."""
    warnings = await list_warnings(session, context, application.id)
    events = await session.scalars(
        select(InterviewEvent)
        .join(VoiceSession, VoiceSession.id == InterviewEvent.session_id)
        .where(
            VoiceSession.application_id == application.id,
            VoiceSession.organisation_id == application.organisation_id,
            VoiceSession.deleted_at.is_(None),
            InterviewEvent.type == EventType.INTEGRITY,
            InterviewEvent.deleted_at.is_(None),
        )
    )
    checks = [
        ReportCheck(
            id=row.id,
            source=CheckSource.WARNING,
            session_id=None,
            code=row.type,
            detail=row.place,
            seconds=row.seconds,
            explanation=row.explanation,
            happened_at=row.happened_at,
            review=row.review,
            review_note=row.review_note,
        )
        for row in warnings.items
    ]
    checks.extend(
        ReportCheck(
            id=event.id,
            source=CheckSource.VOICE_EVENT,
            session_id=event.session_id,
            code=event.category,
            detail=event.detail,
            seconds=None,
            explanation=None,
            happened_at=event.happened_at,
            review=WarningReview(event.review) if event.review else None,
            review_note=event.review_note,
        )
        for event in events
    )
    return sorted(checks, key=lambda check: (check.happened_at, check.id))


def _read_mark(mark: Mark | None, names: dict[str | None, str]) -> MarkRead | None:
    if mark is None:
        return None
    return MarkRead(
        id=mark.id,
        score=mark.score,
        marked_by=MarkedBy(mark.marked_by),
        is_ai_suggestion=mark.marked_by == MarkedBy.AI,
        reason=mark.reason,
        quote=mark.quote,
        covered_points=mark.covered_points,
        missed_points=mark.missed_points,
        first_score=mark.first_score,
        first_marked_by=MarkedBy(mark.first_marked_by)
        if mark.first_marked_by
        else None,
        changed_by=names.get(mark.changed_by),
        changed_at=mark.changed_at,
    )


def _find_source(turn: InterviewTurn) -> AnswerSource:
    if turn.kind == TurnKind.FOLLOW_UP:
        return AnswerSource.FOLLOW_UP
    if turn.kind == TurnKind.OWN_ANSWER:
        return AnswerSource.OWN_ANSWER
    if turn.candidate_question_id is not None:
        return AnswerSource.RESUME
    if turn.question_id is None:
        # The team can add questions to the invitation of one person
        is_from_team = turn.origin == QuestionOrigin.PREDEFINED
        return AnswerSource.TEAM if is_from_team else AnswerSource.AI_LIVE
    return AnswerSource.MUST_ASK


def _find_not_reached(
    attempt: Attempt,
    step: CampaignStep,
    skills: Sequence[CampaignSkill],
    turns: Sequence[InterviewTurn],
) -> list[SkillRef]:
    """Skills of an interview that nobody answered a question about."""
    if step.kind != StepKind.INTERVIEW or attempt.state != AttemptState.SUBMITTED:
        return []
    answered = {turn.skill_id for turn in turns if turn.answer}
    return [
        SkillRef(skill_id=skill.id, name=skill.name)
        for skill in skills
        if skill.id in step.skill_ids and skill.id not in answered
    ]


async def get_answers(
    session: AsyncSession, context: AuthContext, application_id: str
) -> ApplicationAnswers:
    application = await candidate_service.get_application(
        session, context, application_id
    )
    marks_hidden = not await can_see_marks(session, context, application)
    overview, steps, skills = await _load_overview(session, application)
    kinds = {step.id: step.kind for step in steps}
    steps_by_id = {step.id: step for step in steps}
    attempts = await _list_attempts(session, application_id)
    attempt_ids = [attempt.id for attempt in attempts]

    questions = list(
        await session.scalars(
            select(TestQuestion)
            .where(
                TestQuestion.campaign_job_id == application.campaign_job_id,
                TestQuestion.approved_at.is_not(None),
                TestQuestion.deleted_at.is_(None),
            )
            .order_by(TestQuestion.position, TestQuestion.created_at)
        )
    )
    answers = {
        (answer.attempt_id, answer.question_id): answer
        for answer in await session.scalars(
            select(TestAnswer).where(
                TestAnswer.attempt_id.in_(attempt_ids), TestAnswer.deleted_at.is_(None)
            )
        )
    }
    turns: dict[str, list[tuple[InterviewTurn, list[str]]]] = {}
    for turn, expected_points in await session.execute(
        select(
            InterviewTurn,
            func.coalesce(
                InterviewQuestion.expected_points, CandidateQuestion.expected_points
            ),
        )
        .outerjoin(
            InterviewQuestion,
            and_(
                InterviewQuestion.id == InterviewTurn.question_id,
                InterviewQuestion.deleted_at.is_(None),
            ),
        )
        .outerjoin(
            CandidateQuestion,
            and_(
                CandidateQuestion.id == InterviewTurn.candidate_question_id,
                CandidateQuestion.deleted_at.is_(None),
            ),
        )
        .where(
            InterviewTurn.attempt_id.in_(attempt_ids),
            InterviewTurn.deleted_at.is_(None),
        )
        .order_by(InterviewTurn.position)
    ):
        turns.setdefault(turn.attempt_id, []).append((turn, expected_points or []))
    marks: dict[tuple[str, str | None], Mark] = {}
    if not marks_hidden:
        rows = await session.scalars(
            select(Mark).where(
                Mark.attempt_id.in_(attempt_ids), Mark.deleted_at.is_(None)
            )
        )
        marks = {
            (row.attempt_id, row.question_id or row.turn_id or str(row.criterion)): row
            for row in rows
        }
    names = await _load_names(session, [mark.changed_by for mark in marks.values()])
    not_asked: dict[str, list[NotAskedQuestion]] = {}
    for attempt_id, missed in await session.execute(
        select(Attempt.id, InterviewQuestion)
        .join(InterviewQuestion, InterviewQuestion.step_id == Attempt.step_id)
        .where(
            Attempt.id.in_(attempt_ids),
            Attempt.state == AttemptState.SUBMITTED,
            _was_not_asked(),
        )
        .order_by(InterviewQuestion.position, InterviewQuestion.id)
    ):
        not_asked.setdefault(attempt_id, []).append(
            NotAskedQuestion(
                question_id=missed.id,
                skill_id=missed.skill_id,
                asked_by=InterviewerRole(missed.asked_by),
                body=missed.body,
            )
        )

    final_runs = (
        {}
        if marks_hidden
        else await code_run_service.list_final_runs(session, attempt_ids)
    )
    work_ids = [
        attempt.id
        for attempt in attempts
        if attempt.step_id and kinds[attempt.step_id] == StepKind.WORK_TASK
    ]
    work = await work_task_service.load_work(session, work_ids)
    project_runs = (
        {} if marks_hidden else await project_service.list_final_runs(session, work_ids)
    )

    def read_criteria(attempt: Attempt) -> list[CriterionRead]:
        content = steps_by_id[attempt.step_id].content
        return [
            CriterionRead(
                criterion=number,
                skill_id=line["skill_id"],
                text=line["text"],
                marks=line["marks"],
                mark=_read_mark(marks.get((attempt.id, str(number))), names),
            )
            for number, line in enumerate(content.get("criteria", []))
        ]

    def read_code(attempt: Attempt) -> list[ProblemResult]:
        problems = list_problems(steps_by_id[attempt.step_id].content)
        return [
            ProblemResult(
                problem=number,
                title=problem["title"],
                **code_run_service.read_final_run(
                    run, problem["hidden_tests"]
                ).model_dump(),
            )
            for number, problem in enumerate(problems, start=1)
            if (run := final_runs.get((attempt.id, None, number)))
        ]

    def read_project(attempt: Attempt) -> ProjectResult | None:
        run = project_runs.get(attempt.id)
        if run is None:
            return None
        project = steps_by_id[attempt.step_id].content.get("project") or {}
        return project_service.read_final_run(run, project.get("test_count"))

    def read_questions(attempt: Attempt) -> list[TestAnswerRead]:
        own = [row for row in questions if row.step_id == attempt.step_id]
        shown = attempt_service.arrange_questions(attempt, own)
        numbers = {row.id: number for number, row in enumerate(shown, start=1)}
        return [read_question(attempt, row, numbers[row.id]) for row in own]

    def read_question(
        attempt: Attempt, question: TestQuestion, shown_number: int
    ) -> TestAnswerRead:
        answer = answers.get((attempt.id, question.id))
        return TestAnswerRead(
            question_id=question.id,
            type=QuestionType(question.type),
            skill_id=question.skill_id,
            body=question.body,
            shown_number=shown_number,
            marks=question.marks,
            options=question.options,
            correct_option=None if marks_hidden else question.correct_option,
            expected_points=question.expected_points,
            answer=answer.value if answer else None,
            saved_at=answer.saved_at if answer else None,
            mark=_read_mark(marks.get((attempt.id, question.id)), names),
            code_result=code_run_service.read_final_run(
                final_run, (question.code or {}).get("hidden_tests") or []
            )
            if (final_run := final_runs.get((attempt.id, question.id, 1)))
            else None,
        )

    def read_turn(turn: InterviewTurn, expected_points: list[str]) -> TurnRead:
        source = _find_source(turn)
        return TurnRead(
            id=turn.id,
            position=turn.position,
            asked_by=InterviewerRole(turn.asked_by),
            kind=TurnKind(turn.kind),
            source=source,
            source_text=SOURCE_TEXTS[source],
            parent_id=turn.parent_id,
            test_question_id=turn.test_question_id,
            skill_id=turn.skill_id,
            body=turn.body,
            expected_points=expected_points,
            answer=turn.answer,
            asked_at=turn.asked_at,
            answered_at=turn.answered_at,
            mark=_read_mark(marks.get((turn.attempt_id, turn.id)), names),
        )

    result = ApplicationAnswers(
        marks_hidden=marks_hidden,
        attempts=[
            AttemptAnswers(
                attempt=_read_attempt(attempt, overview.facts, kinds),
                test_answers=read_questions(attempt)
                if kinds[attempt.step_id] == StepKind.TEST
                else [],
                turns=[read_turn(*entry) for entry in turns.get(attempt.id, [])],
                skills_not_reached=_find_not_reached(
                    attempt,
                    steps_by_id[attempt.step_id],
                    skills,
                    [turn for turn, _ in turns.get(attempt.id, [])],
                ),
                not_asked=not_asked.get(attempt.id, []),
                criteria=read_criteria(attempt),
                work=work.get(attempt.id),
                code_results=read_code(attempt),
                project_result=read_project(attempt),
            )
            for attempt in attempts
            # Without a campaign there is no step. Those answers are in the transcript
            if attempt.step_id is not None
        ],
    )
    audit_service.record_event(
        session,
        action=AuditAction.ANSWERS_OPENED,
        entity_type="application",
        entity_id=application_id,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
    )
    await session.commit()
    return result


async def list_warnings(
    session: AsyncSession, context: AuthContext, application_id: str
) -> WarningList:
    await candidate_service.get_application(session, context, application_id)
    rows = [
        (warning, number, kind)
        for warning, number, kind in await session.execute(
            select(AttemptWarning, Attempt.number, CampaignStep.kind)
            .join(Attempt, Attempt.id == AttemptWarning.attempt_id)
            .join(CampaignStep, CampaignStep.id == Attempt.step_id)
            .where(
                Attempt.application_id == application_id,
                Attempt.deleted_at.is_(None),
                AttemptWarning.deleted_at.is_(None),
                CampaignStep.deleted_at.is_(None),
            )
            .order_by(AttemptWarning.happened_at, AttemptWarning.id)
        )
    ]
    names = await _load_names(session, [warning.reviewed_by for warning, *_ in rows])
    return WarningList(
        items=[
            WarningRead(
                id=warning.id,
                attempt_id=warning.attempt_id,
                attempt_number=number,
                step_kind=kind,
                type=warning.type,
                happened_at=warning.happened_at,
                seconds=warning.seconds,
                characters=warning.characters,
                place=warning.place,
                explanation=warning.explanation,
                review=warning.review,
                review_note=warning.review_note,
                reviewed_by=names.get(warning.reviewed_by),
                reviewed_at=warning.reviewed_at,
            )
            for warning, number, kind in rows
        ],
        to_check=sum(warning.review is None for warning, *_ in rows),
    )


async def list_ratings(
    session: AsyncSession, context: AuthContext, application_id: str
) -> ApplicationRatings:
    application = await candidate_service.get_application(
        session, context, application_id
    )
    overview, _, skills = await _load_overview(session, application)
    has_rated = bool(await _list_rated(session, context, [application_id]))
    marks_hidden = not _is_hr(context) and not has_rated
    is_assigned = await campaign_service.is_reviewer(
        session, application.campaign_id, context.user.id
    )

    by_person: dict[str, list[Rating]] = {}
    if not marks_hidden:
        for rating in await session.scalars(
            select(Rating)
            .where(Rating.application_id == application_id, Rating.deleted_at.is_(None))
            .order_by(Rating.created_at, Rating.id)
        ):
            by_person.setdefault(rating.user_id, []).append(rating)
    names = await _load_names(session, by_person)
    scores = (
        {}
        if marks_hidden
        else {skill.skill_id: skill.score for skill in overview.score.skills}
    )
    return ApplicationRatings(
        marks_hidden=marks_hidden,
        has_rated=has_rated,
        can_rate=is_assigned and _can_rate(application, overview, has_rated=has_rated),
        skills=[
            SkillLevel(
                skill_id=skill.id,
                name=skill.name,
                ai_score=scores.get(skill.id),
                ai_level=to_level(scores.get(skill.id)),
            )
            for skill in skills
        ],
        people=[
            PersonRatings(
                user_id=user_id,
                name=names.get(user_id),
                rated_at=ratings[0].created_at,
                ratings=[SkillRating.model_validate(rating) for rating in ratings],
            )
            for user_id, ratings in by_person.items()
        ],
    )


async def _fetch_page(
    session: AsyncSession, query: Select[Any], params: PaginationParams
) -> tuple[list[Any], int]:
    total = await session.scalar(
        select(func.count()).select_from(query.order_by(None).subquery())
    )
    rows = await session.scalars(
        query.offset((params.page - 1) * params.page_size).limit(params.page_size)
    )
    return list(rows), total or 0


async def list_notes(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    params: PaginationParams,
) -> PaginatedData[NoteRead]:
    await candidate_service.get_application(session, context, application_id)
    notes, total = await _fetch_page(
        session,
        select(TeamNote)
        .where(TeamNote.application_id == application_id, TeamNote.deleted_at.is_(None))
        .order_by(TeamNote.created_at.desc(), TeamNote.id.desc()),
        params,
    )
    names = await _load_names(session, [note.user_id for note in notes])
    return PaginatedData(
        items=[
            NoteRead(
                id=note.id,
                body=note.body,
                author_id=note.user_id,
                author=names.get(note.user_id),
                created_at=note.created_at,
            )
            for note in notes
        ],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


async def list_decisions(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    params: PaginationParams,
) -> PaginatedData[DecisionRead]:
    await candidate_service.get_application(session, context, application_id)
    decisions, total = await _fetch_page(
        session,
        select(Decision)
        .where(Decision.application_id == application_id, Decision.deleted_at.is_(None))
        .order_by(Decision.created_at.desc(), Decision.id.desc()),
        params,
    )
    names = await _load_names(session, [decision.user_id for decision in decisions])
    return PaginatedData(
        items=[
            DecisionRead(
                id=decision.id,
                outcome=decision.outcome,
                reason=decision.reason,
                from_stage=decision.from_stage,
                to_stage=decision.to_stage,
                step_id=decision.step_id,
                unchecked_warnings=decision.unchecked_warnings,
                decided_by=names.get(decision.user_id),
                created_at=decision.created_at,
            )
            for decision in decisions
        ],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


async def list_history(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    params: PaginationParams,
) -> PaginatedData[HistoryItem]:
    await candidate_service.get_application(session, context, application_id)
    attempt_ids = select(Attempt.id).where(
        Attempt.application_id == application_id, Attempt.deleted_at.is_(None)
    )
    events, total = await _fetch_page(
        session,
        select(AuditEvent)
        .where(
            AuditEvent.organisation_id == context.organisation_id,
            AuditEvent.deleted_at.is_(None),
            or_(
                and_(
                    AuditEvent.entity_type == "application",
                    AuditEvent.entity_id == application_id,
                ),
                and_(
                    AuditEvent.entity_type == "attempt",
                    AuditEvent.entity_id.in_(attempt_ids),
                ),
            ),
        )
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()),
        params,
    )
    return PaginatedData(
        items=[
            HistoryItem(
                id=event.id,
                action=event.action,
                label=label_action(event.action),
                actor=event.actor_label,
                created_at=event.created_at,
                before=event.before,
                after=event.after,
            )
            for event in events
        ],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )
