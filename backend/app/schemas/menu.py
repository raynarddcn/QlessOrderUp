"""Pydantic models for the vendor menu API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class MenuItemCreate(BaseModel):
    """A new dish."""

    stall_id: int
    name_en: str = Field(..., min_length=1, max_length=120)
    name_zh: str = Field(..., min_length=1, max_length=120)
    desc_en: str = ""
    desc_zh: str = ""
    price_twd: int = Field(..., ge=0, le=100000)
    category_id: int | None = None
    image_url: str | None = None
    stock_qty: int | None = Field(default=None, ge=0)
    is_available: bool = True
    dietary_flags: list[str] = Field(default_factory=list)
    allergens: list[str] = Field(default_factory=list)


class MenuItemUpdate(BaseModel):
    """A change to a dish. Only the fields that are given are changed."""

    name_en: str | None = Field(default=None, min_length=1, max_length=120)
    name_zh: str | None = Field(default=None, min_length=1, max_length=120)
    desc_en: str | None = None
    desc_zh: str | None = None
    price_twd: int | None = Field(default=None, ge=0, le=100000)
    category_id: int | None = None
    image_url: str | None = None
    stock_qty: int | None = Field(default=None, ge=0)
    is_available: bool | None = None
    dietary_flags: list[str] | None = None
    allergens: list[str] | None = None


class AvailabilityUpdate(BaseModel):
    """The sold-out switch."""

    is_available: bool


class HideUpdate(BaseModel):
    """Hide or restore a dish."""

    is_hidden: bool


class OptionGroupCreate(BaseModel):
    """A new option group."""

    menu_item_id: int
    name_en: str = Field(..., min_length=1, max_length=120)
    name_zh: str = Field(..., min_length=1, max_length=120)
    selection_type: Literal["single", "multiple"] = "single"
    is_required: bool = False
    min_selections: int = Field(default=0, ge=0, le=20)
    max_selections: int = Field(default=1, ge=0, le=20)
    sort_order: int = 0


class OptionGroupUpdate(BaseModel):
    """A change to an option group."""

    name_en: str | None = Field(default=None, min_length=1, max_length=120)
    name_zh: str | None = Field(default=None, min_length=1, max_length=120)
    selection_type: Literal["single", "multiple"] | None = None
    is_required: bool | None = None
    min_selections: int | None = Field(default=None, ge=0, le=20)
    max_selections: int | None = Field(default=None, ge=0, le=20)
    sort_order: int | None = None


class OptionChoiceCreate(BaseModel):
    """A new choice inside an option group."""

    name_en: str = Field(..., min_length=1, max_length=120)
    name_zh: str = Field(..., min_length=1, max_length=120)
    price_delta_twd: int = Field(default=0, ge=-100000, le=100000)
    is_default: bool = False
    is_available: bool = True
    sort_order: int = 0


class OptionChoiceUpdate(BaseModel):
    """A change to a choice."""

    name_en: str | None = Field(default=None, min_length=1, max_length=120)
    name_zh: str | None = Field(default=None, min_length=1, max_length=120)
    price_delta_twd: int | None = Field(default=None, ge=-100000, le=100000)
    is_default: bool | None = None
    is_available: bool | None = None
    sort_order: int | None = None


class OpeningHourIn(BaseModel):
    """Opening hours for one weekday."""

    weekday: int = Field(..., ge=0, le=6)
    open_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    close_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    is_closed: bool = False


class StallUpdate(BaseModel):
    """A change to a stall's settings."""

    desc_en: str | None = None
    desc_zh: str | None = None
    image_url: str | None = None
    pause_orders: bool | None = None
    hours: list[OpeningHourIn] | None = None
