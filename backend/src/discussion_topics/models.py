from sqlalchemy import CheckConstraint, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from src.models import AuditedBase


class DiscussionTopic(AuditedBase):
    """A group discussion topic that every organisation can use."""

    __tablename__ = "gd_topic"
    __table_args__ = (
        CheckConstraint(
            "field IN ('it', 'management', 'law', 'commerce', 'marketing_sales', "
            "'design', 'engineering', 'education', 'healthcare')",
            name="ck_gd_topic_field_allowed",
        ),
        CheckConstraint(
            "level IN ('easy', 'medium', 'hard')", name="ck_gd_topic_level_allowed"
        ),
        CheckConstraint("minutes BETWEEN 5 AND 60", name="ck_gd_topic_minutes"),
        Index(
            "uq_gd_topic_title",
            text("lower(title)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Group discussion topics, shared by all organisations"},
    )

    title: Mapped[str] = mapped_column(String(200), comment="The question to discuss")
    description: Mapped[str] = mapped_column(
        Text, server_default=text("''"), comment="Background for the group"
    )
    field: Mapped[str | None] = mapped_column(
        String(20), comment="Field of work; empty fits every field"
    )
    level: Mapped[str] = mapped_column(
        String(20), server_default=text("'medium'"), comment="easy / medium / hard"
    )
    minutes: Mapped[int] = mapped_column(
        Integer, server_default=text("15"), comment="Length of the discussion, 5 to 60"
    )
