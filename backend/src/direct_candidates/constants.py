"""People added for a job without a campaign: by HR, from resumes or from a list."""

import re
from enum import StrEnum

# The same check as for a campaign list
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class ExperienceBand(StrEnum):
    UNDER_1 = "under_1"
    FROM_1_TO_2 = "1_to_2"
    FROM_2_TO_4 = "2_to_4"
    FROM_5 = "5_plus"


EXPERIENCE_BAND_LABELS = {
    ExperienceBand.UNDER_1: "Less than 1 year",
    ExperienceBand.FROM_1_TO_2: "1 to 2 years",
    ExperienceBand.FROM_2_TO_4: "2 to 4 years",
    ExperienceBand.FROM_5: "5 years or more",
}


class NoticePeriod(StrEnum):
    NOW = "now"
    DAYS_15 = "15_days"
    DAYS_30 = "30_days"
    DAYS_60 = "60_days"
    DAYS_90 = "90_days"


NOTICE_PERIOD_LABELS = {
    NoticePeriod.NOW: "Right away",
    NoticePeriod.DAYS_15: "15 days",
    NoticePeriod.DAYS_30: "30 days",
    NoticePeriod.DAYS_60: "60 days",
    NoticePeriod.DAYS_90: "90 days",
}


class FoundVia(StrEnum):
    JOB_SITE = "job_site"
    REFERRAL = "referral"
    CAMPUS = "campus"
    COMPANY_WEBSITE = "company_website"
    AGENCY = "agency"


FOUND_VIA_LABELS = {
    FoundVia.JOB_SITE: "Job site",
    FoundVia.REFERRAL: "Referral",
    FoundVia.CAMPUS: "Campus",
    FoundVia.COMPANY_WEBSITE: "Company website",
    FoundVia.AGENCY: "Recruitment agency",
}


class ReadingStatus(StrEnum):
    WAITING = "waiting"
    READY = "ready"
    UNREADABLE = "unreadable"
    FAILED = "failed"


class PreviewKind(StrEnum):
    PDF = "pdf"
    TEXT = "text"
    NONE = "none"


class ResumeItemStatus(StrEnum):
    ADDED = "added"
    ATTACHED = "attached"
    ALREADY_IN_CAMPAIGN = "already_in_campaign"
    REFUSED = "refused"


class ListSort(StrEnum):
    NEWEST = "newest"
    NAME = "name"


class AuditAction(StrEnum):
    RESUME_READ_STARTED = "direct_candidate.resume_read_started"
    RESUME_PREVIEWED = "direct_candidate.resume_previewed"
    ADDED = "direct_candidate.added"
    IMPORTED = "direct_candidate.imported"
    UPDATED = "direct_candidate.updated"
    SETUP_JOINED = "direct_candidate.setup_joined"


READ_RESUME_JOB = "read_resume"
READING_SUBJECT = "resume_reading"
APPLICATION_SUBJECT = "application"

# The design allows larger files here than in a campaign upload
MAX_RESUME_SIZE = 10 * 1024 * 1024
MAX_SKILLS = 40
SKILL_MAX_LENGTH = 120
URL_MAX_LENGTH = 500
ROLE_MAX_LENGTH = 200
NOTE_MAX_LENGTH = 2000
MAX_BULK_ITEMS = 50
MAX_READINGS_AT_ONCE = 50
MAX_IMPORT_ROWS = 1000
SEARCH_MAX_LENGTH = 200

READ_RESUME_FEATURE = "resume_read"
READ_RESUME_PROMPT_VERSION = "2"
MAX_AI_CHARACTERS = 30_000
MAX_READ_SKILLS = 30
READ_RESUME_INSTRUCTIONS = """\
You read one resume and fill a form for a recruiter.
- name: the person's full name as written. Empty if not clear.
- email, phone, linkedin_url, portfolio_url: as written. Empty if not written.
- city: the city they live in now. Empty if not written.
- experience_years: total years of paid work, as a number. Count only work, not \
study or internships, unless internships are all there is. Null if not clear.
- current_role and current_company: the latest job, if it has not ended. Empty if \
not clear.
- skills: up to 30 technical or professional skills that the resume shows, short \
names such as "Python" or "Sales forecasting", most relevant first.
- degree: the highest completed or current degree, in short, such as "B.Tech". \
Empty if not written.
- graduation_year: the year that degree ended or will end. Null if not written.
- marks_percent: the marks of that degree, only if written as a percentage. Never \
convert a CGPA or a grade. Null if not written.
Copy what is written. Never guess or add anything the resume does not say."""


class ImportProblem:
    NAME_MISSING = "Needs name"
    EMAIL_MISSING = "Needs email"
    EMAIL_NOT_COMPLETE = "Could not read the email"
    PHONE_NOT_CORRECT = "Phone number is not correct"
    JOB_MISSING = "Needs job"
    JOB_NOT_FOUND = "Job not found"
    JOB_CLOSED = "Job is closed"
    ALREADY_ADDED = "Already added"
    TOOK_PART = "Already took part in this job's hiring process"
    SAME_EMAIL = "Same email twice"
    COULD_NOT_READ = "Could not read"

    @staticmethod
    def could_not_read(column: str) -> str:
        return f"Could not read {column}"


class DirectMessage:
    READING_STARTED = "Reading the resume has started."
    READING_FETCHED = "Resume reading fetched successfully."
    READINGS_FETCHED = "Resume readings fetched successfully."
    PREVIEW_READY = "Resume preview ready."
    ADDED = "Candidate added successfully."
    BULK_DONE = "Candidates processed successfully."
    RESUMES_DONE = "Resumes processed successfully."
    ROWS_CHECKED = "List checked successfully."
    IMPORTED = "Candidates added successfully."
    LISTED = "Candidates fetched successfully."
    FETCHED = "Candidate fetched successfully."
    UPDATED = "Candidate updated successfully."

    NOT_FOUND = "This candidate does not exist in your organisation."
    READING_NOT_FOUND = "This resume reading does not exist."
    READING_NOT_READY = "The resume is still being read. Try again in a moment."
    READING_USED = "This resume is already used for another candidate."
    RESUME_TOO_LARGE = "The resume is too large. The limit is 10 MB."
    RESUME_NOT_SUPPORTED = "The resume must be a PDF or DOCX file."
    JOB_NOT_FOUND = "This job does not exist in your organisation."
    JOB_CLOSED = "This job is closed, so nobody new can be added."
    ALREADY_IN_PROGRESS = "Already in progress for {job}."
    ALREADY_IN_CAMPAIGN = "This person is already in this campaign."
    PERSON_REPEATED = "Another resume in this request is for the same person."
    EMAIL_TAKEN = "Another candidate already has this email."
    NOT_DIRECT = "This candidate came through a campaign. Change them there."
    JOB_LOCKED = (
        "The job can change only while the person is at the start and has not taken "
        "any round."
    )
    RESUME_OR_LINK = "Add a resume or a LinkedIn or portfolio link."
    CONSENT_NEEDED = "Confirm that the person agreed to share their details."
    SKILL_NEEDED = "Add at least one skill."
    SKILL_REPEATED = "Each skill can be listed only once."
    TOOK_PART = (
        "This person already took part in the hiring process of this job, so they "
        "cannot be added to it again."
    )
    SETUP_FETCHED = "Hiring setup fetched successfully."
    SETUP_READY_TO_FILL = "Hiring setup opened. Add the skills and rounds of this job."
    NOT_NULL = "This field cannot be empty."
