"""Pydantic models for the administrator's catalogue endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CanteenCreate(BaseModel):
    """A new canteen."""

    name_en: str = Field(..., min_length=1, max_length=120)
    name_zh: str = Field(..., min_length=1, max_length=120)
    desc_en: str = ""
    desc_zh: str = ""
    is_active: bool = True
    sort_order: int = 0


class CanteenUpdate(BaseModel):
    """A change to a canteen."""

    name_en: str | None = Field(default=None, min_length=1, max_length=120)
    name_zh: str | None = Field(default=None, min_length=1, max_length=120)
    desc_en: str | None = None
    desc_zh: str | None = None
    image_url: str | None = None
    is_active: bool | None = None
    sort_order: int | None = None


class StallCreate(BaseModel):
    """A new stall."""

    canteen_id: int
    name_en: str = Field(..., min_length=1, max_length=120)
    name_zh: str = Field(..., min_length=1, max_length=120)
    desc_en: str = ""
    desc_zh: str = ""
    is_active: bool = True
    slot_interval_minutes: int = Field(default=10, ge=5, le=60)
    slot_capacity: int = Field(default=20, ge=1, le=500)
    slot_horizon_days: int = Field(default=3, ge=1, le=14)


class StallUpdate(BaseModel):
    """A change to a stall."""

    name_en: str | None = Field(default=None, min_length=1, max_length=120)
    name_zh: str | None = Field(default=None, min_length=1, max_length=120)
    desc_en: str | None = None
    desc_zh: str | None = None
    image_url: str | None = None
    is_active: bool | None = None
    # Hidden by an administrator -- for instance while the stall is being
    # renovated. The customers do not see it; the vendor still does.
    hidden: bool | None = None
    pause_orders: bool | None = None
    slot_interval_minutes: int | None = Field(default=None, ge=5, le=60)
    slot_capacity: int | None = Field(default=None, ge=1, le=500)
    slot_horizon_days: int | None = Field(default=None, ge=1, le=14)


class VendorAccountCreate(BaseModel):
    """An address that may sign in as a vendor."""

    email: str = Field(..., min_length=3, max_length=255)
    stall_id: int | None = None


class VendorAccountUpdate(BaseModel):
    """Move a vendor to another stall."""

    stall_id: int | None = None
