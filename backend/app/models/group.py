"""Group order (團購) models."""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import Timestamp, utcnow

GroupMode = Enum("individual", "host_pays", name="group_mode", native_enum=False)
GroupStatus = Enum("open", "closed", "completed", "cancelled", name="group_status", native_enum=False)
ParticipantStatus = Enum(
    "joined", "paid", "excluded", name="participant_status", native_enum=False
)


class GroupOrder(Base):
    """A shared order that other people can join through a link.

    The default mode is *individual pay*: every participant pays their own
    share. In *My Treat* mode the host pays for everybody and the app works
    out who owes what.
    """

    __tablename__ = "group_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    join_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    host_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    canteen_id: Mapped[int] = mapped_column(ForeignKey("canteens.id"), nullable=False)
    pickup_slot_id: Mapped[int | None] = mapped_column(
        ForeignKey("pickup_slots.id", ondelete="SET NULL"), nullable=True
    )
    mode: Mapped[str] = mapped_column(GroupMode, default="individual", nullable=False)
    deadline_at: Mapped[Any] = mapped_column(Timestamp, nullable=False, index=True)
    status: Mapped[str] = mapped_column(GroupStatus, default="open", nullable=False, index=True)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)

    participants: Mapped[list[GroupParticipant]] = relationship(
        back_populates="group", cascade="all, delete-orphan"
    )


class GroupParticipant(Base):
    """One person taking part in a group order."""

    __tablename__ = "group_participants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    group_id: Mapped[int] = mapped_column(
        ForeignKey("group_orders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order_id: Mapped[int | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True
    )
    share_twd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    paid_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)
    # Set when the member has paid the host back. The money moves between
    # friends; this is only the tick that stops the host having to ask.
    repaid_at: Mapped[Any | None] = mapped_column(Timestamp, nullable=True)
    status: Mapped[str] = mapped_column(ParticipantStatus, default="joined", nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)

    group: Mapped[GroupOrder] = relationship(back_populates="participants")

    __table_args__ = (
        UniqueConstraint("group_id", "user_id", name="uq_group_participant"),
    )
