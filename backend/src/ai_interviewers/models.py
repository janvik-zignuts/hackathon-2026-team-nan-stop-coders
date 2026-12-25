from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import AuditedBase


class AiInterviewer(AuditedBase):
    """An AI interviewer that every organisation can use. The columns are the draft."""

    __tablename__ = "ai_interviewer"
    __table_args__ = (
        CheckConstraint(
            "role IN ('hr', 'domain', 'manager', 'technical', 'culture')",
            name="ck_ai_interviewer_role_allowed",
        ),
        CheckConstraint(
            "(version = 0) = (published IS NULL)", name="ck_ai_interviewer_published"
        ),
        {"comment": "AI interviewers, shared by all organisations"},
    )

    name: Mapped[str] = mapped_column(String(120), comment="Name candidates see")
    role: Mapped[str] = mapped_column(
        String(20), comment="hr / domain / manager / technical / culture"
    )
    voice: Mapped[str] = mapped_column(
        String(20), comment="warm / clear / calm / lively"
    )
    language: Mapped[str] = mapped_column(
        String(10), server_default=text("'en-IN'"), comment="Language they speak"
    )
    instructions: Mapped[str] = mapped_column(
        Text, comment="How to run the interview; candidates never see it"
    )
    published: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True),
        comment="The values in use. An interview copies them when it starts",
    )
    version: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), comment="Goes up with each publish"
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Last publish"
    )
