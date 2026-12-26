import logging
from collections.abc import Collection, Mapping, Sequence
from datetime import UTC, datetime

from fastapi import UploadFile
from sqlalchemy import ColumnElement, and_, case, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.audit import service as audit_service
from src.auth.service import AuthContext
from src.background_jobs import constants as job_constants
from src.background_jobs import schemas as job_schemas
from src.background_jobs import service as job_service
from src.campaigns import constants as campaign_constants
from src.campaigns import service as campaign_service
from src.campaigns import utils as campaign_utils
from src.campaigns.constants import CALL_KINDS
from src.campaigns.models import Campaign, CampaignReviewer, CampaignStep
from src.candidates.constants import (
    APPLICATION_SUBJECT,
    FINAL_STAGES,
    MATCH_RESUME_JOB,
    MAX_RESUME_SIZE,
    RECHECK_BATCH_SIZE,
    AuditAction,
    CandidateMessage,
    CandidateSource,
    CandidateType,
    MatchResult,
    MatchStatus,
    ResumeFileStatus,
    RowStatus,
    RuleResult,
    Stage,
)
from src.candidates.exceptions import (
    CandidatesNotOpenError,
    ResumeNotFoundError,
    ResumeNotSupportedError,
    ResumeTooLargeError,
    RulesAlreadyMetError,
    UploadChangedError,
)
from src.candidates.models import Application, Candidate, Resume
from src.candidates.schemas import (
    ApplicantDetails,
    ResumeFileRead,
    ResumeMatchItem,
    ResumeRead,
    ResumeUploadResult,
    RuleOverrideRead,
    RuleReason,
    UploadCheck,
    UploadRequest,
    UploadResult,
    UploadRow,
    UploadRowRead,
)
from src.candidates.utils import (
    CheckedRow,
    SkillToMatch,
    check_rows,
    check_rules,
    clean_line,
    email_from_filename,
    normalise_email,
)
from src.exceptions import AppError, NotFoundError
from src.files import constants as file_constants
from src.files import schemas as file_schemas
from src.files import utils as file_utils
from src.files.models import FileAsset
from src.interviews import constants as interview_constants
from src.interviews.models import InterviewWindow
from src.jobs import service as campaign_job_service
from src.messages import constants as message_constants
from src.models import generate_id
from src.organisations.models import OrganisationSettings
from src.storage import client as storage_client
from src.storage import constants as storage_constants
from src.storage.exceptions import StorageError

logger = logging.getLogger(__name__)

DEFAULT_TIMEZONE = "Asia/Kolkata"
CANDIDATE_ACTOR = "candidate"

# Lookups that other modules use


async def get_application(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    *,
    for_update: bool = False,
) -> Application:
    """Find an application this person can open. Anything else gives the same 404.

    Without `candidates.read`, only candidates of assigned campaigns are found.
    """
    query = select(Application).where(
        Application.id == application_id,
        Application.organisation_id == context.organisation_id,
        Application.deleted_at.is_(None),
    )
    if "candidates.read" not in context.permissions:
        query = query.where(
            exists().where(
                CampaignReviewer.campaign_id == Application.campaign_id,
                CampaignReviewer.user_id == context.user.id,
                CampaignReviewer.deleted_at.is_(None),
            )
        )
    if for_update:
        query = query.with_for_update()
    application = await session.scalar(query)
    if application is None:
        raise NotFoundError
    return application


# Adding people


async def _get_timezone(session: AsyncSession, organisation_id: str) -> str:
    timezone = await session.scalar(
        select(OrganisationSettings.timezone).where(
            OrganisationSettings.organisation_id == organisation_id,
            OrganisationSettings.deleted_at.is_(None),
        )
    )
    return timezone or DEFAULT_TIMEZONE


async def _get_first_step(
    session: AsyncSession, campaign: Campaign, campaign_job_id: str
) -> CampaignStep | None:
    """The round a new person starts in. The only move that no person chooses."""
    if campaign.first_step_access == campaign_constants.FirstStepAccess.APPROVAL:
        return None
    steps = await campaign_service.list_job_steps(session, campaign_job_id)
    return steps[0] if steps else None


async def _ensure_candidates(
    session: AsyncSession,
    organisation_id: str,
    names: Mapping[str, str],
    actor_id: str | None,
    *,
    sources: Mapping[str, CandidateSource],
    candidate_type: CandidateType = CandidateType.CAMPAIGN,
) -> dict[str, str]:
    """Return the candidate ID for each email, and add the people who are new.

    `names` and `sources` have emails in small letters as keys. Someone who exists
    already keeps their name, email, type and source. `candidate_type` is for the new.
    """
    await session.execute(
        insert(Candidate)
        .values(
            [
                {
                    "id": generate_id(),
                    "organisation_id": organisation_id,
                    "email": email,
                    "name": name,
                    "type": candidate_type,
                    "source": sources[email],
                    "created_by": actor_id,
                    "updated_by": actor_id,
                }
                # Always in the same order, so two uploads never wait for each other
                for email, name in sorted(names.items())
            ]
        )
        # Also when another request adds the same person at this moment
        .on_conflict_do_nothing()
    )
    rows = await session.execute(
        select(Candidate.email, Candidate.id).where(
            Candidate.organisation_id == organisation_id,
            func.lower(Candidate.email).in_(list(names)),
            Candidate.deleted_at.is_(None),
        )
    )
    return {email: candidate_id for email, candidate_id in rows}


def _in_progress() -> ColumnElement[bool]:
    """Not selected, rejected or withdrawn. Matches `uq_application_active_candidate`."""
    return and_(
        Application.withdrawn_at.is_(None), Application.stage.not_in(FINAL_STAGES)
    )


async def _find_blocking_application(
    session: AsyncSession, organisation_id: str, candidate_id: str, campaign_id: str
) -> Application | None:
    """The application that stops this person from applying here, or None.

    Their application in this campaign comes first, whatever its stage. Otherwise the
    one they have in progress anywhere in the organisation.
    """
    in_this_campaign = Application.campaign_id == campaign_id
    return await session.scalar(
        select(Application)
        .where(
            Application.organisation_id == organisation_id,
            Application.candidate_id == candidate_id,
            Application.deleted_at.is_(None),
            or_(in_this_campaign, _in_progress()),
        )
        .order_by(case((in_this_campaign, 0), else_=1))
        .limit(1)
    )


async def add_application(
    session: AsyncSession,
    *,
    campaign: Campaign,
    job_id: str | None,
    email: str,
    details: ApplicantDetails,
    source: CandidateSource,
    data_notice_accepted: bool,
    actor_id: str | None,
) -> tuple[Application, bool]:
    """Add one person for one job, or return `(existing, False)`. Does not commit.

    A person applies for one job in a campaign, and has one application in progress
    in the organisation. `existing` is the application that stops them: the one in
    this campaign, or the one in progress elsewhere, which can be `NORMAL`. Callers
    must not show its details to the person applying.
    Check that the campaign accepts applications before calling this.
    """
    # Waits for a change of the campaign or its rules that is being saved. Both are read
    # again, because the caller may have loaded them before that change
    await session.refresh(campaign, with_for_update={"read": True, "key_share": True})
    if campaign.status != campaign_constants.CampaignStatus.PUBLISHED:
        # `paused` or `closed`, the same `state` as on the public apply page
        raise CandidatesNotOpenError(data={"state": campaign.status})
    linked = await campaign_job_service.choose_job(session, campaign.id, job_id)
    rule = await campaign_service.get_rule(session, campaign.id)
    if rule is not None:
        await session.refresh(rule)
    email = normalise_email(email)
    candidates = await _ensure_candidates(
        session,
        campaign.organisation_id,
        {email: details.name},
        actor_id,
        sources={email: source},
    )
    candidate_id = candidates[email]
    existing = await _find_blocking_application(
        session, campaign.organisation_id, candidate_id, campaign.id
    )
    if existing is not None:
        return existing, False

    [application] = await _build_applications(
        session,
        campaign,
        linked,
        [(candidate_id, details, source)],
        data_notice_accepted=data_notice_accepted,
        actor_id=actor_id,
    )
    try:
        async with session.begin_nested():
            await _save_applications(session, campaign, [application], actor_id)
    except IntegrityError:
        # The same person was added twice at the same moment, here or elsewhere
        existing = await _find_blocking_application(
            session, campaign.organisation_id, candidate_id, campaign.id
        )
        if existing is None:
            raise
        return existing, False
    return application, True


async def _build_applications(
    session: AsyncSession,
    campaign: Campaign,
    linked: campaign_job_service.LinkedJob,
    people: Sequence[tuple[str, ApplicantDetails, CandidateSource]],
    *,
    data_notice_accepted: bool,
    actor_id: str | None,
) -> list[Application]:
    rule = await campaign_service.get_rule(session, campaign.id)
    first_step = await _get_first_step(session, campaign, linked.link.id)
    accepted_at = datetime.now(UTC) if data_notice_accepted else None
    applications = []
    for candidate_id, details, source in people:
        result, reasons = check_rules(
            rule,
            degree=details.degree,
            graduation_year=details.graduation_year,
            marks_percent=details.marks_percent,
            experience_years=details.experience_years,
            location=details.location,
        )
        application = Application(
            id=generate_id(),
            organisation_id=campaign.organisation_id,
            type=CandidateType.CAMPAIGN,
            job_id=linked.job.id,
            campaign_job_id=linked.link.id,
            campaign_id=campaign.id,
            candidate_id=candidate_id,
            **details.model_dump(),
            stage=Stage(first_step.kind) if first_step else Stage.APPLIED,
            current_step_id=first_step.id if first_step else None,
            source=source,
            rule_result=result,
            rule_reasons=reasons,
            data_notice_accepted_at=accepted_at,
        )
        application.mark_created(actor_id)
        applications.append(application)
    return applications


async def _save_applications(
    session: AsyncSession,
    campaign: Campaign,
    applications: Sequence[Application],
    actor_id: str | None,
) -> None:
    """Add the applications, and the interview time of those who can start with it.

    The first one locks the setup of its job, so everyone is measured the same way.
    """
    await campaign_job_service.lock_setup(
        session, {item.campaign_job_id for item in applications if item.campaign_job_id}
    )
    session.add_all(applications)
    # Before the windows, which link to them
    await session.flush()
    waiting = [item for item in applications if item.stage in CALL_KINDS]
    if not waiting:
        return
    timezone = await _get_timezone(session, campaign.organisation_id)
    starts_at = datetime.now(UTC)
    for application in waiting:
        window = InterviewWindow(
            application_id=application.id,
            step_id=application.current_step_id,
            starts_at=starts_at,
            ends_at=starts_at + interview_constants.OPEN_INTERVIEW_WINDOW,
            time_zone=timezone,
        )
        window.mark_created(actor_id)
        session.add(window)
    await session.flush()


# Rules


async def recheck_rules(session: AsyncSession, campaign: Campaign) -> None:
    """Check everyone again after the rules changed. Does not commit.

    Accepting someone anyway stays saved, and no stage changes. Lock the campaign
    before calling this, so nobody is added with the old rules in the meantime.
    """
    rule = await campaign_service.get_rule(session, campaign.id)
    last_id = ""
    while True:
        rows = (
            await session.execute(
                select(
                    Application.id,
                    Application.degree,
                    Application.graduation_year,
                    Application.marks_percent,
                    Application.experience_years,
                    Application.location,
                    Application.rule_result,
                    Application.rule_reasons,
                )
                .where(
                    Application.campaign_id == campaign.id,
                    Application.id > last_id,
                    Application.deleted_at.is_(None),
                    # Their details are gone, so there is nothing to check
                    Application.withdrawn_at.is_(None),
                )
                .order_by(Application.id)
                .limit(RECHECK_BATCH_SIZE)
            )
        ).all()
        changes = []
        for row in rows:
            result, reasons = check_rules(
                rule,
                degree=row.degree,
                graduation_year=row.graduation_year,
                marks_percent=row.marks_percent,
                experience_years=row.experience_years,
                location=row.location,
            )
            if (result, reasons) != (row.rule_result, row.rule_reasons):
                changes.append(
                    {
                        "id": row.id,
                        "rule_result": result,
                        "rule_reasons": reasons,
                        "updated_by": None,
                    }
                )
        if changes:
            await session.execute(update(Application), changes)
        if len(rows) < RECHECK_BATCH_SIZE:
            return
        last_id = rows[-1].id


async def accept_anyway(
    session: AsyncSession, context: AuthContext, application_id: str, reason: str
) -> RuleOverrideRead:
    application = await get_application(
        session, context, application_id, for_update=True
    )
    if application.withdrawn_at is not None:
        raise NotFoundError
    if application.rule_result == RuleResult.MET:
        raise RulesAlreadyMetError
    application.rule_override_reason = reason
    application.rule_override_by = context.user.id
    application.mark_updated(context.user.id)
    audit_service.record_event(
        session,
        action=AuditAction.RULE_ACCEPTED,
        entity_type=APPLICATION_SUBJECT,
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"rule_result": application.rule_result},
    )
    await session.commit()
    return RuleOverrideRead(
        application_id=application.id,
        rule_result=RuleResult(application.rule_result),
        rule_reasons=[
            RuleReason.model_validate(item) for item in application.rule_reasons
        ],
        rule_override_reason=reason,
        rule_override_by=context.user.id,
        rule_override_by_name=context.user.name,
    )


# Upload a list


async def _list_existing_emails(
    session: AsyncSession, campaign: Campaign, emails: Collection[str]
) -> set[str]:
    """Emails of people already in this campaign, or in progress anywhere else."""
    rows = await session.scalars(
        select(func.lower(Candidate.email))
        .join(Application, Application.candidate_id == Candidate.id)
        .where(
            Application.organisation_id == campaign.organisation_id,
            Application.deleted_at.is_(None),
            or_(Application.campaign_id == campaign.id, _in_progress()),
            Candidate.deleted_at.is_(None),
            func.lower(Candidate.email).in_(emails),
        )
    )
    return set(rows)


async def _check_upload(
    session: AsyncSession, campaign: Campaign, rows: Sequence[UploadRow]
) -> list[CheckedRow]:
    emails = {normalise_email(row.email) for row in rows} - {""}
    existing = await _list_existing_emails(session, campaign, emails)
    return check_rows(rows, existing)


def _row_read(checked: CheckedRow) -> UploadRowRead:
    return UploadRowRead(
        row=checked.row,
        name=checked.name,
        email=checked.email,
        status=RowStatus.PROBLEM if checked.problems else RowStatus.READY,
        problems=checked.problems,
    )


async def check_upload(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    data: UploadRequest,
) -> UploadCheck:
    campaign = await campaign_service.get_campaign(session, context, campaign_id)
    if campaign.is_direct:
        raise CandidatesNotOpenError(CandidateMessage.ADD_WITHOUT_CAMPAIGN)
    # Only checks that the job belongs to the campaign
    await campaign_job_service.choose_job(session, campaign.id, data.job_id)
    checked_rows = await _check_upload(session, campaign, data.rows)
    ready = sum(not row.problems for row in checked_rows)
    return UploadCheck(
        rows=[_row_read(row) for row in checked_rows],
        ready=ready,
        with_problems=len(checked_rows) - ready,
    )


async def lock_open_campaign(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> Campaign:
    """Lock a campaign that HR can add people to now.

    The lock makes a second click wait. It then finds everyone added already.
    """
    campaign = await campaign_service.get_campaign(
        session, context, campaign_id, for_update=True
    )
    if campaign.is_direct:
        raise CandidatesNotOpenError(CandidateMessage.ADD_WITHOUT_CAMPAIGN)
    if campaign.status != campaign_constants.CampaignStatus.PUBLISHED:
        raise CandidatesNotOpenError
    timezone = await _get_timezone(session, campaign.organisation_id)
    today = campaign_utils.today_in(timezone)
    if campaign_utils.accepts_applications(campaign, today) == "closed":
        raise CandidatesNotOpenError(CandidateMessage.CLOSING_DATE_PASSED)
    return campaign


async def confirm_upload(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    data: UploadRequest,
) -> UploadResult:
    """Add the good rows. People, messages and history are saved together."""
    # Here and not above, because messages builds on this module
    from src.messages import service as message_service

    campaign = await lock_open_campaign(session, context, campaign_id)
    actor_id = context.user.id
    linked = await campaign_job_service.choose_job(session, campaign.id, data.job_id)
    checked_rows = await _check_upload(session, campaign, data.rows)
    good = {
        row.email: (row.details, row.source)
        for row in checked_rows
        if row.details is not None
    }
    if good:
        candidates = await _ensure_candidates(
            session,
            campaign.organisation_id,
            {email: details.name for email, (details, _) in good.items()},
            actor_id,
            sources={email: source for email, (_, source) in good.items()},
        )
        applications = await _build_applications(
            session,
            campaign,
            linked,
            [
                (candidates[email], details, source)
                for email, (details, source) in good.items()
            ],
            data_notice_accepted=False,
            actor_id=actor_id,
        )
        try:
            await _save_applications(session, campaign, applications, actor_id)
        except IntegrityError as exc:
            # The campaign is locked, so someone in the list was added elsewhere at
            # this moment. Nothing is saved, and checking again shows who
            raise UploadChangedError from exc
        template = message_constants.MessageTemplate.ADDED_BY_COMPANY
        for application in applications:
            await message_service.queue_message(
                session,
                application=application,
                template=template,
                dedupe_key=f"{template}:{application.id}",
                actor_id=actor_id,
            )
        audit_service.record_event(
            session,
            action=AuditAction.CANDIDATES_ADDED,
            entity_type="campaign",
            entity_id=campaign.id,
            organisation_id=campaign.organisation_id,
            actor_id=actor_id,
            actor_label=context.user.name,
            after={"count": len(applications), "job_id": linked.job.id},
        )
    await session.commit()
    skipped = [_row_read(row) for row in checked_rows if row.problems]
    return UploadResult(added=len(good), skipped=len(skipped), skipped_rows=skipped)


# Resumes


async def attach_resume(
    session: AsyncSession,
    application: Application,
    *,
    filename: str,
    content: bytes,
    actor_id: str | None,
    actor_label: str = CANDIDATE_ACTOR,
) -> Resume:
    """Save the resume of an application, and start its match. COMMITS.

    Changes that the caller has not committed are saved first, so no transaction is
    open during the upload. If the upload fails, those changes stay saved.
    """
    if len(content) > MAX_RESUME_SIZE:
        raise ResumeTooLargeError
    extension = file_utils.detect_extension(filename, content)
    if extension is None:
        raise ResumeNotSupportedError

    organisation_id = application.organisation_id
    file_id = generate_id()
    kind = file_constants.FileKind.RESUME
    file = FileAsset(
        id=file_id,
        organisation_id=organisation_id,
        kind=kind,
        # Only IDs, because a file name can hold a candidate's name
        storage_key=f"organisations/{organisation_id}/{kind}/{file_id}{extension}",
        filename=file_utils.clean_filename(filename, extension),
        mime_type=file_constants.MIME_TYPES[extension],
        size=len(content),
    )
    file.mark_created(actor_id)

    await session.commit()
    await storage_client.upload(file.storage_key, content, file.mime_type)
    try:
        resume, old_key = await _save_resume(session, application.id, file, actor_id)
        audit_service.record_event(
            session,
            action=AuditAction.RESUME_ADDED,
            entity_type=APPLICATION_SUBJECT,
            entity_id=application.id,
            organisation_id=organisation_id,
            actor_id=actor_id,
            actor_label=actor_label,
            after={"file_id": file.id, "replaced": old_key is not None},
        )
        await _add_match_job(session, application, actor_id)
    except Exception:
        await _remove_stored(file.storage_key)
        raise
    # Outside the try: if only the commit's answer is lost, the record may be saved
    await session.commit()
    if old_key is not None:
        await _remove_stored(old_key)
    return resume


async def _save_resume(
    session: AsyncSession, application_id: str, file: FileAsset, actor_id: str | None
) -> tuple[Resume, str | None]:
    """Save the file and link it. Returns the storage key of the file it replaces."""
    # Two uploads for one person wait for each other. A deletion request may have been
    # completed during the upload
    found = await session.scalar(
        select(Application.id)
        .where(
            Application.id == application_id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
        )
        .with_for_update()
    )
    if found is None:
        raise NotFoundError
    # Deleted ones too, because an application can only ever have one row
    resume = await session.scalar(
        select(Resume).where(Resume.application_id == application_id)
    )
    session.add(file)
    # Before the resume, which links to it
    await session.flush()

    if resume is None:
        resume = Resume(id=generate_id(), application_id=application_id)
        resume.mark_created(actor_id)
        old_file = None
    else:
        old_file = await session.scalar(
            select(FileAsset).where(
                FileAsset.id == resume.file_id, FileAsset.deleted_at.is_(None)
            )
        )
        resume.deleted_at = resume.deleted_by = None
        resume.mark_updated(actor_id)
    resume.file_id = file.id
    resume.text_content = ""
    _reset_match(resume)
    session.add(resume)
    if old_file is not None:
        old_file.mark_deleted(actor_id)
    await session.flush()
    return resume, old_file.storage_key if old_file is not None else None


def _reset_match(resume: Resume) -> None:
    resume.match_status = MatchStatus.WAITING
    resume.match_score = None
    resume.match_items = []
    resume.is_simulated = False


async def _add_match_job(
    session: AsyncSession, application: Application, actor_id: str | None
) -> job_schemas.JobQueued:
    job = await job_service.add_job(
        session,
        kind=MATCH_RESUME_JOB,
        subject_type=APPLICATION_SUBJECT,
        subject_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=actor_id,
    )
    return job_schemas.JobQueued(
        job_id=job.id, status=job_constants.JobStatus(job.status)
    )


async def _remove_stored(storage_key: str) -> None:
    """Remove a stored file that no record uses, so no personal data is left behind."""
    try:
        await storage_client.delete(storage_key)
    except StorageError:
        logger.warning("A stored file has no record: %s", storage_key)


async def upload_resumes(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    files: Sequence[UploadFile],
    *,
    job_id: str | None,
) -> ResumeUploadResult:
    """Save each file for the person whose email is its name.

    A file that fails is reported, and the others are still saved.
    """
    campaign = await campaign_service.get_campaign(session, context, campaign_id)
    # Read now, because a rollback for one file would unload them
    campaign_id = campaign.id
    actor_id, actor_label = context.user.id, context.user.name

    emails = [email_from_filename(file.filename or "") for file in files]
    query = (
        select(func.lower(Candidate.email), Application.id)
        .join(Application, Application.candidate_id == Candidate.id)
        .where(
            Application.campaign_id == campaign_id,
            Application.deleted_at.is_(None),
            Application.withdrawn_at.is_(None),
            Candidate.deleted_at.is_(None),
            func.lower(Candidate.email).in_({email for email in emails if email}),
        )
    )
    if job_id is not None:
        query = query.where(Application.job_id == job_id)
    application_ids: dict[str, list[str]] = {}
    for email, application_id in await session.execute(query):
        application_ids.setdefault(email, []).append(application_id)

    results: list[ResumeFileRead] = []
    done: set[str] = set()
    for file, email in zip(files, emails, strict=True):
        found = application_ids.get(email, []) if email else []
        application_id = found[0] if len(found) == 1 else None
        status, reason = ResumeFileStatus.REFUSED, ""
        if email is None:
            reason = CandidateMessage.RESUME_NOT_SUPPORTED
        elif len(found) > 1:
            reason = CandidateMessage.RESUME_CHOOSE_JOB
        elif application_id is None:
            status = ResumeFileStatus.NO_MATCH
            reason = CandidateMessage.RESUME_NO_MATCH
        elif application_id in done:
            reason = CandidateMessage.RESUME_REPEATED
        else:
            try:
                application = await session.get_one(Application, application_id)
                await attach_resume(
                    session,
                    application,
                    filename=file.filename or "",
                    # One byte more than the limit is enough to see it is too large
                    content=await file.read(MAX_RESUME_SIZE + 1),
                    actor_id=actor_id,
                    actor_label=actor_label,
                )
                status = ResumeFileStatus.SAVED
                done.add(application_id)
            except AppError as exc:
                await session.rollback()
                reason = exc.message
            except Exception as exc:
                await session.rollback()
                logger.error("A resume was not saved: %s", type(exc).__name__)
                reason = CandidateMessage.RESUME_NOT_SAVED
        results.append(
            ResumeFileRead(
                filename=clean_line(file.filename or ""),
                status=status,
                reason=reason,
                application_id=application_id,
            )
        )
    saved = len(done)
    return ResumeUploadResult(files=results, saved=saved, not_saved=len(files) - saved)


async def _get_resume(
    session: AsyncSession, application: Application
) -> tuple[Resume, FileAsset]:
    row = (
        await session.execute(
            select(Resume, FileAsset)
            .join(FileAsset, FileAsset.id == Resume.file_id)
            .where(
                Resume.application_id == application.id,
                Resume.deleted_at.is_(None),
                FileAsset.organisation_id == application.organisation_id,
                FileAsset.deleted_at.is_(None),
            )
        )
    ).one_or_none()
    if row is None or application.withdrawn_at is not None:
        raise ResumeNotFoundError
    return row[0], row[1]


async def _list_skills_to_match(
    session: AsyncSession, application: Application
) -> list[SkillToMatch]:
    """The campaign's skills for its job, or the job's own without a campaign."""
    if application.campaign_job_id is None:
        return await campaign_job_service.list_skills_to_match(
            session, application.organisation_id, application.job_id
        )
    return [
        SkillToMatch(id=skill.id, name=skill.name, weight=skill.weight)
        for skill in await campaign_service.list_job_skills(
            session, application.campaign_job_id
        )
    ]


async def read_resume(
    session: AsyncSession, context: AuthContext, application_id: str
) -> ResumeRead:
    application = await get_application(session, context, application_id)
    resume, file = await _get_resume(session, application)
    skills = await _list_skills_to_match(session, application)
    saved = {item["skill_id"]: item for item in resume.match_items}
    is_ready = resume.match_status == MatchStatus.READY
    return ResumeRead(
        application_id=application.id,
        filename=file.filename,
        size=file.size,
        uploaded_at=file.created_at,
        match_status=MatchStatus(resume.match_status),
        match_score=resume.match_score,
        items=[
            ResumeMatchItem(
                skill_id=skill.id,
                skill_name=skill.name,
                result=MatchResult(saved[skill.id]["result"]),
                quote=saved[skill.id]["quote"],
            )
            for skill in skills
            if skill.id in saved
        ],
        skills_changed=is_ready and {skill.id for skill in skills} != saved.keys(),
        is_simulated=resume.is_simulated,
    )


async def create_resume_link(
    session: AsyncSession, context: AuthContext, application_id: str
) -> file_schemas.FileLink:
    application = await get_application(session, context, application_id)
    _, file = await _get_resume(session, application)
    # Ends the transaction, so none is open during the call to the storage
    await session.commit()
    expires_at = datetime.now(UTC) + storage_constants.LINK_LIFETIME
    url = await storage_client.create_link(
        file.storage_key, filename=file.filename, mime_type=file.mime_type
    )
    audit_service.record_event(
        session,
        action=AuditAction.RESUME_OPENED,
        entity_type=APPLICATION_SUBJECT,
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"file_id": file.id},
    )
    await session.commit()
    return file_schemas.FileLink(url=url, expires_at=expires_at)


async def start_resume_match(
    session: AsyncSession, context: AuthContext, application_id: str
) -> job_schemas.JobQueued:
    application = await get_application(
        session, context, application_id, for_update=True
    )
    resume, _ = await _get_resume(session, application)
    _reset_match(resume)
    resume.mark_updated(context.user.id)
    queued = await _add_match_job(session, application, context.user.id)
    audit_service.record_event(
        session,
        action=AuditAction.RESUME_MATCH_STARTED,
        entity_type=APPLICATION_SUBJECT,
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"job_id": queued.job_id},
    )
    await session.commit()
    return queued
