import logging
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.attempts import service as attempt_service
from src.attempts.constants import (
    AttemptState,
    MarkedBy,
    SubmittedBy,
    WarningReview,
)
from src.attempts.models import Attempt, AttemptWarning, Mark, SecondTry
from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.campaigns import service as campaign_service
from src.campaigns.constants import (
    CALL_KINDS,
    CampaignStatus,
    StepKind,
)
from src.campaigns.models import Campaign, CampaignStep
from src.candidates import service as candidate_service
from src.candidates.constants import FINAL_STAGES, Stage
from src.candidates.models import Application
from src.exceptions import AppError, NotFoundError, PermissionDeniedError
from src.interviews import service as interview_service
from src.interviews.schemas import WindowInput
from src.messages import service as message_service
from src.messages.constants import MessageTemplate
from src.models import generate_id
from src.reports import service as report_service
from src.reports.constants import ScoreStatus
from src.reports.utils import find_current_step
from src.reviews.constants import (
    MIN_TIME_AFTER_CONTINUE,
    OPEN_TEMPLATES,
    RETURN_LIMIT_AFTER_CONTINUE,
    WINDOW_END_FIELD,
    AuditAction,
    BulkAction,
    DecisionOutcome,
    ReviewMessage,
)
from src.reviews.exceptions import (
    AlreadyDecidedError,
    ApplicationChangedError,
    ConfirmationNeededError,
    InvalidFieldError,
    ReviewConflictError,
    WithdrawnError,
)
from src.reviews.models import Decision, Rating, StepLeftOut, TeamNote
from src.reviews.schemas import (
    AttemptResult,
    BulkDecisionRequest,
    BulkDecisionResult,
    BulkItemResult,
    DecisionRequest,
    DecisionResult,
    LeaveOutRequest,
    LeaveOutResult,
    MarkChangeRequest,
    MarkChangeResult,
    NoteResult,
    RatingsResult,
    SecondTryRequest,
    SecondTryResult,
    SkillRatingInput,
    WarningReviewRequest,
    WarningReviewResult,
)
from src.voice_interviews import service as voice_service

logger = logging.getLogger(__name__)

# Shared lookups. The lock order is always campaign, application, attempt


async def _lock_application(
    session: AsyncSession, context: AuthContext, application_id: str
) -> tuple[Campaign, Application]:
    """Lock an application this person can open, so its state cannot change meanwhile.

    The campaign gets a shared lock: it cannot be closed or edited at the same time,
    but the team can work on several candidates at once.
    """
    campaign = await session.scalar(
        select(Campaign)
        .join(Application, Application.campaign_id == Campaign.id)
        .where(
            Application.id == application_id,
            Application.organisation_id == context.organisation_id,
            Application.deleted_at.is_(None),
            Campaign.organisation_id == context.organisation_id,
            Campaign.deleted_at.is_(None),
        )
        .with_for_update(read=True, of=Campaign)
        .execution_options(populate_existing=True)
    )
    if campaign is None:
        raise NotFoundError
    application = await candidate_service.get_application(
        session, context, application_id, for_update=True
    )
    return campaign, application


async def _lock_attempt(
    session: AsyncSession, context: AuthContext, attempt_id: str
) -> tuple[Campaign, Application, Attempt]:
    application_id = await session.scalar(
        select(Attempt.application_id)
        .join(Application, Application.id == Attempt.application_id)
        .where(
            Attempt.id == attempt_id,
            Attempt.deleted_at.is_(None),
            Application.organisation_id == context.organisation_id,
            Application.deleted_at.is_(None),
        )
    )
    if application_id is None:
        raise NotFoundError
    campaign, application = await _lock_application(session, context, application_id)
    attempt = await session.scalar(
        select(Attempt)
        .where(Attempt.id == attempt_id, Attempt.deleted_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if attempt is None:
        raise NotFoundError
    return campaign, application, attempt


async def _lock_latest_attempt(
    session: AsyncSession, application_id: str, step_id: str
) -> Attempt | None:
    """The highest number. An unfinished attempt is always the latest one."""
    return await session.scalar(
        select(Attempt)
        .where(
            Attempt.application_id == application_id,
            Attempt.step_id == step_id,
            Attempt.deleted_at.is_(None),
        )
        .order_by(Attempt.number.desc())
        .limit(1)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def _check_undecided(application: Application) -> None:
    if application.withdrawn_at is not None:
        raise WithdrawnError
    if application.stage in FINAL_STAGES:
        raise AlreadyDecidedError


async def _get_step(
    session: AsyncSession, campaign_job_id: str, step_id: str
) -> CampaignStep:
    for step in await campaign_service.list_job_steps(session, campaign_job_id):
        if step.id == step_id:
            return step
    raise NotFoundError


async def _list_left_out(
    session: AsyncSession, application_id: str
) -> dict[str, StepLeftOut]:
    rows = await session.scalars(
        select(StepLeftOut).where(
            StepLeftOut.application_id == application_id,
            StepLeftOut.deleted_at.is_(None),
        )
    )
    return {row.step_id: row for row in rows}


async def _has_finished(
    session: AsyncSession, application_id: str, step_id: str | None = None
) -> bool:
    query = select(Attempt.id).where(
        Attempt.application_id == application_id,
        Attempt.state == AttemptState.SUBMITTED,
        Attempt.deleted_at.is_(None),
    )
    if step_id is not None:
        query = query.where(Attempt.step_id == step_id)
    return await session.scalar(query.limit(1)) is not None


async def _set_window(
    session: AsyncSession,
    context: AuthContext,
    application: Application,
    step: CampaignStep,
    window: WindowInput | None,
) -> dict[str, str]:
    """Save the interview time and return its values for the message."""
    if window is None:
        raise InvalidFieldError("body.window", ReviewMessage.WINDOW_REQUIRED)
    saved = await interview_service.set_window(
        session,
        application=application,
        step=step,
        starts_at=window.starts_at,
        ends_at=window.ends_at,
        time_zone=window.time_zone,
        actor_id=context.user.id,
        field=WINDOW_END_FIELD,
    )
    await voice_service.ensure_invitation(session, application, step, saved, context)
    minutes = interview_service.get_round_minutes(application, step)
    return {
        "starts_at": window.starts_at.isoformat(),
        "ends_at": window.ends_at.isoformat(),
        "time_zone": window.time_zone,
        "minutes": str(minutes),
    }


def _record(
    session: AsyncSession,
    context: AuthContext,
    application: Application,
    action: AuditAction,
    *,
    before: dict | None = None,
    after: dict | None = None,
) -> None:
    """Add to the application's history. Never pass reasons, notes or names."""
    audit_service.record_event(
        session,
        action=action,
        entity_type=application.__tablename__,
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        before=before,
        after=after,
    )


# Decisions. Nothing else changes a stage


async def decide(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    data: DecisionRequest,
) -> DecisionResult:
    result = await _decide(
        session,
        context,
        application_id,
        outcome=data.outcome,
        reason=data.reason,
        version=data.version,
        confirm=data.confirm,
        window=data.window,
        message=data.message,
    )
    await session.commit()
    return result


async def _decide(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    *,
    outcome: DecisionOutcome,
    reason: str,
    version: int | None,
    confirm: bool,
    window: WindowInput | None,
    message: str | None = None,
    campaign_id: str | None = None,
) -> DecisionResult:
    """Save one decision with its message. Does not commit.

    `version` is None for bulk actions, which use the current one. `campaign_id`
    refuses people of another campaign.
    """
    campaign, application = await _lock_application(session, context, application_id)
    if campaign_id is not None and application.campaign_id != campaign_id:
        raise NotFoundError
    if version is not None and version != application.version:
        raise ApplicationChangedError(data={"version": application.version})
    _check_undecided(application)

    steps = await campaign_service.list_job_steps(session, application.campaign_job_id)
    skills = await campaign_service.list_job_skills(
        session, application.campaign_job_id
    )
    overviews = await report_service.load_overviews(
        session, [application], steps, skills
    )
    overview = overviews[application.id]

    from_stage = Stage(application.stage)
    stage = from_stage
    on_hold = False
    opened: CampaignStep | None = None
    template: MessageTemplate | None = None
    values: dict[str, str] | None = None

    if outcome == DecisionOutcome.MOVE_FORWARD:
        opened = await _find_step_to_open(
            session, campaign, application, steps, overview.next_step
        )
        stage = Stage(opened.kind)
        template = OPEN_TEMPLATES[StepKind(opened.kind)]
        if opened.kind in CALL_KINDS:
            values = await _set_window(session, context, application, opened, window)
    elif outcome == DecisionOutcome.HOLD:
        if application.on_hold:
            raise ReviewConflictError(ReviewMessage.ALREADY_ON_HOLD)
        on_hold = True
    elif outcome == DecisionOutcome.END_HOLD:
        if not application.on_hold:
            raise ReviewConflictError(ReviewMessage.NOT_ON_HOLD)
    else:
        if outcome == DecisionOutcome.SELECT and from_stage == Stage.APPLIED:
            raise ReviewConflictError(ReviewMessage.SELECT_TOO_EARLY)
        if not confirm and (
            overview.warnings_to_check or overview.score.status != ScoreStatus.COMPLETE
        ):
            raise ConfirmationNeededError(
                data={
                    "needs_confirmation": True,
                    "unchecked_warnings": overview.warnings_to_check,
                    "score_status": overview.score.status,
                }
            )
        if outcome == DecisionOutcome.SELECT:
            stage, template = Stage.SELECTED, MessageTemplate.SELECTED
        else:
            stage, template = Stage.REJECTED, MessageTemplate.NOT_SELECTED

    before = {"stage": from_stage, "on_hold": application.on_hold}
    application.stage = stage
    if opened is not None:
        application.current_step_id = opened.id
    application.on_hold = on_hold
    application.version += 1
    application.mark_updated(context.user.id)
    decision = Decision(
        id=generate_id(),
        application_id=application.id,
        user_id=context.user.id,
        outcome=outcome,
        reason=reason,
        from_stage=from_stage,
        to_stage=stage,
        step_id=opened.id if opened else None,
        unchecked_warnings=overview.warnings_to_check,
    )
    decision.mark_created(context.user.id)
    session.add(decision)
    _record(
        session,
        context,
        application,
        AuditAction.DECIDED,
        before=before,
        after={
            "stage": stage,
            "step_id": application.current_step_id,
            "on_hold": on_hold,
            "outcome": outcome,
            "unchecked_warnings": overview.warnings_to_check,
        },
    )
    await session.flush()

    queued = None
    if template is not None:
        queued = await message_service.queue_message(
            session,
            application=application,
            template=template,
            dedupe_key=f"decision:{decision.id}",
            values=values,
            body=message or None,
            actor_id=context.user.id,
        )
    return DecisionResult(
        decision_id=decision.id,
        application_id=application.id,
        outcome=outcome,
        from_stage=from_stage,
        stage=stage,
        on_hold=on_hold,
        version=application.version,
        unchecked_warnings=overview.warnings_to_check,
        message_queued=queued is not None,
    )


async def _find_step_to_open(
    session: AsyncSession,
    campaign: Campaign,
    application: Application,
    steps: list[CampaignStep],
    next_step: CampaignStep | None,
) -> CampaignStep:
    if campaign.status == CampaignStatus.CLOSED:
        raise ReviewConflictError(ReviewMessage.CAMPAIGN_CLOSED)
    attempts = await attempt_service.latest_attempts(session, [application.id])
    if any(attempt.state != AttemptState.SUBMITTED for attempt in attempts.values()):
        raise ReviewConflictError(ReviewMessage.STEP_UNFINISHED)
    current = find_current_step(application, steps)
    # A stage never moves backwards
    if next_step is None or (current and next_step.position <= current.position):
        raise ReviewConflictError(ReviewMessage.NO_NEXT_STEP)
    return next_step


async def decide_in_bulk(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    data: BulkDecisionRequest,
) -> BulkDecisionResult:
    """Handle each person in a separate transaction. Commits after each one."""
    campaign = await campaign_service.get_campaign(session, context, campaign_id)
    ids = list(dict.fromkeys(data.ids))
    if data.action == BulkAction.MOVE_FORWARD:
        await _check_same_next_step(session, campaign, ids, data.window)

    items = []
    for application_id in ids:
        try:
            # A savepoint, because a full rollback would also unload the logged-in user
            async with session.begin_nested():
                result = await _decide(
                    session,
                    context,
                    application_id,
                    outcome=DecisionOutcome(data.action),
                    reason=data.reason,
                    version=None,
                    confirm=data.confirm,
                    window=data.window,
                    campaign_id=campaign_id,
                )
        except AppError as exc:
            item = BulkItemResult(
                application_id=application_id,
                ok=False,
                message=exc.message,
                needs_confirmation=isinstance(exc, ConfirmationNeededError),
            )
        except SQLAlchemyError as exc:
            # Only the type, because the text of the error can hold personal data
            logger.error(
                "Bulk decision failed for application %s: %s",
                application_id,
                type(exc).__name__,
            )
            item = BulkItemResult(
                application_id=application_id,
                ok=False,
                message=ReviewMessage.BULK_PROBLEM,
            )
        else:
            item = BulkItemResult(
                application_id=application_id,
                ok=True,
                message=ReviewMessage.DECIDED,
                stage=result.stage,
                version=result.version,
            )
        # Also after a problem, so no lock is kept while the others are handled
        await session.commit()
        items.append(item)
    succeeded = sum(item.ok for item in items)
    return BulkDecisionResult(
        items=items, succeeded=succeeded, failed=len(items) - succeeded
    )


async def _check_same_next_step(
    session: AsyncSession,
    campaign: Campaign,
    ids: Sequence[str],
    window: WindowInput | None,
) -> None:
    """Refuse the whole request when it cannot work, before anybody is moved."""
    if campaign.status == CampaignStatus.CLOSED:
        raise ReviewConflictError(ReviewMessage.CAMPAIGN_CLOSED)
    applications = list(
        await session.scalars(
            select(Application).where(
                Application.id.in_(ids),
                Application.campaign_id == campaign.id,
                Application.organisation_id == campaign.organisation_id,
                Application.deleted_at.is_(None),
            )
        )
    )
    # Unknown IDs get their own problem in the result
    if not applications:
        return
    steps = await campaign_service.list_campaign_steps(session, [campaign.id])
    skills = await campaign_service.list_campaign_skills(session, [campaign.id])
    overviews = await report_service.load_overviews(
        session, applications, steps, skills
    )
    # Each job has its own steps, so people of different jobs are compared by the kind.
    # People of one job must also wait for the same round
    next_steps = {
        (application.campaign_job_id, step.id if step else None): step
        for application in applications
        for step in [overviews[application.id].next_step]
    }
    kinds = {step.kind if step else None for step in next_steps.values()}
    is_mixed = len({job_id for job_id, _ in next_steps}) != len(next_steps)
    if len(kinds) != 1 or None in kinds or is_mixed:
        raise ReviewConflictError(ReviewMessage.DIFFERENT_STEPS)
    if CALL_KINDS & kinds and window is None:
        raise InvalidFieldError("body.window", ReviewMessage.WINDOW_REQUIRED)
    if CALL_KINDS & kinds and window is not None:
        # The longest first, so the message gives a length that works for everyone
        people = [
            (application, step)
            for application in applications
            if (step := overviews[application.id].next_step) is not None
        ]
        people.sort(
            key=lambda item: interview_service.get_round_minutes(*item), reverse=True
        )
        application, step = people[0]
        interview_service.check_window_length(
            application,
            step,
            starts_at=window.starts_at,
            ends_at=window.ends_at,
            field=WINDOW_END_FIELD,
        )
    # Read without a lock, so each person must be read again before the decision
    for application in applications:
        session.expunge(application)


# Ratings, notes, warnings and marks


async def add_ratings(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    ratings: list[SkillRatingInput],
) -> RatingsResult:
    campaign, application = await _lock_application(session, context, application_id)
    if not await campaign_service.is_reviewer(session, campaign.id, context.user.id):
        raise PermissionDeniedError(ReviewMessage.NOT_ASSIGNED)
    if application.withdrawn_at is not None:
        raise WithdrawnError
    rated = await session.scalar(
        select(Rating.id)
        .where(
            Rating.application_id == application.id,
            Rating.user_id == context.user.id,
            Rating.deleted_at.is_(None),
        )
        .limit(1)
    )
    if rated is not None:
        raise ReviewConflictError(ReviewMessage.ALREADY_RATED)
    if not await _has_finished(session, application.id):
        raise ReviewConflictError(ReviewMessage.NOTHING_TO_RATE)
    skills = await campaign_service.list_job_skills(
        session, application.campaign_job_id
    )
    if sorted(rating.skill_id for rating in ratings) != sorted(
        skill.id for skill in skills
    ):
        raise InvalidFieldError("body.ratings", ReviewMessage.RATE_EACH_SKILL)

    for data in ratings:
        rating = Rating(
            application_id=application.id,
            user_id=context.user.id,
            skill_id=data.skill_id,
            value=data.value,
            note=data.note,
        )
        rating.mark_created(context.user.id)
        session.add(rating)
    _record(
        session,
        context,
        application,
        AuditAction.RATED,
        after={"rated_skills": len(ratings)},
    )
    await session.commit()
    return RatingsResult(application_id=application.id, rated_skills=len(ratings))


async def add_note(
    session: AsyncSession, context: AuthContext, application_id: str, body: str
) -> NoteResult:
    # Locked, so a note cannot appear while the person's data is being removed
    _, application = await _lock_application(session, context, application_id)
    if application.withdrawn_at is not None:
        raise WithdrawnError
    note = TeamNote(
        id=generate_id(),
        application_id=application.id,
        user_id=context.user.id,
        body=body,
    )
    note.mark_created(context.user.id)
    session.add(note)
    _record(
        session,
        context,
        application,
        AuditAction.NOTE_ADDED,
        after={"note_id": note.id},
    )
    await session.commit()
    return NoteResult(
        id=note.id,
        application_id=application.id,
        author_id=context.user.id,
        author_name=context.user.name,
        body=note.body,
        created_at=note.created_at,
    )


async def delete_note(
    session: AsyncSession, context: AuthContext, note_id: str
) -> None:
    note = await session.scalar(
        select(TeamNote)
        .join(Application, Application.id == TeamNote.application_id)
        .where(
            TeamNote.id == note_id,
            TeamNote.user_id == context.user.id,
            TeamNote.deleted_at.is_(None),
            Application.organisation_id == context.organisation_id,
            Application.deleted_at.is_(None),
        )
        .with_for_update(of=TeamNote)
    )
    if note is None:
        raise NotFoundError
    # Also refuses someone who is no longer assigned
    application = await candidate_service.get_application(
        session, context, note.application_id
    )
    note.mark_deleted(context.user.id)
    _record(
        session,
        context,
        application,
        AuditAction.NOTE_DELETED,
        after={"note_id": note.id},
    )
    await session.commit()


async def review_warning(
    session: AsyncSession,
    context: AuthContext,
    warning_id: str,
    data: WarningReviewRequest,
) -> WarningReviewResult:
    if data.review == WarningReview.CONCERN and not data.note:
        raise InvalidFieldError("body.note", ReviewMessage.NOTE_REQUIRED)
    application_id = await session.scalar(
        select(Attempt.application_id)
        .join(AttemptWarning, AttemptWarning.attempt_id == Attempt.id)
        .join(Application, Application.id == Attempt.application_id)
        .where(
            AttemptWarning.id == warning_id,
            AttemptWarning.deleted_at.is_(None),
            Attempt.deleted_at.is_(None),
            Application.organisation_id == context.organisation_id,
            Application.deleted_at.is_(None),
        )
    )
    if application_id is None:
        raise NotFoundError
    # Locked, so a decision counts the open warnings correctly
    _, application = await _lock_application(session, context, application_id)
    if application.withdrawn_at is not None:
        raise WithdrawnError
    warning = await session.scalar(
        select(AttemptWarning)
        .where(AttemptWarning.id == warning_id, AttemptWarning.deleted_at.is_(None))
        .with_for_update()
    )
    if warning is None:
        raise NotFoundError

    before = {"warning_id": warning.id, "review": warning.review}
    now = datetime.now(UTC)
    warning.review = data.review
    warning.review_note = data.note or None
    warning.reviewed_by = context.user.id
    warning.reviewed_at = now
    warning.mark_updated(context.user.id)
    _record(
        session,
        context,
        application,
        AuditAction.WARNING_REVIEWED,
        before=before,
        after={"warning_id": warning.id, "review": data.review},
    )
    await session.commit()
    return WarningReviewResult(
        id=warning.id,
        application_id=application.id,
        review=data.review,
        review_note=warning.review_note,
        reviewed_by_id=context.user.id,
        reviewed_by_name=context.user.name,
        reviewed_at=now,
    )


async def change_mark(
    session: AsyncSession, context: AuthContext, mark_id: str, data: MarkChangeRequest
) -> MarkChangeResult:
    attempt_id = await session.scalar(
        select(Mark.attempt_id).where(Mark.id == mark_id, Mark.deleted_at.is_(None))
    )
    if attempt_id is None:
        raise NotFoundError
    # Checks the organisation
    _, application, attempt = await _lock_attempt(session, context, attempt_id)
    _check_undecided(application)
    mark = await session.scalar(
        select(Mark)
        .where(Mark.id == mark_id, Mark.deleted_at.is_(None))
        .with_for_update()
    )
    if mark is None:
        raise NotFoundError

    before = {"mark_id": mark.id, "score": mark.score}
    # Only the first change: later ones must not replace the first value
    if mark.changed_at is None and mark.score is not None:
        mark.first_score = mark.score
        mark.first_marked_by = mark.marked_by
    now = datetime.now(UTC)
    mark.score = data.score
    mark.marked_by = MarkedBy.PERSON
    mark.reason = data.reason
    mark.changed_by = context.user.id
    mark.changed_at = now
    mark.mark_updated(context.user.id)
    _record(
        session,
        context,
        application,
        AuditAction.MARK_CHANGED,
        before=before,
        after={"mark_id": mark.id, "score": data.score},
    )
    await session.commit()
    return MarkChangeResult(
        id=mark.id,
        application_id=application.id,
        attempt_id=attempt.id,
        score=data.score,
        marked_by=MarkedBy.PERSON,
        reason=mark.reason,
        first_score=mark.first_score,
        first_marked_by=(
            MarkedBy(mark.first_marked_by) if mark.first_marked_by else None
        ),
        changed_by_id=context.user.id,
        changed_by_name=context.user.name,
        changed_at=now,
    )


# Steps: leave out, second try, stopped sessions


async def leave_step_out(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    data: LeaveOutRequest,
) -> LeaveOutResult:
    _, application = await _lock_application(session, context, application_id)
    _check_undecided(application)
    steps = await campaign_service.list_job_steps(session, application.campaign_job_id)
    step = next((step for step in steps if step.id == data.step_id), None)
    if step is None:
        raise NotFoundError
    left_out = await _list_left_out(session, application.id)
    if step.id in left_out:
        raise ReviewConflictError(ReviewMessage.ALREADY_LEFT_OUT)
    if not any(other.id not in left_out for other in steps if other.id != step.id):
        raise ReviewConflictError(ReviewMessage.LAST_STEP)
    if await _has_finished(session, application.id, step.id):
        raise ReviewConflictError(ReviewMessage.STEP_FINISHED)

    unfinished = await _lock_latest_attempt(session, application.id, step.id)
    if unfinished is not None:
        if unfinished.state != AttemptState.NEEDS_TEAM:
            raise ReviewConflictError(ReviewMessage.STEP_RUNNING)
        await attempt_service.finish_attempt(
            session, unfinished, step, SubmittedBy.TEAM
        )
    if step.kind in CALL_KINDS:
        window = await interview_service.get_window(session, application.id)
        if (
            window is not None
            and window.step_id in (None, step.id)
            and window.new_time_request is not None
        ):
            # Answered: there is no interview to find a time for
            window.new_time_request = None
            window.mark_updated(context.user.id)

    row = StepLeftOut(
        application_id=application.id,
        step_id=step.id,
        user_id=context.user.id,
        reason=data.reason,
    )
    row.mark_created(context.user.id)
    session.add(row)
    _record(
        session,
        context,
        application,
        AuditAction.STEP_LEFT_OUT,
        after={"step_id": step.id, "kind": step.kind},
    )
    # It can be the only round that the report was waiting for
    await report_service.queue_report_when_finished(
        session, application, actor_id=context.user.id
    )
    await session.commit()
    return LeaveOutResult(application_id=application.id, step_id=step.id)


async def put_step_back(
    session: AsyncSession, context: AuthContext, application_id: str, step_id: str
) -> LeaveOutResult:
    _, application = await _lock_application(session, context, application_id)
    _check_undecided(application)
    row = (await _list_left_out(session, application.id)).get(step_id)
    if row is None:
        raise NotFoundError
    row.mark_deleted(context.user.id)
    _record(
        session,
        context,
        application,
        AuditAction.STEP_PUT_BACK,
        after={"step_id": step_id},
    )
    await report_service.queue_report_when_finished(
        session, application, actor_id=context.user.id
    )
    await session.commit()
    return LeaveOutResult(application_id=application.id, step_id=step_id)


async def offer_second_try(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    data: SecondTryRequest,
) -> SecondTryResult:
    """Let a candidate take a step again. A session that waits for the team ends first."""
    campaign, application = await _lock_application(session, context, application_id)
    _check_undecided(application)
    if campaign.status == CampaignStatus.CLOSED:
        raise ReviewConflictError(ReviewMessage.CAMPAIGN_CLOSED)
    step = await _get_step(session, application.campaign_job_id, data.step_id)
    if step.id in await _list_left_out(session, application.id):
        raise ReviewConflictError(ReviewMessage.LEFT_OUT)
    latest = await _lock_latest_attempt(session, application.id, step.id)
    if latest is None or latest.state not in (
        AttemptState.SUBMITTED,
        AttemptState.NEEDS_TEAM,
    ):
        raise ReviewConflictError(ReviewMessage.STEP_NOT_FINISHED)
    open_offer = await session.scalar(
        select(SecondTry.id).where(
            SecondTry.application_id == application.id,
            SecondTry.step_id == step.id,
            SecondTry.used_at.is_(None),
            SecondTry.deleted_at.is_(None),
        )
    )
    if open_offer is not None:
        raise ReviewConflictError(ReviewMessage.SECOND_TRY_OPEN)

    values = None
    if step.kind in CALL_KINDS:
        values = await _set_window(session, context, application, step, data.window)
    ended_attempt_id = None
    if latest.state == AttemptState.NEEDS_TEAM:
        await attempt_service.finish_attempt(session, latest, step, SubmittedBy.TEAM)
        ended_attempt_id = latest.id
    second_try = SecondTry(
        id=generate_id(),
        application_id=application.id,
        step_id=step.id,
        offered_by=context.user.id,
    )
    second_try.mark_created(context.user.id)
    session.add(second_try)
    _record(
        session,
        context,
        application,
        AuditAction.SECOND_TRY_OFFERED,
        after={
            "step_id": step.id,
            "kind": step.kind,
            "ended_attempt_id": ended_attempt_id,
        },
    )
    await session.flush()
    await message_service.queue_message(
        session,
        application=application,
        template=MessageTemplate.SECOND_TRY,
        dedupe_key=f"second_try:{second_try.id}",
        values=values,
        actor_id=context.user.id,
    )
    await session.commit()
    return SecondTryResult(
        id=second_try.id, application_id=application.id, step_id=step.id
    )


async def continue_attempt(
    session: AsyncSession, context: AuthContext, attempt_id: str
) -> AttemptResult:
    """Open a stopped session again. Allowed in every campaign status."""
    _, application, attempt = await _lock_attempt(session, context, attempt_id)
    _check_undecided(application)
    if attempt.state != AttemptState.NEEDS_TEAM:
        raise ReviewConflictError(ReviewMessage.NOT_STOPPED)

    now = datetime.now(UTC)
    # The clock stays paused until the candidate is back, because they first have to
    # read the email. `attempts.service.note_contact` then corrects the deadline
    remaining = attempt.deadline_at - (attempt.dropped_at or attempt.last_seen_at)
    waits_until = now + RETURN_LIMIT_AFTER_CONTINUE
    attempt.deadline_at = waits_until + max(remaining, MIN_TIME_AFTER_CONTINUE)
    attempt.state = AttemptState.OPEN
    attempt.dropped_at = None
    attempt.last_seen_at = waits_until
    attempt.mark_updated(context.user.id)
    _record(
        session,
        context,
        application,
        AuditAction.ATTEMPT_CONTINUED,
        after={"attempt_id": attempt.id},
    )
    await session.flush()
    await message_service.queue_message(
        session,
        application=application,
        template=MessageTemplate.NEW_LINK,
        # With the time, because a session can stop and continue more than once
        dedupe_key=f"continue:{attempt.id}:{now.isoformat()}",
        body=ReviewMessage.CONTINUE_EMAIL,
        actor_id=context.user.id,
    )
    await session.commit()
    return _attempt_result(attempt)


async def end_attempt(
    session: AsyncSession, context: AuthContext, attempt_id: str
) -> AttemptResult:
    """Finish a stopped session, so the answers given count."""
    _, application, attempt = await _lock_attempt(session, context, attempt_id)
    _check_undecided(application)
    if attempt.state != AttemptState.NEEDS_TEAM:
        raise ReviewConflictError(ReviewMessage.NOT_STOPPED)
    if application.campaign_job_id is None:
        raise NotFoundError
    step = await _get_step(session, application.campaign_job_id, attempt.step_id)
    await attempt_service.finish_attempt(session, attempt, step, SubmittedBy.TEAM)
    _record(
        session,
        context,
        application,
        AuditAction.ATTEMPT_ENDED,
        after={"attempt_id": attempt.id},
    )
    await session.commit()
    return _attempt_result(attempt)


def _attempt_result(attempt: Attempt) -> AttemptResult:
    return AttemptResult(
        id=attempt.id,
        application_id=attempt.application_id,
        step_id=attempt.step_id,
        state=AttemptState(attempt.state),
        deadline_at=attempt_service.get_deadline(
            attempt, StepKind.INTERVIEW, datetime.now(UTC)
        ),
    )
