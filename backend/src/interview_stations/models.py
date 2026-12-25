from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class InterviewStation(AuditedBase):
    """One computer of an in-person interview. It belongs to one interviewer.

    It is bound to the role, because the live plan and its agent IDs do not exist yet
    while the computers are set up.
    """

    __tablename__ = "interview_station"
    __table_args__ = (
        CheckConstraint(
            "role IN ('hr', 'domain', 'manager', 'technical', 'culture')",
            name="ck_interview_station_role_allowed",
        ),
        CheckConstraint(
            "covered_by IS NULL OR covered_by <> role",
            name="ck_interview_station_not_covered_by_itself",
        ),
        Index(
            "uq_interview_station_invitation_id_role",
            "invitation_id",
            "role",
            unique=True,
            postgresql_where=text("disconnected_at IS NULL AND deleted_at IS NULL"),
        ),
        Index(
            "uq_interview_station_microphone",
            "invitation_id",
            unique=True,
            postgresql_where=text(
                "has_microphone AND disconnected_at IS NULL AND deleted_at IS NULL"
            ),
        ),
        {"comment": "Computers of an in-person interview, one for each interviewer"},
    )

    invitation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("interview_invitation.id"),
        index=True,
        comment="Which interview",
    )
    role: Mapped[str] = mapped_column(
        String(20),
        comment="Whose computer: hr / domain / manager / technical / culture",
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="Last sign of life. Empty: only covered, no computer yet",
    )
    speech_db: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 1), comment="Level of the voice in the sound check"
    )
    noise_db: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 1), comment="Level of the background in the sound check"
    )
    has_microphone: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        comment="The one microphone that is live",
    )
    covered_by: Mapped[str | None] = mapped_column(
        String(20), comment="Role of the computer that speaks for this one"
    )
    disconnected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        comment="When HR removed it, or another computer took its place",
    )
