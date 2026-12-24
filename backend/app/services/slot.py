"""Pickup time slots.

A slot is a ten-minute window in which a stall can hand out a limited number
of orders. The stall decides how long a slot is and how many orders it
takes.

M3 needs the slot *capacity* (the hold has to check that there is room);
the wait-time display is M6.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.db.types import utcnow
from app.models.catalog import Stall, StallHour
from app.models.order import Hold, HoldSlot, PickupSlot
from app.services.catalog import TAIPEI


def local_now() -> datetime:
    """The current time in Taiwan, as a naive datetime.

    The slots are stored naive, so everything here is naive too -- a
    timezone-aware value would not compare equal to the stored one.
    """
    return datetime.now(TAIPEI).replace(tzinfo=None)


def _slot_start(moment: datetime, interval_minutes: int) -> datetime:
    """The beginning of the slot a moment falls into."""
    minute = (moment.minute // interval_minutes) * interval_minutes
    return moment.replace(minute=minute, second=0, microsecond=0)


def ensure_slots(db: Session, stall: Stall, days: int | None = None) -> list[PickupSlot]:
    """Make sure the stall has slots for the next few days.

    Only the opening hours get slots -- a stall that opens from 11:00 to
    14:00 does not offer a pickup at three in the morning.
    """
    horizon = days if days is not None else stall.slot_horizon_days
    now = local_now().replace(second=0, microsecond=0)
    first = now.replace(hour=0, minute=0)

    hours = db.scalars(select(StallHour).where(StallHour.stall_id == stall.id)).all()
    by_weekday: dict[int, list[StallHour]] = {}
    for entry in hours:
        by_weekday.setdefault(entry.weekday, []).append(entry)

    existing = db.scalars(
        select(PickupSlot).where(
            PickupSlot.stall_id == stall.id,
            PickupSlot.slot_start >= first,
            PickupSlot.slot_start < first + timedelta(days=horizon + 1),
        )
    ).all()
    known = {slot.slot_start for slot in existing}

    created: list[PickupSlot] = []
    for day in range(horizon + 1):
        day_start = first + timedelta(days=day)
        for entry in by_weekday.get(day_start.weekday(), []):
            if entry.is_closed:
                continue
            try:
                opens = time.fromisoformat(entry.open_time)
                closes = time.fromisoformat(entry.close_time)
            except ValueError:
                continue

            cursor = day_start.replace(hour=opens.hour, minute=opens.minute, second=0)
            end = day_start.replace(hour=closes.hour, minute=closes.minute, second=0)
            while cursor < end:
                if cursor not in known and cursor >= now:
                    slot = PickupSlot(
                        stall_id=stall.id,
                        slot_start=cursor,
                        capacity=stall.slot_capacity,
                    )
                    db.add(slot)
                    created.append(slot)
                    known.add(cursor)
                cursor += timedelta(minutes=stall.slot_interval_minutes)

    if created:
        db.commit()
        for slot in created:
            db.refresh(slot)
    return created


def available_slots(db: Session, stall: Stall) -> list[dict]:
    """The slots the customer can pick, with the room left in each."""
    ensure_slots(db, stall)

    now = local_now().replace(second=0, microsecond=0)
    slots = db.scalars(
        select(PickupSlot)
        .where(PickupSlot.stall_id == stall.id, PickupSlot.slot_start >= now)
        .order_by(PickupSlot.slot_start)
    ).all()

    # The holds that are still holding a slot.
    active_holds = db.scalars(
        select(Hold).where(Hold.status == "active", Hold.expires_at > utcnow())
    ).all()
    hold_ids = [hold.id for hold in active_holds]
    reserved: dict[int, int] = {}
    if hold_ids:
        rows = db.scalars(
            select(HoldSlot).where(HoldSlot.hold_id.in_(hold_ids))
        ).all()
        for row in rows:
            reserved[row.pickup_slot_id] = reserved.get(row.pickup_slot_id, 0) + 1

    return [
        {
            "id": slot.id,
            "slot_start": slot.slot_start.isoformat(),
            "capacity": slot.capacity,
            "taken_count": slot.taken_count,
            "reserved_count": reserved.get(slot.id, 0),
            "free_slots": max(
                slot.capacity - slot.taken_count - reserved.get(slot.id, 0), 0
            ),
            "is_closed": slot.is_closed,
        }
        for slot in slots
    ]


def find_slot(db: Session, stall_id: int, slot_id: int) -> PickupSlot:
    """One slot of a stall."""
    slot = db.get(PickupSlot, slot_id)
    if slot is None or slot.stall_id != stall_id:
        raise NotFoundError("That pickup time is not available.")
    return slot


def check_slot_free(db: Session, slot: PickupSlot) -> None:
    """Refuse a slot that is already full."""
    if slot.is_closed:
        raise ConflictError("That pickup time is closed.")
    free = available_slots(db, db.get(Stall, slot.stall_id))
    entry = next((item for item in free if item["id"] == slot.id), None)
    if entry is None or entry["free_slots"] <= 0:
        raise ConflictError("That pickup time is fully booked.")
