from sqlalchemy import CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class FileAsset(AuditedBase):
    __tablename__ = "file_asset"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('job_description', 'resume', 'logo', 'submission', 'task_file')",
            name="ck_file_asset_kind_allowed",
        ),
        {"comment": "Uploaded files; the file itself is in Backblaze"},
    )

    organisation_id: Mapped[str] = mapped_column(
        String(ID_LENGTH),
        ForeignKey("organisation.id"),
        index=True,
        comment="Owner organisation",
    )
    kind: Mapped[str] = mapped_column(
        String(20), comment="job_description / resume / logo / submission / task_file"
    )
    storage_key: Mapped[str] = mapped_column(
        String(500), unique=True, comment="Location in private storage"
    )
    filename: Mapped[str] = mapped_column(String(200), comment="Original file name")
    mime_type: Mapped[str] = mapped_column(
        String(200), comment="File type checked by the backend"
    )
    size: Mapped[int] = mapped_column(Integer, comment="Size in bytes")
