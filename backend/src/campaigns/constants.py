from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum


class CampaignStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    PAUSED = "paused"
    CLOSED = "closed"


class CampaignTemplate(StrEnum):
    CAMPUS = "campus"
    LATERAL = "lateral"
    SALES = "sales"
    BLANK = "blank"


class FirstStepAccess(StrEnum):
    OPEN = "open"
    APPROVAL = "approval"


class SkillNeed(StrEnum):
    REQUIRED = "required"
    PREFERRED = "preferred"


class StepKind(StrEnum):
    TEST = "test"
    INTERVIEW = "interview"


class Monitoring(StrEnum):
    SCREEN = "screen"
    SCREEN_CAMERA = "screen_camera"


class ApprovalPart(StrEnum):
    SKILLS = "skills"
    RULES = "rules"
    STEPS = "steps"


class SetupStep(StrEnum):
    """The setup screen that fixes a missing item."""

    JOB = "job"
    SUGGESTIONS = "suggestions"
    QUESTIONS = "questions"


class CampaignSort(StrEnum):
    NEWEST = "newest"
    END_DATE = "end_date"


class Availability(StrEnum):
    """Whether people can apply now."""

    OPEN = "open"
    NOT_OPEN = "not_open"
    PAUSED = "paused"
    CLOSED = "closed"


class AuditAction(StrEnum):
    CAMPAIGN_CREATED = "campaign.created"
    CAMPAIGN_PUBLISHED = "campaign.published"
    CAMPAIGN_STATUS_CHANGED = "campaign.status_changed"
    CAMPAIGN_COPIED = "campaign.copied"
    PART_APPROVED = "campaign.part_approved"
    APPROVAL_REMOVED = "campaign.approval_removed"
    MONITORING_CHANGED = "campaign.monitoring_changed"
    REVIEWERS_CHANGED = "campaign.reviewers_changed"


# Handled by src/campaigns/tasks.py
SUGGEST_SETUP_JOB = "suggest_setup"

NAME_MIN_LENGTH = 2
NAME_MAX_LENGTH = 120
JOB_DESCRIPTION_MIN_LENGTH = 40
JOB_DESCRIPTION_MAX_LENGTH = 20_000
MAX_SKILLS = 20
FULL_SHARE = 100

DEFAULT_LENGTH = timedelta(days=30)
COPY_PREFIX = "Copy of "
# Followed by the public slug
PUBLIC_PATH = "/j/"
# 16 bytes are 128 random bits
SLUG_BYTES = 16

# Publishing is not here, because it has its own checks
STATUS_CHANGES: dict[CampaignStatus, frozenset[CampaignStatus]] = {
    CampaignStatus.DRAFT: frozenset(),
    CampaignStatus.PUBLISHED: frozenset({CampaignStatus.PAUSED, CampaignStatus.CLOSED}),
    CampaignStatus.PAUSED: frozenset({CampaignStatus.PUBLISHED, CampaignStatus.CLOSED}),
    CampaignStatus.CLOSED: frozenset(),
}

# One of these makes a teammate able to rate candidates
REVIEWER_PERMISSIONS = frozenset({"candidates.review", "candidates.read"})


@dataclass(frozen=True)
class StepDefault:
    kind: StepKind
    minutes: int
    weight: int
    pass_mark: int


@dataclass(frozen=True)
class TemplateDefault:
    code: CampaignTemplate
    title: str
    notes: str
    steps: tuple[StepDefault, ...]


CAMPAIGN_TEMPLATES = (
    TemplateDefault(
        code=CampaignTemplate.CAMPUS,
        title="Campus drive",
        notes="Many graduates. Choice questions and one coding question",
        steps=(
            StepDefault(StepKind.TEST, minutes=20, weight=40, pass_mark=50),
            StepDefault(StepKind.INTERVIEW, minutes=15, weight=60, pass_mark=60),
        ),
    ),
    TemplateDefault(
        code=CampaignTemplate.LATERAL,
        title="Lateral IT",
        notes="Experienced developers",
        steps=(
            StepDefault(StepKind.TEST, minutes=20, weight=30, pass_mark=50),
            StepDefault(StepKind.INTERVIEW, minutes=20, weight=70, pass_mark=60),
        ),
    ),
    TemplateDefault(
        code=CampaignTemplate.SALES,
        title="Sales",
        notes="A customer case. No coding",
        steps=(
            StepDefault(StepKind.TEST, minutes=20, weight=40, pass_mark=50),
            StepDefault(StepKind.INTERVIEW, minutes=15, weight=60, pass_mark=60),
        ),
    ),
    TemplateDefault(
        code=CampaignTemplate.BLANK,
        title="Blank",
        notes="Any job, from the description",
        steps=(
            StepDefault(StepKind.TEST, minutes=20, weight=40, pass_mark=50),
            StepDefault(StepKind.INTERVIEW, minutes=15, weight=60, pass_mark=60),
        ),
    ),
)

# What can never be a skill, with the endings that mean the same. Whole words only, so
# that "Language teaching", "Page design" and "Confidentiality" still pass
BLOCKED_SKILL_WORDS = {
    "accent": r"accent(?:s|ed)?",
    "appearance": r"appearances?",
    "looks": r"looks|good[\s-]+looking",
    "emotion": r"emotion(?:s|al|ally|less)?",
    "confidence": r"(?:self[\s-]+)?confiden(?:ce|t|tly)",
    "disability": r"disabilit(?:y|ies)|disabled",
    "religion": r"religio(?:n|ns|us|usly)",
    "caste": r"castes?|casteism",
    "gender": r"gender(?:s|ed)?",
    "age": r"age|ages|aged|ageism",
    "marital status": r"marital(?:\s+status)?",
    "pregnancy": r"pregnan(?:cy|cies|t)",
    "race": r"race|races|racial|racially",
    "skin": r"skins?|skinned",
    "native speaker": r"native[\s-]+speak(?:er|ers|ing)",
    "honesty": r"honest(?:y|ly)?",
    "personality": r"personalit(?:y|ies)",
    "body language": r"body[\s-]+language",
}


class CampaignMessage:
    LISTED = "Campaigns fetched successfully."
    TEMPLATES_LISTED = "Templates fetched successfully."
    CREATED = "Campaign created successfully."
    FETCHED = "Campaign fetched successfully."
    SAVED = "Campaign saved successfully."
    SUGGESTIONS_STARTED = "AI is preparing suggestions."
    PART_APPROVED = "Approved successfully."
    APPROVAL_REMOVED = "This part is open again."
    NOTICE_FETCHED = "Notice fetched successfully."
    REVIEWER_OPTIONS_LISTED = "Teammates fetched successfully."
    MISSING_LISTED = "Missing items fetched successfully."
    PUBLISHED = "Campaign published successfully."
    STATUS_CHANGED = "Campaign status changed successfully."
    COPIED = "Campaign copied successfully."
    QR_FETCHED = "QR code created successfully."
    PROGRESS_FETCHED = "Progress fetched successfully."

    CLOSED = "This campaign is closed. Copy it to hire again."
    DETAILS_LOCKED = (
        "The name and job description cannot change after the first application."
    )
    SETUP_MUST_STAY_COMPLETE = (
        "This campaign is already published, so its setup must stay complete."
    )
    STEP_IN_USE = "Someone is at this step, so it cannot be removed."
    ONLY_DRAFT = "This is only possible while the campaign is a draft."
    NOT_PUBLISHED = "Publish the campaign first."
    STATUS_CHANGE_NOT_ALLOWED = "This is not possible in the campaign's status."
    NO_STEPS = "Add a hiring step first."

    NAME_MISSING = "Add a campaign name first."
    JOB_DESCRIPTION_SHORT = (
        "Paste a little more of the job description, at least two sentences."
    )
    DATES_MISSING = "Add the opening and closing dates."
    CLOSES_BEFORE_OPENING = "Choose a date after the opening date."
    CLOSES_IN_PAST = "Choose a closing date that has not passed."
    BLOCKED_SKILL = (
        "Verviq does not score accent, appearance, emotion, disability or background. "
        "Choose a skill that people can show in an answer."
    )
    SKILL_REPEATED = "This skill is already in the list."
    SKILL_UNKNOWN = "This skill does not belong to the campaign."
    SKILLS_MISSING = "Add at least one skill."
    STEPS_MISSING = "Add at least one step."
    REVIEWER_UNKNOWN = "One or more people cannot rate candidates."
