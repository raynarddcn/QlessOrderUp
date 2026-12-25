"""Pydantic models for the public catalogue API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChoiceOut(BaseModel):
    """One selectable option."""

    id: int
    name_en: str
    name_zh: str
    price_delta_twd: int
    is_default: bool
    is_available: bool


class OptionGroupOut(BaseModel):
    """A group of choices attached to a dish."""

    id: int
    name_en: str
    name_zh: str
    selection_type: str
    is_required: bool
    min_selections: int
    max_selections: int
    choices: list[ChoiceOut]


class MenuItemOut(BaseModel):
    """One dish on a menu."""

    id: int
    stall_id: int
    category_id: int | None
    name_en: str
    name_zh: str
    desc_en: str
    desc_zh: str
    price_twd: int
    image_url: str | None
    stock_qty: int | None
    is_available: bool
    dietary_flags: list[str]
    allergens: list[str]
    option_groups: list[OptionGroupOut]


class CategoryOut(BaseModel):
    """A section of a menu."""

    id: int | None
    name_en: str
    name_zh: str
    items: list[MenuItemOut]


class StallSummaryOut(BaseModel):
    """The short version of a stall, as shown in a canteen list."""

    id: int
    name_en: str
    name_zh: str
    image_url: str | None
    is_open: bool
    pause_orders: bool
    # How long the customer waits for this stall.
    wait_minutes: int | None
    next_slot_at: str | None
    is_busy: bool
    message: str
    # What this stall serves, so the filters can work.
    dietary: list[str]
    allergens: list[str]
    # Whether it can still take an order, and why not if it cannot.
    can_order: bool
    reason: str
    preorder_for: str | None
    opens_next: str | None


class CanteenOut(BaseModel):
    """A canteen and the stalls inside it."""

    id: int
    name_en: str
    name_zh: str
    desc_en: str
    desc_zh: str
    image_url: str | None
    stalls: list[StallSummaryOut]


class OpeningHourOut(BaseModel):
    """Opening hours for one weekday."""

    weekday: int
    open_time: str
    close_time: str
    is_closed: bool


class StallOut(BaseModel):
    """A stall in full."""

    id: int
    canteen_id: int
    canteen_name_en: str
    canteen_name_zh: str
    name_en: str
    name_zh: str
    desc_en: str
    desc_zh: str
    image_url: str | None
    is_active: bool
    pause_orders: bool
    is_open: bool
    wait_minutes: int | None
    next_slot_at: str | None
    is_busy: bool
    message: str
    # Whether it can still take an order, and why not if it cannot.
    can_order: bool
    reason: str
    preorder_for: str | None
    opens_next: str | None
    hours: list[OpeningHourOut]


class SearchHitOut(BaseModel):
    """One search result."""

    id: int
    name_en: str
    name_zh: str
    price_twd: int
    is_available: bool
    stall_id: int
    stall_name_en: str
    stall_name_zh: str
    canteen_id: int


class DietaryFlagsOut(BaseModel):
    """The filters the catalogue understands."""

    dietary: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)
