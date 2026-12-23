"""Identity and access models: users, sessions, vendor applications, stall staff."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import Timestamp, utcnow

Role = Enum("admin", "vendor", "consumer", name="user_role", native_enum=False)
Language = Enum("en", "zh_TW", name="language", native_enum=False)
VendorApplicationStatus = Enum(
    "pending", "approved", "rejected", name="vendor_application_status", native_enum=False
)
StaffRole = Enum("owner", "staff", name="staff_role", native_enum=False)


class User(Base):
    """A person who can sign in.

    ``role`` is resolved once, at sign-in time, from the email address and
    the admin-managed vendor whitelist.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    role: Mapped[str] = mapped_column(Role, default="consumer", nullable=False, index=True)
    lang: Mapped[str] = mapped_column(Language, default="en", nullable=False)
    cash_banned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    no_show_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)
    last_login_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)

    sessions: Mapped[list[Session]] = relationship(back_populates="user", cascade="all, delete-orphan")
    stall_memberships: Mapped[list[StallMember]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_vendor(self) -> bool:
        return self.role == "vendor"

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"<User {self.id} {self.email} role={self.role}>"


class Session(Base):
    """A server-side login session.

    The browser only holds an opaque token; the database holds the truth, so
    an administrator can revoke a session immediately.
    """

    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)
    expires_at: Mapped[Any] = mapped_column(Timestamp, nullable=False, index=True)
    revoked_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")


class VendorApplication(Base):
    """The admin-managed whitelist of vendor accounts.

    Vendors do not have a school email, so an administrator approves them by
    address. An approved address signs in with the ``vendor`` role.
    """

    __tablename__ = "vendor_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    stall_id: Mapped[int | None] = mapped_column(
        ForeignKey("stalls.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        VendorApplicationStatus, default="pending", nullable=False, index=True
    )
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("email", name="uq_vendor_application_email"),)


class StallMember(Base):
    """Links a vendor account to the stall it works at.

    Several staff accounts can share one stall.
    """

    __tablename__ = "stall_members"

    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    staff_role: Mapped[str] = mapped_column(StaffRole, default="staff", nullable=False)

    user: Mapped[User] = relationship(back_populates="stall_memberships")
