"""Pydantic models for the vendor queue and the ticket actions."""

from __future__ import annotations

from pydantic import BaseModel, Field


class TicketStatusUpdate(BaseModel):
    """Move a ticket along."""

    status: str = Field(..., pattern="^(cooking|ready|picked_up)$")


class NoShowMark(BaseModel):
    """Mark a cash order as a no-show."""

    reason: str = Field(default="", max_length=500)
