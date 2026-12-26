"""Pydantic models for the group order endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GroupCreate(BaseModel):
    """Start a group."""

    pickup_slot_id: int
    mode: str = Field(default="individual", pattern="^(individual|host_pays)$")
    # How long before the pickup time the group closes. It is never less
    # than fifteen minutes.
    lead_minutes: int | None = Field(default=None, ge=15, le=1440)


class GroupJoin(BaseModel):
    """Join a group."""

    #: The join code, when it is not in the address.
    code: str = Field(default="", max_length=32)


class GroupCheckout(BaseModel):
    """Check out for a group."""

    payment_method: str = Field(default="linepay", pattern="^(linepay|cash)$")
