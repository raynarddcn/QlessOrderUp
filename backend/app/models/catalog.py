"""Catalog models: canteens, stalls, opening hours, menus and options."""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    Boolean,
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

SelectionType = Enum("single", "multiple", name="selection_type", native_enum=False)


class Canteen(Base):
    """One of the NTHU canteens."""

    __tablename__ = "canteens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_zh: Mapped[str] = mapped_column(String(120), nullable=False)
    desc_en: Mapped[str] = mapped_column(Text, default="", nullable=False)
    desc_zh: Mapped[str] = mapped_column(Text, default="", nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)

    stalls: Mapped[list[Stall]] = relationship(
        back_populates="canteen", cascade="all, delete-orphan"
    )


class Stall(Base):
    """A food vendor's stall inside a canteen."""

    __tablename__ = "stalls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    canteen_id: Mapped[int] = mapped_column(
        ForeignKey("canteens.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_zh: Mapped[str] = mapped_column(String(120), nullable=False)
    desc_en: Mapped[str] = mapped_column(Text, default="", nullable=False)
    desc_zh: Mapped[str] = mapped_column(Text, default="", nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    # Hidden by an administrator -- for instance while the stall is being
    # renovated. The customers do not see it; the vendor still does.
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    pause_orders: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    slot_interval_minutes: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    slot_capacity: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    slot_horizon_days: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)

    canteen: Mapped[Canteen] = relationship(back_populates="stalls")
    hours: Mapped[list[StallHour]] = relationship(
        back_populates="stall", cascade="all, delete-orphan"
    )
    menu_items: Mapped[list[MenuItem]] = relationship(
        back_populates="stall", cascade="all, delete-orphan"
    )


class StallHour(Base):
    """Opening hours for one weekday.

    A stall with no rows for a weekday is closed that day.
    """

    __tablename__ = "stall_hours"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    weekday: Mapped[int] = mapped_column(Integer, nullable=False)  # 0 = Monday
    open_time: Mapped[str] = mapped_column(String(5), nullable=False)  # "HH:MM"
    close_time: Mapped[str] = mapped_column(String(5), nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    stall: Mapped[Stall] = relationship(back_populates="hours")

    __table_args__ = (UniqueConstraint("stall_id", "weekday", name="uq_stall_hours_day"),)


class MenuCategory(Base):
    """A section of a stall's menu (rice bowls, drinks, ...)."""

    __tablename__ = "menu_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_zh: Mapped[str] = mapped_column(String(120), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    items: Mapped[list[MenuItem]] = relationship(back_populates="category")


class MenuItem(Base):
    """One sellable item.

    ``is_hidden`` is a soft delete so that past receipts stay intact, and
    ``is_available`` is the real-time "sold out" switch.
    """

    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("menu_categories.id", ondelete="SET NULL"), nullable=True
    )
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_zh: Mapped[str] = mapped_column(String(120), nullable=False)
    desc_en: Mapped[str] = mapped_column(Text, default="", nullable=False)
    desc_zh: Mapped[str] = mapped_column(Text, default="", nullable=False)
    price_twd: Mapped[int] = mapped_column(Integer, nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    stock_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)  # NULL = unlimited
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    dietary_flags: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list
    allergens: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list
    created_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, nullable=False)
    updated_at: Mapped[Any] = mapped_column(Timestamp, default=utcnow, onupdate=utcnow, nullable=False)

    stall: Mapped[Stall] = relationship(back_populates="menu_items")
    category: Mapped[MenuCategory | None] = relationship(back_populates="items")
    option_groups: Mapped[list[OptionGroup]] = relationship(
        back_populates="menu_item", cascade="all, delete-orphan"
    )


class OptionGroup(Base):
    """A group of choices attached to a menu item.

    *Spice* (single, required), *Size* (single, required), *Add-ons*
    (multiple), *Leave out* (multiple).
    """

    __tablename__ = "option_groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    menu_item_id: Mapped[int] = mapped_column(
        ForeignKey("menu_items.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_zh: Mapped[str] = mapped_column(String(120), nullable=False)
    selection_type: Mapped[str] = mapped_column(SelectionType, default="single", nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_selections: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_selections: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    menu_item: Mapped[MenuItem] = relationship(back_populates="option_groups")
    choices: Mapped[list[OptionChoice]] = relationship(
        back_populates="option_group", cascade="all, delete-orphan"
    )


class OptionChoice(Base):
    """One selectable value inside an option group."""

    __tablename__ = "option_choices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    option_group_id: Mapped[int] = mapped_column(
        ForeignKey("option_groups.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_zh: Mapped[str] = mapped_column(String(120), nullable=False)
    price_delta_twd: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    option_group: Mapped[OptionGroup] = relationship(back_populates="choices")
