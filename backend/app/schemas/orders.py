"""Pydantic models for the cart and the order endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CartItemAdd(BaseModel):
    """Add a dish to the cart."""

    menu_item_id: int
    quantity: int = Field(default=1, ge=1, le=50)
    choice_ids: list[int] = Field(default_factory=list)
    note: str = ""


class CartItemUpdate(BaseModel):
    """Change a line in the cart."""

    quantity: int = Field(..., ge=1, le=50)
    choice_ids: list[int] = Field(default_factory=list)


class OrderCreate(BaseModel):
    """Check out."""

    payment_method: str = Field(..., pattern="^(linepay|cash)$")
    # The pickup slot for each stall in the cart, keyed by stall id.
    slot_ids: dict[int, int] = Field(default_factory=dict)
