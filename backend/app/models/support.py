"""Supporting models: notifications, audit trail, traffic metrics, settings."""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import Timestamp, utcnow


class Notification(Base):
    """An in-app message for one user."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(60), nullable=False)
    title_en: Mapped[str] = mapped_column(String(160), nullable=False)
    title_zh: Mapped[str] = mapped_column(String(160), nullable=False)
    body_en: Mapped[str] = mapped_column(Text, default="", nullable=False)
    body_zh: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)


class AuditLog(Base):
    """A record of an administrative action."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    target_id: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)


class RequestMetric(Base):
    """Aggregated request counters, one row per route per minute.

    Feeds the administrator's "traffic and load" panel without storing every
    single request.
    """

    __tablename__ = "request_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    bucket_at: Mapped[Any] = mapped_column(Timestamp, index=True, nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    route: Mapped[str] = mapped_column(String(160), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms_sum: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    __table_args__ = (
        UniqueConstraint("bucket_at", "method", "route", "status_code", name="uq_request_metric"),
    )


class AppConfig(Base):
    """Admin-tunable settings, stored as JSON values."""

    __tablename__ = "app_config"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    updated_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, onupdate=utcnow, nullable=False)
