"""Public catalogue endpoints -- browsing canteens, stalls and menus.

Everything here is readable without signing in; only the vendor's own
endpoints need a session.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.session import get_db
from app.models.catalog import Stall
from app.schemas.catalog import (
    CanteenOut,
    CategoryOut,
    DietaryFlagsOut,
    SearchHitOut,
    StallOut,
)
from app.services import catalog, slot as slot_service

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


def _split(value: str | None) -> list[str]:
    """Turn ``a,b`` into ``["a", "b"]``."""
    if not value:
        return []
    return [part.strip() for part in value.split(",") if part.strip()]


@router.get("/filters", response_model=DietaryFlagsOut)
def filters() -> dict:
    """The dietary flags and allergens the catalogue understands."""
    return {
        "dietary": list(catalog.DIETARY_FLAGS),
        "allergens": list(catalog.ALLERGENS),
    }


@router.get("/canteens", response_model=list[CanteenOut])
def canteens(db: Session = Depends(get_db)) -> list[dict]:
    """Every canteen, with the stalls inside it."""
    return catalog.list_canteens(db)


@router.get("/stalls/{stall_id}", response_model=StallOut)
def stall(stall_id: int, db: Session = Depends(get_db)) -> dict:
    """One stall, with its opening hours."""
    result = catalog.get_stall(db, stall_id)
    if result is None:
        raise NotFoundError("That stall does not exist.")
    return result


@router.get("/stalls/{stall_id}/menu", response_model=list[CategoryOut])
def stall_menu(
    stall_id: int,
    db: Session = Depends(get_db),
    dietary: str | None = Query(default=None, description="comma separated: veg,halal"),
    exclude_allergens: str | None = Query(
        default=None, description="comma separated allergens to leave out"
    ),
    available_only: bool = Query(default=False, description="hide sold-out dishes"),
    search: str | None = Query(default=None),
) -> list[dict]:
    """The menu of one stall, grouped by category."""
    stall = db.get(Stall, stall_id)
    if stall is None or stall.hidden:
        raise NotFoundError("That stall does not exist.")

    return catalog.get_menu(
        db,
        stall_id,
        dietary=_split(dietary),
        exclude_allergens=_split(exclude_allergens),
        available_only=available_only,
        search=search,
    )


@router.get("/stalls/{stall_id}/slots")
def stall_slots(stall_id: int, db: Session = Depends(get_db)) -> list[dict]:
    """The pickup times a customer can choose for this stall."""
    stall = db.get(Stall, stall_id)
    if stall is None:
        raise NotFoundError("That stall does not exist.")
    return slot_service.available_slots(db, stall)


@router.get("/search", response_model=list[SearchHitOut])
def search(
    q: str = Query(min_length=1, max_length=80),
    db: Session = Depends(get_db),
    limit: int = Query(default=20, ge=1, le=50),
) -> list[dict]:
    """Search every menu for a dish."""
    return catalog.search_menu(db, q, limit)
