"""The administrator's side of the catalogue.

The administrator creates the canteens and the stalls, and can change their
details. The real canteen data will eventually arrive as a CSV folder, but
until then this is how the catalogue is built by hand.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.core.events import EVENT_MENU_UPDATED, broker
from app.models.catalog import Canteen, Stall, StallHour

#: The hours a new stall gets: Monday to Friday, lunch.
DEFAULT_HOURS = ("11:00", "14:00")


def list_canteens(db: Session) -> list[dict]:
    """Every canteen, with its stalls."""
    canteens = db.scalars(select(Canteen).order_by(Canteen.sort_order, Canteen.id)).all()
    result = []
    for canteen in canteens:
        stalls = db.scalars(
            select(Stall).where(Stall.canteen_id == canteen.id).order_by(Stall.id)
        ).all()
        result.append(
            {
                "id": canteen.id,
                "name_en": canteen.name_en,
                "name_zh": canteen.name_zh,
                "desc_en": canteen.desc_en,
                "desc_zh": canteen.desc_zh,
                "image_url": canteen.image_url,
                "is_active": canteen.is_active,
                "sort_order": canteen.sort_order,
                "stalls": [
                    {
                        "id": stall.id,
                        "name_en": stall.name_en,
                        "name_zh": stall.name_zh,
                        "is_active": stall.is_active,
                        "pause_orders": stall.pause_orders,
                    }
                    for stall in stalls
                ],
            }
        )
    return result


def create_canteen(db: Session, payload: dict) -> Canteen:
    """Add a canteen."""
    existing = db.scalar(select(Canteen).where(Canteen.name_en == payload["name_en"]))
    if existing is not None:
        raise ConflictError("A canteen with that name already exists.")

    canteen = Canteen(
        name_en=payload["name_en"],
        name_zh=payload["name_zh"],
        desc_en=payload.get("desc_en", ""),
        desc_zh=payload.get("desc_zh", ""),
        is_active=payload.get("is_active", True),
        sort_order=payload.get("sort_order", 0),
    )
    db.add(canteen)
    db.commit()
    db.refresh(canteen)
    broker.publish("public", EVENT_MENU_UPDATED, {"change": "canteen.created", "canteen_id": canteen.id})
    return canteen


def update_canteen(db: Session, canteen_id: int, payload: dict) -> Canteen:
    """Change a canteen."""
    canteen = db.get(Canteen, canteen_id)
    if canteen is None:
        raise NotFoundError("That canteen does not exist.")

    for field in ("name_en", "name_zh", "desc_en", "desc_zh", "image_url"):
        if field in payload and payload[field] is not None:
            setattr(canteen, field, payload[field])
    if "is_active" in payload and payload["is_active"] is not None:
        canteen.is_active = payload["is_active"]
    if "sort_order" in payload and payload["sort_order"] is not None:
        canteen.sort_order = payload["sort_order"]

    db.commit()
    db.refresh(canteen)
    broker.publish("public", EVENT_MENU_UPDATED, {"change": "canteen.updated", "canteen_id": canteen.id})
    return canteen


def create_stall(db: Session, payload: dict) -> Stall:
    """Add a stall to a canteen."""
    canteen = db.get(Canteen, payload["canteen_id"])
    if canteen is None:
        raise NotFoundError("That canteen does not exist.")

    stall = Stall(
        canteen_id=canteen.id,
        name_en=payload["name_en"],
        name_zh=payload["name_zh"],
        desc_en=payload.get("desc_en", ""),
        desc_zh=payload.get("desc_zh", ""),
        is_active=payload.get("is_active", True),
        slot_interval_minutes=payload.get("slot_interval_minutes", 10),
        slot_capacity=payload.get("slot_capacity", 20),
        slot_horizon_days=payload.get("slot_horizon_days", 3),
    )
    db.add(stall)
    db.flush()

    for weekday in range(5):
        db.add(
            StallHour(
                stall_id=stall.id,
                weekday=weekday,
                open_time=DEFAULT_HOURS[0],
                close_time=DEFAULT_HOURS[1],
            )
        )

    db.commit()
    db.refresh(stall)
    broker.publish("public", EVENT_MENU_UPDATED, {"change": "stall.created", "stall_id": stall.id})
    return stall


def update_stall(db: Session, stall_id: int, payload: dict) -> Stall:
    """Change a stall."""
    stall = db.get(Stall, stall_id)
    if stall is None:
        raise NotFoundError("That stall does not exist.")

    for field in (
        "name_en",
        "name_zh",
        "desc_en",
        "desc_zh",
        "image_url",
        "slot_interval_minutes",
        "slot_capacity",
        "slot_horizon_days",
    ):
        if field in payload and payload[field] is not None:
            setattr(stall, field, payload[field])
    if "is_active" in payload and payload["is_active"] is not None:
        stall.is_active = payload["is_active"]
    if "pause_orders" in payload and payload["pause_orders"] is not None:
        stall.pause_orders = payload["pause_orders"]

    db.commit()
    db.refresh(stall)
    broker.publish("public", EVENT_MENU_UPDATED, {"change": "stall.updated", "stall_id": stall.id})
    return stall
