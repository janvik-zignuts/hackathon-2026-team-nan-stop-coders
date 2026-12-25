from typing import Any

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class JobTemplate(AuditedBase):
    """Not used any more. Kept because old jobs still point to a saved template."""

    __tablename__ = "job_template"
    __table_args__ = (
        Index(
            "ix_job_template_organisation_id_created_at",
            "organisation_id",
            "created_at",
        ),
        {"comment": "Saved job setups of an organisation"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("organisation.id"), comment="Owner organisation"
    )
    name: Mapped[str] = mapped_column(String(120), comment="Name shown in the list")
    setup: Mapped[Any] = mapped_column(
        JSONB,
        comment="Job details, skills, rounds and questions. Checked each time it is "
        "loaded. Never anything about a candidate",
    )
    schema_version: Mapped[int] = mapped_column(
        Integer, comment="Form of `setup`, so that old templates still load"
    )
