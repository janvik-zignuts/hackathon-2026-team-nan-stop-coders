"""People added for a job without a campaign: by HR, from resumes or from a list.

Only adding one person can send an email, when HR asks for it. Everyone else gets the
first one when HR moves them forward.

Resumes can also be read here for a campaign. Those people are ordinary candidates of
that campaign, added like the ones of its list.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import UploadFile
from sqlalchemy import ColumnElement, and_, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from src.attempts.models import Attempt
from src.audit import service as audit_service
from src.auth.models import AppUser
from src.auth.service import AuthContext
from src.background_jobs import constants as background_job_constants
from src.background_jobs import service as background_job_service
from src.campaigns import service as campaign_service
from src.campaigns.constants import CampaignStatus
from src.campaigns.models import Campaign, CampaignJob
from src.candidates import constants as candidate_constants
from src.candidates import service as candidate_service
from src.candidates.models import Application, Candidate, Resume
from src.candidates.schemas import ApplicantDetails, is_phone
from src.direct_candidates.constants import (
    APPLICATION_SUBJECT,
    EMAIL_PATTERN,
    MAX_RESUME_SIZE,
    READ_RESUME_JOB,
    READING_SUBJECT,
    AuditAction,
    DirectMessage,
    ExperienceBand,
    FoundVia,
    ImportProblem,
    ListSort,
    NoticePeriod,
    PreviewKind,
    ReadingStatus,
    ResumeItemStatus,
)
from src.direct_candidates.exceptions import (
    AlreadyInProgressError,
    AlreadyTookPartError,
    DirectCandidateNotFoundError,
    EmailTakenError,
    JobClosedError,
    JobLockedError,
    JobNotOpenError,
    NotDirectError,
    PersonRepeatedError,
    ReadingNotFoundError,
    ReadingNotReadyError,
    ReadingUsedError,
    ResumeNotSupportedError,
    ResumeTooLargeError,
)
from src.direct_candidates.models import ApplicationProfile, ResumeReading
from src.direct_candidates.schemas import (
    BulkCreate,
    BulkItemResult,
    BulkResult,
    CampaignResumeItem,
    CampaignResumeResult,
    CampaignResumesCreate,
    CampaignResumesResult,
    CandidateAdded,
    CandidateCreate,
    CandidateFields,
    CandidateListItem,
    CandidateRead,
    CandidateUpdate,
    HiringSetup,
    ImportCheck,
    ImportRequest,
    ImportResult,
    ImportRow,
    ImportRowRead,
    PersonRef,
    ReadFields,
    ReadingList,
    ReadingPreview,
    ReadingQueued,
    ReadingRead,
    SkillItem,
)
from src.direct_candidates.utils import (
    band_from_years,
    job_key,
    read_experience,
    read_notice,
    read_skill_list,
)
from src.exceptions import AppError, NotFoundError
from src.files import constants as file_constants
from src.files import utils as file_utils
from src.files.models import FileAsset
from src.jobs import service as job_service
from src.jobs.constants import JobStatus
from src.jobs.models import Job
from src.messages import service as message_service
from src.messages.constants import MessageTemplate
from src.models import generate_id
from src.organisations import service as organisation_service
from src.pagination import PaginationParams
from src.reviews.exceptions import InvalidFieldError
from src.storage import client as storage_client
from src.storage import constants as storage_constants
from src.storage.exceptions import StorageError
from src.voice_interviews.models import InterviewInvitation

logger = logging.getLogger(__name__)

Stage = candidate_constants.Stage
CandidateSource = candidate_constants.CandidateSource
CandidateType = candidate_constants.CandidateType

# Where the person came from, for the application's `source`
FOUND_VIA_SOURCES = {
    FoundVia.REFERRAL: CandidateSource.REFERRAL,
    FoundVia.JOB_SITE: CandidateSource.JOB_PORTAL,
}


def _in_progress():
    return and_(
        Application.withdrawn_at.is_(None),
        Application.stage.not_in(candidate_constants.FINAL_STAGES),
    )


def _has_own_voice_interview() -> ColumnElement[bool]:
    """An old voice interview from the job's skills, outside any campaign."""
    return or_(
        exists().where(
            Attempt.application_id == Application.id, Attempt.deleted_at.is_(None)
        ),
        exists().where(
            InterviewInvitation.application_id == Application.id,
            InterviewInvitation.revoked_at.is_(None),
            InterviewInvitation.deleted_at.is_(None),
        ),
    )


def _waits() -> ColumnElement[bool]:
    """Added without a campaign, and not yet in the process of the job."""
    return and_(
        Application.type == CandidateType.NORMAL,
        Application.campaign_id.is_(None),
        Application.deleted_at.is_(None),
        _in_progress(),
        ~_has_own_voice_interview(),
    )


# The setup of a job, for people who are added to it directly


async def _check_took_part(
    session: AsyncSession,
    campaign_id: str,
    candidate_id: str,
    other_than: str | None = None,
) -> None:
    query = select(Application.id).where(
        Application.campaign_id == campaign_id,
        Application.candidate_id == candidate_id,
        Application.deleted_at.is_(None),
    )
    if other_than is not None:
        query = query.where(Application.id != other_than)
    application_id = await session.scalar(query.limit(1))
    if application_id is not None:
        raise AlreadyTookPartError(application_id)


async def count_waiting(session: AsyncSession, job: Job) -> int:
    """People added to the job who join when its setup is finalised."""
    waiting = await session.scalar(
        select(func.count())
        .select_from(Application)
        .where(
            Application.job_id == job.id,
            Application.organisation_id == job.organisation_id,
            _waits(),
        )
    )
    return waiting or 0


async def _read_setup(session: AsyncSession, job: Job) -> HiringSetup:
    found = await job_service.find_setup(session, job)
    link, campaign = found or (None, None)
    return HiringSetup(
        job_id=job.id,
        campaign_id=campaign.id if campaign else None,
        status=CampaignStatus(campaign.status) if campaign else None,
        is_ready=campaign is not None
        and campaign.status in job_service.READY_STATUSES
        and job.status != JobStatus.CLOSED,
        is_locked=link is not None and link.scoring_locked_at is not None,
        waiting_count=await count_waiting(session, job),
    )


async def read_setup(
    session: AsyncSession, context: AuthContext, job_id: str
) -> HiringSetup:
    return await _read_setup(
        session, await job_service.load_job(session, context.organisation_id, job_id)
    )


async def open_setup(
    session: AsyncSession, context: AuthContext, job_id: str
) -> Campaign:
    """Return the setup of the job, and make an empty one when there is none."""
    # The lock makes a second click wait. It then finds the first one's setup
    job = await job_service.load_job(
        session, context.organisation_id, job_id, lock=True
    )
    found = await job_service.find_setup(session, job)
    if found is not None:
        return found[1]
    if job.status == JobStatus.CLOSED:
        raise JobClosedError
    campaign = await campaign_service.create_direct_setup(session, context, job)
    await session.commit()
    return campaign


async def lock_direct_job(
    session: AsyncSession, context: AuthContext, campaign_id: str
) -> None:
    """Lock the job of a hiring setup, so nobody is added to it. Else do nothing."""
    await session.execute(
        select(Job.id)
        .join(CampaignJob, CampaignJob.job_id == Job.id)
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            Campaign.id == campaign_id,
            Campaign.organisation_id == context.organisation_id,
            job_service.is_setup(),
        )
        .with_for_update(of=Job)
    )


async def attach_waiting(
    session: AsyncSession, context: AuthContext, linked: job_service.LinkedJob
) -> None:
    """Everyone who waits for the setup joins it at `applied`. Does not commit.

    Nobody gets a message. The caller finalised the setup and holds the job's lock.
    """
    link, actor_id = linked.link, context.user.id
    applications = list(
        await session.scalars(
            select(Application)
            .where(
                Application.job_id == link.job_id,
                Application.organisation_id == link.organisation_id,
                _waits(),
            )
            .order_by(Application.id)
            .with_for_update()
        )
    )
    if not applications:
        return
    for application in applications:
        application.campaign_id = link.campaign_id
        application.campaign_job_id = link.id
        application.mark_updated(actor_id)
    await job_service.lock_setup(session, [link.id])
    # Changed by the statement above, and read again for the answer
    await session.refresh(link)
    await _restart_match(session, applications, actor_id)
    _audit_added(
        session,
        context,
        linked.job,
        AuditAction.SETUP_JOINED,
        [application.id for application in applications],
    )


# Reading a resume


async def _remove_stored(storage_key: str) -> None:
    try:
        await storage_client.delete(storage_key)
    except StorageError:
        logger.warning("A stored file has no record: %s", storage_key)


async def start_reading(
    session: AsyncSession, context: AuthContext, file: UploadFile
) -> ReadingQueued:
    """Save the file and start reading it. The person is not added yet."""
    # One byte more than the limit is enough to see it is too large
    content = await file.read(MAX_RESUME_SIZE + 1)
    if len(content) > MAX_RESUME_SIZE:
        raise ResumeTooLargeError
    filename = file.filename or ""
    extension = file_utils.detect_extension(filename, content)
    if extension is None:
        raise ResumeNotSupportedError

    organisation_id, actor_id = context.organisation_id, context.user.id
    file_id = generate_id()
    kind = file_constants.FileKind.RESUME
    asset = FileAsset(
        id=file_id,
        organisation_id=organisation_id,
        kind=kind,
        # Only IDs, because a file name can hold a candidate's name
        storage_key=f"organisations/{organisation_id}/{kind}/{file_id}{extension}",
        filename=file_utils.clean_filename(filename, extension),
        mime_type=file_constants.MIME_TYPES[extension],
        size=len(content),
    )
    asset.mark_created(actor_id)
    # No transaction stays open during the upload
    await session.commit()
    await storage_client.upload(asset.storage_key, content, asset.mime_type)
    try:
        session.add(asset)
        await session.flush()
        reading = ResumeReading(
            id=generate_id(), organisation_id=organisation_id, file_id=asset.id
        )
        reading.mark_created(actor_id)
        session.add(reading)
        await session.flush()
        job = await background_job_service.add_job(
            session,
            kind=READ_RESUME_JOB,
            subject_type=READING_SUBJECT,
            subject_id=reading.id,
            organisation_id=organisation_id,
            actor_id=actor_id,
        )
        audit_service.record_event(
            session,
            action=AuditAction.RESUME_READ_STARTED,
            entity_type=READING_SUBJECT,
            entity_id=reading.id,
            organisation_id=organisation_id,
            actor_id=actor_id,
            actor_label=context.user.name,
            after={"file_id": asset.id},
        )
    except Exception:
        await session.rollback()
        await _remove_stored(asset.storage_key)
        raise
    await session.commit()
    return ReadingQueued(
        reading_id=reading.id,
        job_id=job.id,
        status=background_job_constants.JobStatus(job.status),
    )


def _readings_query(organisation_id: str):
    return (
        select(ResumeReading, FileAsset)
        .join(FileAsset, FileAsset.id == ResumeReading.file_id)
        .where(
            ResumeReading.organisation_id == organisation_id,
            ResumeReading.deleted_at.is_(None),
            FileAsset.organisation_id == organisation_id,
            FileAsset.deleted_at.is_(None),
        )
    )


def _reading_read(reading: ResumeReading, filename: str) -> ReadingRead:
    status = ReadingStatus(reading.status)
    fields = None
    if status == ReadingStatus.READY:
        values = reading.fields
        years = values.get("experience_years")
        phone = values.get("phone") or ""
        fields = ReadFields(
            name=values.get("name", ""),
            email=values.get("email", ""),
            # A number that cannot be saved is left for HR to fill
            phone=phone if is_phone(phone) else "",
            city=values.get("city", ""),
            experience_years=years,
            experience_band=band_from_years(years),
            current_role=values.get("current_role", ""),
            current_company=values.get("current_company", ""),
            linkedin_url=values.get("linkedin_url", ""),
            portfolio_url=values.get("portfolio_url", ""),
            skills=values.get("skills", []),
            # Not in resumes that were read before these existed
            degree=values.get("degree", ""),
            graduation_year=values.get("graduation_year"),
            marks_percent=values.get("marks_percent"),
        )
    return ReadingRead(
        reading_id=reading.id,
        filename=filename,
        status=status,
        fields=fields,
        is_simulated=reading.is_simulated,
        used=reading.application_id is not None,
    )


async def _get_reading_row(
    session: AsyncSession, organisation_id: str, reading_id: str
) -> tuple[ResumeReading, FileAsset]:
    row = (
        await session.execute(
            _readings_query(organisation_id).where(ResumeReading.id == reading_id)
        )
    ).one_or_none()
    if row is None:
        raise ReadingNotFoundError
    return row[0], row[1]


async def get_reading(
    session: AsyncSession, context: AuthContext, reading_id: str
) -> ReadingRead:
    reading, file = await _get_reading_row(session, context.organisation_id, reading_id)
    return _reading_read(reading, file.filename)


async def list_readings(
    session: AsyncSession, context: AuthContext, reading_ids: Sequence[str]
) -> ReadingList:
    """Several readings at once, for a screen with many resumes."""
    wanted = list(dict.fromkeys(reading_ids))
    rows = await session.execute(
        _readings_query(context.organisation_id).where(ResumeReading.id.in_(wanted))
    )
    found = {
        reading.id: _reading_read(reading, file.filename) for reading, file in rows
    }
    return ReadingList(items=[found[key] for key in wanted if key in found])


async def preview_reading(
    session: AsyncSession, context: AuthContext, reading_id: str
) -> ReadingPreview:
    """A PDF opens in the browser. A DOCX cannot, so its text is shown instead."""
    reading, file = await _get_reading_row(session, context.organisation_id, reading_id)
    is_pdf = (
        file.mime_type == file_constants.MIME_TYPES[file_constants.FileExtension.PDF]
    )
    # Read now: the commit below unloads them
    file_id, filename, storage_key = file.id, file.filename, file.storage_key
    text = reading.text_content
    url = expires_at = None
    if is_pdf:
        # Ends the transaction, so none is open during the call to the storage
        await session.commit()
        expires_at = datetime.now(UTC) + storage_constants.LINK_LIFETIME
        url = await storage_client.create_pdf_preview_link(
            storage_key, filename=filename
        )
    audit_service.record_event(
        session,
        action=AuditAction.RESUME_PREVIEWED,
        entity_type=READING_SUBJECT,
        entity_id=reading_id,
        organisation_id=context.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        after={"file_id": file_id},
    )
    await session.commit()
    if is_pdf:
        kind = PreviewKind.PDF
    elif text:
        kind = PreviewKind.TEXT
    else:
        kind = PreviewKind.NONE
    return ReadingPreview(
        reading_id=reading_id,
        filename=filename,
        kind=kind,
        url=url,
        expires_at=expires_at,
        text=text if kind == PreviewKind.TEXT else "",
    )


# Adding people


@dataclass
class NewPerson:
    """One person to add, from the form or from a line of a list."""

    name: str
    email: str
    source: CandidateSource
    phone: str = ""
    city: str = ""
    experience_band: ExperienceBand | None = None
    experience_years: Decimal | None = None
    current_role: str = ""
    current_company: str = ""
    notice_period: NoticePeriod | None = None
    found_via: FoundVia | None = None
    linkedin_url: str = ""
    portfolio_url: str = ""
    skills: list[dict[str, Any]] = field(default_factory=list)
    team_note: str = ""
    consent: bool = False
    reading_id: str | None = None

    @classmethod
    def from_form(cls, data: CandidateFields) -> "NewPerson":
        return cls(
            name=data.name,
            email=data.email,
            source=FOUND_VIA_SOURCES.get(data.found_via, CandidateSource.HR_MANUAL)
            if data.found_via
            else CandidateSource.HR_MANUAL,
            phone=data.phone,
            city=data.city,
            experience_band=data.experience_band,
            current_role=data.current_role,
            current_company=data.current_company,
            notice_period=data.notice_period,
            found_via=data.found_via,
            linkedin_url=data.linkedin_url,
            portfolio_url=data.portfolio_url,
            skills=[skill.model_dump() for skill in data.skills],
            team_note=data.team_note,
            consent=data.consent,
            reading_id=data.resume_reading_id,
        )


async def _load_open_job(
    session: AsyncSession, organisation_id: str, job_id: str, field_name: str
) -> Job:
    """An active job of the organisation. It cannot be closed meanwhile."""
    job = await session.scalar(
        select(Job)
        .where(
            Job.id == job_id,
            Job.organisation_id == organisation_id,
            Job.deleted_at.is_(None),
        )
        .with_for_update(read=True, key_share=True)
        # The status is read again, also when the job was loaded before
        .execution_options(populate_existing=True)
    )
    if job is None:
        raise JobNotOpenError(field_name, DirectMessage.JOB_NOT_FOUND)
    if job.status != JobStatus.ACTIVE:
        raise JobNotOpenError(field_name, DirectMessage.JOB_CLOSED)
    return job


async def _find_active(
    session: AsyncSession,
    organisation_id: str,
    candidate_id: str,
    *,
    other_than: str | None = None,
) -> tuple[str, str] | None:
    """`(application_id, job_title)` of the person's application in progress."""
    query = (
        select(Application.id, Job.title)
        .join(Job, Job.id == Application.job_id)
        .where(
            Application.organisation_id == organisation_id,
            Application.candidate_id == candidate_id,
            Application.deleted_at.is_(None),
            _in_progress(),
        )
        .limit(1)
    )
    if other_than is not None:
        query = query.where(Application.id != other_than)
    row = (await session.execute(query)).one_or_none()
    return None if row is None else (row[0], row[1])


async def _take_reading(
    session: AsyncSession, organisation_id: str, reading_id: str
) -> ResumeReading:
    reading = await session.scalar(
        select(ResumeReading)
        .where(
            ResumeReading.id == reading_id,
            ResumeReading.organisation_id == organisation_id,
            ResumeReading.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if reading is None:
        raise ReadingNotFoundError
    if reading.application_id is not None:
        raise ReadingUsedError
    if reading.status == ReadingStatus.WAITING:
        raise ReadingNotReadyError
    return reading


async def _add_person(
    session: AsyncSession, context: AuthContext, job: Job, person: NewPerson
) -> Application:
    """Add one person for the job. Does not commit; call it inside a savepoint."""
    organisation_id, actor_id = job.organisation_id, context.user.id
    reading = None
    if person.reading_id is not None:
        reading = await _take_reading(session, organisation_id, person.reading_id)
        if person.experience_years is None:
            years = reading.fields.get("experience_years")
            # Kept only when HR left the band that the resume gave
            if years is not None and band_from_years(years) == person.experience_band:
                person.experience_years = Decimal(str(years)).quantize(Decimal("0.1"))

    candidates = await candidate_service._ensure_candidates(
        session,
        organisation_id,
        {person.email: person.name},
        actor_id,
        sources={person.email: person.source},
        candidate_type=CandidateType.NORMAL,
    )
    candidate_id = candidates[person.email]
    active = await _find_active(session, organisation_id, candidate_id)
    if active is not None:
        raise AlreadyInProgressError(active[1], active[0])
    setup = await job_service.find_ready_setup(session, job)
    if setup is not None:
        await _check_took_part(session, setup.campaign_id, candidate_id)
        await job_service.lock_setup(session, [setup.id])

    application = Application(
        id=generate_id(),
        organisation_id=organisation_id,
        type=CandidateType.NORMAL,
        job_id=job.id,
        campaign_job_id=setup.id if setup else None,
        campaign_id=setup.campaign_id if setup else None,
        candidate_id=candidate_id,
        name=person.name,
        phone=person.phone,
        experience_years=person.experience_years,
        location=person.city,
        stage=Stage.APPLIED,
        source=person.source,
        # A job without a campaign has no rules to meet
        rule_result=candidate_constants.RuleResult.MET,
        rule_reasons=[],
    )
    application.mark_created(actor_id)
    try:
        # Its own savepoint, so the session can still look up why it failed
        async with session.begin_nested():
            session.add(application)
            await session.flush()
    except IntegrityError:
        # Added elsewhere at this very moment
        active = await _find_active(session, organisation_id, candidate_id)
        if active is not None:
            raise AlreadyInProgressError(active[1], active[0]) from None
        if setup is not None:
            await _check_took_part(session, setup.campaign_id, candidate_id)
        raise

    profile = ApplicationProfile(
        organisation_id=organisation_id,
        application_id=application.id,
        current_job_title=person.current_role,
        current_company=person.current_company,
        experience_band=person.experience_band,
        notice_period=person.notice_period,
        found_via=person.found_via,
        linkedin_url=person.linkedin_url,
        portfolio_url=person.portfolio_url,
        skills=person.skills,
        team_note=person.team_note,
        consent_confirmed_at=datetime.now(UTC) if person.consent else None,
        consent_confirmed_by=actor_id if person.consent else None,
    )
    profile.mark_created(actor_id)
    session.add(profile)

    if reading is not None:
        resume = Resume(
            id=generate_id(),
            application_id=application.id,
            file_id=reading.file_id,
            text_content=reading.text_content,
            match_status=candidate_constants.MatchStatus.WAITING,
            match_items=[],
        )
        resume.mark_created(actor_id)
        session.add(resume)
        reading.application_id = application.id
        reading.mark_updated(actor_id)
        await session.flush()
        await background_job_service.add_job(
            session,
            kind=candidate_constants.MATCH_RESUME_JOB,
            subject_type=candidate_constants.APPLICATION_SUBJECT,
            subject_id=application.id,
            organisation_id=organisation_id,
            actor_id=actor_id,
        )
    await session.flush()
    return application


def _audit_added(
    session: AsyncSession,
    context: AuthContext,
    job: Job,
    action: AuditAction,
    application_ids: Sequence[str],
) -> None:
    audit_service.record_event(
        session,
        action=action,
        entity_type=Job.__tablename__,
        entity_id=job.id,
        organisation_id=job.organisation_id,
        actor_id=context.user.id,
        actor_label=context.user.name,
        # IDs only: no personal data in the history
        after={"count": len(application_ids), "application_ids": list(application_ids)},
    )


async def add_candidate(
    session: AsyncSession, context: AuthContext, data: CandidateCreate
) -> CandidateAdded:
    """Add one person, and in the same transaction the email that HR asked for."""
    job = await _load_open_job(
        session, context.organisation_id, data.job_id, "body.job_id"
    )
    application = await _add_person(session, context, job, NewPerson.from_form(data))
    _audit_added(session, context, job, AuditAction.ADDED, [application.id])
    email_queued = False
    if data.send_email:
        message = await message_service.queue_message(
            session,
            application=application,
            template=MessageTemplate.ADDED_DIRECT,
            dedupe_key=f"added_direct:{application.id}",
            actor_id=context.user.id,
        )
        email_queued = message is not None
    await session.commit()
    candidate = await get_candidate(session, context, application.id)
    return CandidateAdded(**candidate.model_dump(), email_queued=email_queued)


async def add_bulk(
    session: AsyncSession, context: AuthContext, data: BulkCreate
) -> BulkResult:
    """Add each person who can be added. The others are reported, not added."""
    job = await _load_open_job(
        session, context.organisation_id, data.job_id, "body.job_id"
    )
    results: list[BulkItemResult] = []
    added: list[str] = []
    for index, item in enumerate(data.items):
        try:
            async with session.begin_nested():
                application = await _add_person(
                    session, context, job, NewPerson.from_form(item)
                )
            added.append(application.id)
            results.append(
                BulkItemResult(
                    index=index, added=True, application_id=application.id, problem=""
                )
            )
        except AppError as exc:
            results.append(
                BulkItemResult(
                    index=index, added=False, application_id=None, problem=exc.message
                )
            )
    if added:
        _audit_added(session, context, job, AuditAction.ADDED, added)
    await session.commit()
    return BulkResult(
        items=results, added=len(added), skipped=len(data.items) - len(added)
    )


# Adding people to a campaign from their resumes


async def _use_reading(
    session: AsyncSession,
    context: AuthContext,
    application: Application,
    reading: ResumeReading,
) -> str | None:
    """Make the file of a reading the resume of someone in a campaign.

    Does not commit. Returns the storage key of the file it replaces.
    """
    actor_id = context.user.id
    # Two uploads for one person wait for each other
    await session.execute(
        select(Application.id).where(Application.id == application.id).with_for_update()
    )
    # A person has one reading, so the earlier one goes, with the details it holds
    earlier = await session.scalars(
        select(ResumeReading).where(
            ResumeReading.application_id == application.id,
            ResumeReading.deleted_at.is_(None),
        )
    )
    for old_reading in earlier.all():
        old_reading.text_content = ""
        old_reading.fields = {}
        old_reading.mark_deleted(actor_id)
    await session.flush()
    reading.application_id = application.id
    reading.mark_updated(actor_id)

    # Deleted ones too, because an application can only ever have one row
    resume = await session.scalar(
        select(Resume)
        .where(Resume.application_id == application.id)
        .execution_options(populate_existing=True)
    )
    old_file = None
    if resume is None:
        resume = Resume(id=generate_id(), application_id=application.id)
        resume.mark_created(actor_id)
        session.add(resume)
    else:
        old_file = await session.scalar(
            select(FileAsset).where(
                FileAsset.id == resume.file_id, FileAsset.deleted_at.is_(None)
            )
        )
        resume.deleted_at = resume.deleted_by = None
        resume.mark_updated(actor_id)
    resume.file_id = reading.file_id
    resume.text_content = reading.text_content
    candidate_service._reset_match(resume)
    if old_file is not None:
        old_file.mark_deleted(actor_id)
    audit_service.record_event(
        session,
        action=candidate_constants.AuditAction.RESUME_ADDED,
        entity_type=APPLICATION_SUBJECT,
        entity_id=application.id,
        organisation_id=application.organisation_id,
        actor_id=actor_id,
        actor_label=context.user.name,
        after={"file_id": reading.file_id, "replaced": old_file is not None},
    )
    await session.flush()
    await candidate_service._add_match_job(session, application, actor_id)
    return old_file.storage_key if old_file is not None else None


async def _add_campaign_resume(
    session: AsyncSession,
    context: AuthContext,
    campaign: Campaign,
    job_id: str,
    index: int,
    item: CampaignResumeItem,
    done: set[str],
) -> tuple[CampaignResumeResult, str | None]:
    """The result, and the storage key of a replaced file. Call it in a savepoint."""
    reading = await _take_reading(session, campaign.organisation_id, item.reading_id)
    application, is_new = await candidate_service.add_application(
        session,
        campaign=campaign,
        job_id=job_id,
        email=item.email,
        details=ApplicantDetails.model_validate(
            item.model_dump(include=set(ApplicantDetails.model_fields))
        ),
        source=CandidateSource.HR_MANUAL,
        # The person accepts it on their own page, before the first round
        data_notice_accepted=False,
        actor_id=context.user.id,
    )
    if not is_new:
        if application.campaign_id != campaign.id:
            title = await session.scalar(
                select(Job.title).where(Job.id == application.job_id)
            )
            raise AlreadyInProgressError(title or "", application.id)
        if application.id in done:
            raise PersonRepeatedError
        if not item.attach_to_existing:
            has_resume = await session.scalar(
                select(
                    exists().where(
                        Resume.application_id == application.id,
                        Resume.deleted_at.is_(None),
                    )
                )
            )
            return CampaignResumeResult(
                index=index,
                status=ResumeItemStatus.ALREADY_IN_CAMPAIGN,
                application_id=application.id,
                has_resume=bool(has_resume),
                problem=DirectMessage.ALREADY_IN_CAMPAIGN,
            ), None

    old_key = await _use_reading(session, context, application, reading)
    if is_new:
        # Sent after the commit, so the resume is there before the person has the link
        template = MessageTemplate.ADDED_BY_COMPANY
        await message_service.queue_message(
            session,
            application=application,
            template=template,
            dedupe_key=f"{template}:{application.id}",
            actor_id=context.user.id,
        )
    return CampaignResumeResult(
        index=index,
        status=ResumeItemStatus.ADDED if is_new else ResumeItemStatus.ATTACHED,
        application_id=application.id,
        has_resume=True,
        problem="",
    ), old_key


async def add_campaign_resumes(
    session: AsyncSession,
    context: AuthContext,
    campaign_id: str,
    data: CampaignResumesCreate,
) -> CampaignResumesResult:
    """Add the person of each resume to the campaign. The others are reported."""
    campaign = await candidate_service.lock_open_campaign(session, context, campaign_id)
    # Read now, because a refused item unloads what it changed
    campaign_id, organisation_id = campaign.id, campaign.organisation_id
    linked = await job_service.choose_job(session, campaign_id, data.job_id)
    job_id = linked.job.id

    results: list[CampaignResumeResult] = []
    old_keys: list[str] = []
    done: set[str] = set()
    # Always in the same order, so two requests never wait for each other
    for index, item in sorted(enumerate(data.items), key=lambda pair: pair[1].email):
        try:
            async with session.begin_nested():
                result, old_key = await _add_campaign_resume(
                    session, context, campaign, job_id, index, item, done
                )
        except AppError as exc:
            result = CampaignResumeResult(
                index=index,
                status=ResumeItemStatus.REFUSED,
                application_id=exc.data.get("application_id"),
                has_resume=False,
                problem=exc.message,
            )
        else:
            if old_key is not None:
                old_keys.append(old_key)
            if result.application_id and not result.problem:
                done.add(result.application_id)
        results.append(result)
    results.sort(key=lambda result: result.index)

    added = sum(result.status == ResumeItemStatus.ADDED for result in results)
    attached = sum(result.status == ResumeItemStatus.ATTACHED for result in results)
    if added:
        audit_service.record_event(
            session,
            action=candidate_constants.AuditAction.CANDIDATES_ADDED,
            entity_type=Campaign.__tablename__,
            entity_id=campaign_id,
            organisation_id=organisation_id,
            actor_id=context.user.id,
            actor_label=context.user.name,
            after={"count": added, "job_id": job_id},
        )
    await session.commit()
    # Only now, because the records no longer use these files
    for old_key in old_keys:
        await _remove_stored(old_key)
    return CampaignResumesResult(
        items=results,
        added=added,
        attached=attached,
        not_added=len(results) - added - attached,
    )


# Importing a list


@dataclass
class _CheckedRow:
    read: ImportRowRead
    person: NewPerson | None
    job: Job | None


async def _jobs_by_title(session: AsyncSession, organisation_id: str) -> dict[str, Job]:
    """Jobs by title. Of two with one title, the newest active one is used."""
    rows = await session.scalars(
        select(Job)
        .where(Job.organisation_id == organisation_id, Job.deleted_at.is_(None))
        .order_by(
            (Job.status == JobStatus.ACTIVE).desc(), Job.created_at.desc(), Job.id
        )
    )
    found: dict[str, Job] = {}
    for job in rows:
        found.setdefault(job_key(job.title), job)
    return found


async def _emails_in_progress(
    session: AsyncSession, organisation_id: str, emails: set[str]
) -> set[str]:
    if not emails:
        return set()
    rows = await session.scalars(
        select(func.lower(Candidate.email))
        .join(Application, Application.candidate_id == Candidate.id)
        .where(
            Candidate.organisation_id == organisation_id,
            Candidate.deleted_at.is_(None),
            func.lower(Candidate.email).in_(emails),
            Application.organisation_id == organisation_id,
            Application.deleted_at.is_(None),
            _in_progress(),
        )
    )
    return set(rows)


async def _find_took_part(
    session: AsyncSession, organisation_id: str, emails: set[str]
) -> set[tuple[str, str]]:
    """`(email, job_id)` of people who finished the process that a job has now."""
    if not emails:
        return set()
    rows = await session.execute(
        select(func.lower(Candidate.email), CampaignJob.job_id)
        .join(Application, Application.candidate_id == Candidate.id)
        .join(CampaignJob, CampaignJob.id == Application.campaign_job_id)
        .join(Campaign, Campaign.id == CampaignJob.campaign_id)
        .where(
            Candidate.organisation_id == organisation_id,
            Candidate.deleted_at.is_(None),
            func.lower(Candidate.email).in_(emails),
            Application.deleted_at.is_(None),
            job_service.is_setup(),
        )
    )
    return {(email, job_id) for email, job_id in rows}


def _check_row(number: int, raw: ImportRow, jobs: dict[str, Job]) -> _CheckedRow:
    problems: list[str] = []
    email = raw.email.strip().lower()
    if not raw.name:
        problems.append(ImportProblem.NAME_MISSING)
    elif len(raw.name) > candidate_constants.NAME_MAX_LENGTH:
        problems.append(ImportProblem.could_not_read("name"))
    if not email:
        problems.append(ImportProblem.EMAIL_MISSING)
    elif (
        not EMAIL_PATTERN.fullmatch(email)
        or len(email) > candidate_constants.EMAIL_MAX_LENGTH
    ):
        problems.append(ImportProblem.EMAIL_NOT_COMPLETE)
    if raw.phone and not is_phone(raw.phone):
        problems.append(ImportProblem.PHONE_NOT_CORRECT)
    job = jobs.get(job_key(raw.job)) if raw.job else None
    if not raw.job:
        problems.append(ImportProblem.JOB_MISSING)
    elif job is None:
        problems.append(ImportProblem.JOB_NOT_FOUND)
    elif job.status != JobStatus.ACTIVE:
        problems.append(ImportProblem.JOB_CLOSED)
    band, years, experience_ok = read_experience(raw.experience)
    if not experience_ok:
        problems.append(ImportProblem.could_not_read("experience"))
    notice, notice_ok = read_notice(raw.can_start_in)
    if not notice_ok:
        problems.append(ImportProblem.could_not_read("can start in"))
    for value, limit, column in (
        (raw.city, candidate_constants.DETAIL_MAX_LENGTH, "city"),
        (raw.current_role, 200, "current role"),
        (raw.current_company, 200, "current company"),
    ):
        if len(value) > limit:
            problems.append(ImportProblem.could_not_read(column))

    person = None
    if not problems:
        person = NewPerson(
            name=raw.name,
            email=email,
            source=CandidateSource.CSV_IMPORT,
            phone=raw.phone,
            city=raw.city,
            experience_band=band,
            experience_years=years,
            current_role=raw.current_role,
            current_company=raw.current_company,
            notice_period=notice,
            skills=[
                SkillItem(name=name, from_resume=False).model_dump()
                for name in read_skill_list(raw.skills)
            ],
        )
    return _CheckedRow(
        read=ImportRowRead(
            row=number,
            name=raw.name,
            email=email,
            job=raw.job,
            job_id=job.id if job is not None else None,
            ready=not problems,
            problems=problems,
        ),
        person=person,
        job=job,
    )


async def _check_import(
    session: AsyncSession, organisation_id: str, data: ImportRequest
) -> list[_CheckedRow]:
    jobs = await _jobs_by_title(session, organisation_id)
    checked = [
        _check_row(number, raw, jobs) for number, raw in enumerate(data.rows, start=1)
    ]
    emails = {row.read.email for row in checked if row.read.email}
    in_progress = await _emails_in_progress(session, organisation_id, emails)
    took_part = await _find_took_part(session, organisation_id, emails)
    first_rows: set[str] = set()
    for row in checked:
        email = row.read.email
        if not email:
            continue
        if email in in_progress:
            row.read.problems.append(ImportProblem.ALREADY_ADDED)
        elif row.job is not None and (email, row.job.id) in took_part:
            row.read.problems.append(ImportProblem.TOOK_PART)
        elif email in first_rows:
            row.read.problems.append(ImportProblem.SAME_EMAIL)
        first_rows.add(email)
        if row.read.problems:
            row.read.ready = False
            row.person = None
    return checked


async def check_import(
    session: AsyncSession, context: AuthContext, data: ImportRequest
) -> ImportCheck:
    checked = await _check_import(session, context.organisation_id, data)
    ready = sum(row.read.ready for row in checked)
    return ImportCheck(
        rows=[row.read for row in checked],
        ready=ready,
        with_problems=len(checked) - ready,
    )


async def confirm_import(
    session: AsyncSession, context: AuthContext, data: ImportRequest
) -> ImportResult:
    """Add the ready rows. Nobody gets a message."""
    checked = await _check_import(session, context.organisation_id, data)
    added: dict[str, list[str]] = {}
    jobs: dict[str, Job] = {}
    skipped: list[ImportRowRead] = []
    for row in checked:
        if row.person is None or row.job is None:
            skipped.append(row.read)
            continue
        try:
            async with session.begin_nested():
                job = await _load_open_job(
                    session, context.organisation_id, row.job.id, "body.rows"
                )
                application = await _add_person(session, context, job, row.person)
            jobs[job.id] = job
            added.setdefault(job.id, []).append(application.id)
        except AppError as exc:
            row.read.ready = False
            row.read.problems.append(
                ImportProblem.ALREADY_ADDED
                if isinstance(exc, AlreadyInProgressError)
                else ImportProblem.TOOK_PART
                if isinstance(exc, AlreadyTookPartError)
                else exc.message
            )
            skipped.append(row.read)
    for job_id, application_ids in added.items():
        _audit_added(
            session, context, jobs[job_id], AuditAction.IMPORTED, application_ids
        )
    await session.commit()
    count = sum(len(ids) for ids in added.values())
    return ImportResult(added=count, skipped=len(skipped), skipped_rows=skipped)


# Reading


def _closed(application: Application) -> bool:
    return (
        application.withdrawn_at is not None
        or application.stage in candidate_constants.FINAL_STAGES
    )


async def list_candidates(
    session: AsyncSession,
    context: AuthContext,
    *,
    page: PaginationParams,
    search: str | None,
    job_id: str | None,
    campaign_id: str | None,
    candidate_type: CandidateType | None,
    stage: Stage | None,
    include_closed: bool,
    sort: ListSort,
) -> tuple[list[CandidateListItem], int]:
    """Everyone of the organisation: added directly and through campaigns."""
    query = (
        select(
            Application,
            Candidate.email,
            Job.title,
            Campaign.name,
            Resume.match_score,
            _waits().label("waits"),
        )
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(Job, Job.id == Application.job_id)
        .outerjoin(
            Campaign,
            and_(Campaign.id == Application.campaign_id, Campaign.deleted_at.is_(None)),
        )
        .outerjoin(
            Resume,
            and_(Resume.application_id == Application.id, Resume.deleted_at.is_(None)),
        )
        .where(
            Application.organisation_id == context.organisation_id,
            Application.deleted_at.is_(None),
            Candidate.deleted_at.is_(None),
            # A campaign that was deleted takes its people out of the list
            or_(Application.campaign_id.is_(None), Campaign.id.is_not(None)),
        )
    )
    if not include_closed:
        query = query.where(_in_progress())
    if search:
        query = query.where(
            or_(
                Application.name.icontains(search, autoescape=True),
                Candidate.email.icontains(search, autoescape=True),
            )
        )
    if job_id is not None:
        query = query.where(Application.job_id == job_id)
    if campaign_id is not None:
        query = query.where(Application.campaign_id == campaign_id)
    if candidate_type is not None:
        query = query.where(Application.type == candidate_type)
    if stage is not None:
        query = query.where(Application.stage == stage)
    if sort == ListSort.NAME:
        query = query.order_by(func.lower(Application.name), Application.id)
    else:
        query = query.order_by(Application.created_at.desc(), Application.id)
    rows, total = await organisation_service.fetch_page(session, query, page)
    return [
        _list_item(application, email, job_title, campaign_name, score, waits=waits)
        for application, email, job_title, campaign_name, score, waits in rows
    ], total


def _list_item(
    application: Application,
    email: str,
    job_title: str,
    campaign_name: str | None,
    score: int | None,
    *,
    waits: bool,
) -> CandidateListItem:
    return CandidateListItem(
        application_id=application.id,
        candidate_id=application.candidate_id,
        name=application.name,
        email=email,
        type=CandidateType(application.type),
        source=CandidateSource(application.source),
        job=PersonRef(id=application.job_id, name=job_title),
        campaign=PersonRef(id=application.campaign_id, name=campaign_name or "")
        if application.campaign_id and application.type == CandidateType.CAMPAIGN
        else None,
        has_interview=application.campaign_id is not None,
        setup_campaign_id=application.campaign_id
        if application.type == CandidateType.NORMAL
        else None,
        can_move_forward=application.campaign_id is not None
        and not _closed(application),
        waits_for_setup=waits,
        stage=Stage(application.stage),
        on_hold=application.on_hold,
        is_closed=_closed(application),
        match_score=score,
        created_at=application.created_at,
    )


async def _has_started(session: AsyncSession, application_id: str) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    Attempt.application_id == application_id,
                    Attempt.deleted_at.is_(None),
                )
            )
        )
    )


async def _has_template_interview(
    session: AsyncSession, application: Application
) -> bool:
    """An older interview, which belongs to the job it was prepared for."""
    if application.campaign_job_id is None:
        return False
    return bool(
        await session.scalar(
            select(
                exists().where(
                    CampaignJob.id == application.campaign_job_id,
                    or_(
                        CampaignJob.source_template_id.is_not(None),
                        CampaignJob.source_template_code.is_not(None),
                    ),
                )
            )
        )
    )


async def _has_own_interview(session: AsyncSession, application_id: str) -> bool:
    return bool(
        await session.scalar(
            select(Application.id).where(
                Application.id == application_id, _has_own_voice_interview()
            )
        )
    )


async def _can_change_job(session: AsyncSession, application: Application) -> bool:
    return (
        application.type == CandidateType.NORMAL
        and application.stage == Stage.APPLIED
        and not _closed(application)
        and not await _has_started(session, application.id)
        and not await _has_template_interview(session, application)
    )


async def get_candidate(
    session: AsyncSession, context: AuthContext, application_id: str
) -> CandidateRead:
    try:
        application = await candidate_service.get_application(
            session, context, application_id
        )
    except NotFoundError as exc:
        raise DirectCandidateNotFoundError from exc
    adder = aliased(AppUser)
    row = (
        await session.execute(
            select(
                Candidate.email,
                Job.title,
                Campaign.name,
                Resume,
                ApplicationProfile,
                adder,
                _waits(),
            )
            .select_from(Application)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .join(Job, Job.id == Application.job_id)
            .outerjoin(Campaign, Campaign.id == Application.campaign_id)
            .outerjoin(
                Resume,
                and_(
                    Resume.application_id == Application.id, Resume.deleted_at.is_(None)
                ),
            )
            .outerjoin(
                ApplicationProfile,
                and_(
                    ApplicationProfile.application_id == Application.id,
                    ApplicationProfile.deleted_at.is_(None),
                ),
            )
            .outerjoin(adder, adder.id == Application.created_by)
            .where(Application.id == application.id)
        )
    ).one()
    email, job_title, campaign_name, resume, profile, added_by, waits = row
    item = _list_item(
        application,
        email,
        job_title,
        campaign_name,
        resume.match_score if resume is not None else None,
        waits=waits,
    )
    years = application.experience_years
    return CandidateRead(
        **item.model_dump(),
        phone=application.phone,
        city=application.location,
        experience_years=float(years) if years is not None else None,
        experience_band=(
            ExperienceBand(profile.experience_band)
            if profile is not None and profile.experience_band
            else band_from_years(years)
        ),
        current_role=profile.current_job_title if profile else "",
        current_company=profile.current_company if profile else "",
        notice_period=NoticePeriod(profile.notice_period)
        if profile and profile.notice_period
        else None,
        found_via=FoundVia(profile.found_via)
        if profile and profile.found_via
        else None,
        linkedin_url=profile.linkedin_url if profile else "",
        portfolio_url=profile.portfolio_url if profile else "",
        skills=[SkillItem.model_validate(skill) for skill in profile.skills]
        if profile
        else [],
        team_note=profile.team_note if profile else "",
        consent_confirmed_at=profile.consent_confirmed_at if profile else None,
        has_resume=resume is not None,
        match_status=candidate_constants.MatchStatus(resume.match_status)
        if resume is not None
        else None,
        added_by=PersonRef(id=added_by.id, name=added_by.name) if added_by else None,
        can_change_job=await _can_change_job(session, application),
    )


# Changing


async def update_candidate(
    session: AsyncSession,
    context: AuthContext,
    application_id: str,
    data: CandidateUpdate,
) -> CandidateRead:
    """Change the details of a person added without a campaign."""
    if data.job_id is not None:
        # Before the person, like everywhere else, so two requests never wait for each
        # other. Whether the job is open is checked below
        await session.execute(
            select(Job.id)
            .where(
                Job.id == data.job_id, Job.organisation_id == context.organisation_id
            )
            .with_for_update(read=True, key_share=True)
        )
    try:
        application = await candidate_service.get_application(
            session, context, application_id, for_update=True
        )
    except NotFoundError as exc:
        raise DirectCandidateNotFoundError from exc
    if application.type != CandidateType.NORMAL:
        raise NotDirectError
    if application.withdrawn_at is not None:
        raise DirectCandidateNotFoundError
    actor_id = context.user.id
    sent = data.model_dump(exclude_unset=True)
    changed: list[str] = []
    phone = sent.get("phone")
    # An older number that is not correct may stay, but not a new one
    if phone and phone != application.phone and not is_phone(phone):
        raise InvalidFieldError(
            "body.phone", candidate_constants.CandidateMessage.PHONE_NOT_CORRECT
        )

    if "job_id" in sent and data.job_id != application.job_id:
        if not await _can_change_job(session, application):
            raise JobLockedError
        job = await _load_open_job(
            session, application.organisation_id, data.job_id, "body.job_id"
        )
        await _change_job(session, application, job)
        changed.append("job_id")

    if "email" in sent:
        candidate = await session.get_one(
            Candidate, application.candidate_id, with_for_update=True
        )
        if data.email != candidate.email.lower():
            taken = await session.scalar(
                select(Candidate.id).where(
                    Candidate.organisation_id == application.organisation_id,
                    func.lower(Candidate.email) == data.email,
                    Candidate.deleted_at.is_(None),
                    Candidate.id != candidate.id,
                )
            )
            if taken is not None:
                raise EmailTakenError
            candidate.email = data.email
            candidate.mark_updated(actor_id)
            changed.append("email")

    for name, column in (("name", "name"), ("phone", "phone"), ("city", "location")):
        if name in sent and getattr(application, column) != sent[name]:
            setattr(application, column, sent[name])
            changed.append(name)

    profile = await session.scalar(
        select(ApplicationProfile)
        .where(
            ApplicationProfile.application_id == application.id,
            ApplicationProfile.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if profile is None:
        profile = ApplicationProfile(
            organisation_id=application.organisation_id, application_id=application.id
        )
        profile.mark_created(actor_id)
        session.add(profile)
    # API field and column, which differ only for the role
    for name, column in (
        ("experience_band", "experience_band"),
        ("current_role", "current_job_title"),
        ("current_company", "current_company"),
        ("notice_period", "notice_period"),
        ("found_via", "found_via"),
        ("linkedin_url", "linkedin_url"),
        ("portfolio_url", "portfolio_url"),
        ("team_note", "team_note"),
    ):
        if name in sent and getattr(profile, column) != sent[name]:
            setattr(profile, column, sent[name])
            changed.append(name)
    if (
        "experience_band" in changed
        and band_from_years(application.experience_years) != data.experience_band
    ):
        # The years no longer fit the band HR chose
        application.experience_years = None
    if data.skills is not None:
        skills = [skill.model_dump() for skill in data.skills]
        if skills != profile.skills:
            profile.skills = skills
            changed.append("skills")

    if changed:
        application.mark_updated(actor_id)
        profile.mark_updated(actor_id)
        if "job_id" in changed:
            await _restart_match(session, [application], actor_id)
        audit_service.record_event(
            session,
            action=AuditAction.UPDATED,
            entity_type=APPLICATION_SUBJECT,
            entity_id=application.id,
            organisation_id=application.organisation_id,
            actor_id=actor_id,
            actor_label=context.user.name,
            # Field names only: no personal data in the history
            after={"fields": changed},
        )
    try:
        await session.commit()
    except IntegrityError as exc:
        # The same email was saved for someone else at this moment
        await session.rollback()
        raise EmailTakenError from exc
    return await get_candidate(session, context, application.id)


async def _change_job(
    session: AsyncSession, application: Application, job: Job
) -> None:
    """Move the person to the process of the new job, or let them wait for it."""
    setup = await job_service.find_ready_setup(session, job)
    if setup is not None and await _has_own_interview(session, application.id):
        setup = None
    if setup is not None:
        await _check_took_part(
            session, setup.campaign_id, application.candidate_id, application.id
        )
        await job_service.lock_setup(session, [setup.id])
    application.job_id = job.id
    application.campaign_id = setup.campaign_id if setup else None
    application.campaign_job_id = setup.id if setup else None


async def _restart_match(
    session: AsyncSession, applications: Sequence[Application], actor_id: str
) -> None:
    """Other skills count now, so the resumes are matched again."""
    organisations = {row.id: row.organisation_id for row in applications}
    if not organisations:
        return
    resumes = await session.scalars(
        select(Resume).where(
            Resume.application_id.in_(organisations), Resume.deleted_at.is_(None)
        )
    )
    for resume in resumes.all():
        resume.match_status = candidate_constants.MatchStatus.WAITING
        resume.match_score = None
        resume.match_items = []
        resume.is_simulated = False
        resume.mark_updated(actor_id)
        await background_job_service.add_job(
            session,
            kind=candidate_constants.MATCH_RESUME_JOB,
            subject_type=candidate_constants.APPLICATION_SUBJECT,
            subject_id=resume.application_id,
            organisation_id=organisations[resume.application_id],
            actor_id=actor_id,
        )
