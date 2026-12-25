from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.models import ID_LENGTH, AuditedBase


class AppUser(AuditedBase):
    __tablename__ = "app_user"
    __table_args__ = (
        Index(
            "uq_app_user_email",
            text("lower(email)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Everyone who logs in. Candidates are not here"},
    )

    name: Mapped[str] = mapped_column(String(200), comment="Full name")
    email: Mapped[str] = mapped_column(String(200), comment="Saved in small letters")
    phone: Mapped[str | None] = mapped_column(
        String(40), comment="Contact number of the person"
    )
    password_hash: Mapped[str] = mapped_column(
        Text, comment="Hashed password, never the real one"
    )
    is_platform_admin: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("false"),
        comment="Verviq team only; can never be set by sign-up",
    )
    is_demo: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), comment="Marks demo accounts"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), comment="Off blocks login at once"
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the email was confirmed"
    )
    failed_login_count: Mapped[int] = mapped_column(
        Integer,
        server_default=text("0"),
        comment="Wrong passwords in a row; reset after a successful login",
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Login is blocked until this time"
    )


class UserSession(AuditedBase):
    __tablename__ = "user_session"
    __table_args__ = (
        Index("ix_user_session_user_id_expires_at", "user_id", "expires_at"),
        {"comment": "Logged-in sessions; can be cancelled at once"},
    )

    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="The person"
    )
    token_hash: Mapped[str] = mapped_column(
        String(200), unique=True, comment="Hash of the cookie value"
    )
    previous_token_hash: Mapped[str | None] = mapped_column(
        String(200), comment="Hash of the refresh token replaced by the current one"
    )
    rotated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="When the refresh token was last replaced"
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Login ends at this time"
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Set on logout or when access is removed"
    )


class OneTimeToken(AuditedBase):
    __tablename__ = "one_time_token"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('password_reset')", name="ck_one_time_token_kind_allowed"
        ),
        {"comment": "Links that work once, such as a password reset"},
    )

    user_id: Mapped[str] = mapped_column(
        String(ID_LENGTH), ForeignKey("app_user.id"), index=True, comment="The person"
    )
    kind: Mapped[str] = mapped_column(String(40), comment="password_reset")
    token_hash: Mapped[str] = mapped_column(
        String(200), unique=True, comment="Hash of the link's token"
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), comment="Link stops working after this"
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), comment="Set when the link is used; it works once"
    )
