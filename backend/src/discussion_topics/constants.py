from enum import StrEnum

DEFAULT_MINUTES = 15


class WorkField(StrEnum):
    """The nine fields of work that Verviq covers."""

    IT = "it"
    MANAGEMENT = "management"
    LAW = "law"
    COMMERCE = "commerce"
    MARKETING_SALES = "marketing_sales"
    DESIGN = "design"
    ENGINEERING = "engineering"
    EDUCATION = "education"
    HEALTHCARE = "healthcare"


class Level(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class TopicOwner(StrEnum):
    VERVIQ = "verviq"
    OWN = "own"


class AuditAction(StrEnum):
    CREATED = "discussion_topic.created"
    UPDATED = "discussion_topic.updated"
    DELETED = "discussion_topic.deleted"


class TopicMessage:
    LISTED = "Discussion topics fetched successfully."
    CREATED = "Discussion topic added."
    UPDATED = "Discussion topic updated."
    DELETED = "Discussion topic deleted."

    TITLE_IN_USE = "A topic with this title already exists."
