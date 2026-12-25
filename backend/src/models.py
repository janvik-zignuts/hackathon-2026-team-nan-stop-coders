import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, Computed, DateTime, MetaData, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ID_LENGTH = 36

# Fixed names, so every constraint can be found and dropped in a later migration
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}


def generate_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class AuditedBase(Base):
    """Common base for every application table.

    Primary key: a 36-character string UUID, never the native UUID type
    or an auto-incremented ID. Plus the six required audit columns, so
    soft deletion and change tracking are consistent across domains.

    Rows are never hard-deleted. To delete one, set deleted_at and deleted_by;
    the database then sets is_deleted itself, so the two can never disagree.
    """

    __abstract__ = True

    id: Mapped[str] = mapped_column(
        String(ID_LENGTH), primary_key=True, default=generate_id, doc="UUID as text"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        doc="When the row was created",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        doc="When the row last changed",
    )
    created_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        nullable=True,
        doc="ID of the user who created it; null for the system",
    )
    updated_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        nullable=True,
        doc="ID of the user who last changed it; null for the system",
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="When it was soft-deleted; null while active",
    )
    deleted_by: Mapped[str | None] = mapped_column(
        String(ID_LENGTH),
        nullable=True,
        doc="ID of the user who deleted it; null while active or for the system",
    )
    is_deleted: Mapped[bool] = mapped_column(
        Boolean,
        Computed("deleted_at IS NOT NULL", persisted=True),
        nullable=False,
        comment="Set by the database from deleted_at; never write to it",
    )

    # The database sets created_at, and onupdate sets updated_at.
    # The actor is None only for system actions with no logged-in user.
    def mark_created(self, actor_id: str | None) -> None:
        self.created_by = self.updated_by = actor_id

    def mark_updated(self, actor_id: str | None) -> None:
        self.updated_by = actor_id

    def mark_deleted(self, actor_id: str | None) -> None:
        self.deleted_at = datetime.now(UTC)
        self.deleted_by = self.updated_by = actor_id
