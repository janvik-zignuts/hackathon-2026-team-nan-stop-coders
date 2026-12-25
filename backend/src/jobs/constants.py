from enum import StrEnum


class JobStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"


class EmploymentType(StrEnum):
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"


class CampaignJobStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


MAX_CAMPAIGN_JOBS = 20
TITLE_MIN_LENGTH = 2
TITLE_MAX_LENGTH = 255
DEPARTMENT_MAX_LENGTH = 100
INDUSTRY_MAX_LENGTH = 200
MAX_REQUIREMENTS = 20
REQUIREMENT_MAX_LENGTH = 300
DESCRIPTION_MIN_LENGTH = 40
DESCRIPTION_MAX_LENGTH = 20_000
MAX_EXPERIENCE = 60
MAX_OPENINGS = 100_000


class JobMessage:
    NOT_FOUND = "This job does not exist in your organisation."
    REPEATED = "This job is already in the list."
    JOB_CLOSED = "This job is closed, so it cannot be added."
    EXPERIENCE_ORDER = "The maximum must not be below the minimum."
    CHOOSE = "Choose one of the jobs in this campaign."
    NONE = "Add a job first."

    SHARED = (
        "Another campaign uses this job, so its details cannot change here. Add a new "
        "job instead."
    )
    TOO_MANY = f"A campaign can have at most {MAX_CAMPAIGN_JOBS} jobs."
    HAS_APPLICATIONS = (
        "Only the title of a job can change after the first application. Duplicate the "
        "job to change more."
    )
    IN_USE = (
        "Someone applied for this job, so it cannot be removed. Make it inactive "
        "instead."
    )


MAX_JOB_SKILLS = 40
SKILL_NAME_MAX_LENGTH = 120
SEARCH_MAX_LENGTH = 200
# A required skill counts twice in the match of a person added without a campaign
SKILL_WEIGHTS = {"required": 2, "preferred": 1}


class JobOutcome:
    LISTED = "Jobs fetched successfully."
    CREATED = "Job created successfully."
    FETCHED = "Job fetched successfully."
    UPDATED = "Job updated successfully."


class JobInputMessage:
    SKILL_REPEATED = "Each skill can be listed only once."
    NOT_NULL = "This field cannot be empty."
    CLOSED_ON_CREATE = "A new job is a draft or active."
    IN_CAMPAIGN = (
        "A campaign uses this job, so its details change in that campaign. Status, "
        "openings and skills can change here."
    )


class AuditAction(StrEnum):
    JOB_CREATED = "job.created"
    JOB_UPDATED = "job.updated"
