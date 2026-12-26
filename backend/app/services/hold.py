"""The ten-minute hold.

Because the project has **no refunds**, a paid order is final -- so the
stock has to be reserved *before* the customer pays, not after. The hold is
that reservation: it locks the items and the pickup slot for ten minutes,
and it is released when it expires or when the order is paid.

The order is only confirmed if the hold is still alive at that moment.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError
from app.core.events import EVENT_SLOT_UPDATED, broker
from app.db.types import utcnow
from app.models.order import Cart, Hold, HoldItem, HoldSlot, Order, PickupSlot


def _announce_slots(db: Session, hold: Hold) -> None:
    """Tell the browsers that the room in a pickup slot changed.

    The wait times on the customer side follow along this way.
    """
    for hold_slot in hold.slots:
        slot = db.get(PickupSlot, hold_slot.pickup_slot_id)
        if slot is None:
            continue
        broker.publish(
            f"stall:{slot.stall_id}",
            EVENT_SLOT_UPDATED,
            {"stall_id": slot.stall_id, "slot_id": slot.id},
        )
        broker.publish(
            "public",
            EVENT_SLOT_UPDATED,
            {"stall_id": slot.stall_id, "slot_id": slot.id},
        )


def hold_minutes() -> int:
    """How long a hold lasts."""
    return get_settings().hold_minutes


def create_hold(
    db: Session,
    order: Order,
    carts: list[Cart],
    slot_ids: dict[int, int],
    seats: int = 1,
) -> Hold:
    """Reserve the carts' items and the pickup slots.

    ``slot_ids`` maps a stall id to the pickup slot that stall's ticket
    will use. ``seats`` is how many people the order is for: a group
    order where the host pays for everybody still takes up that many
    places in the pickup slot.
    """
    hold = Hold(
        user_id=order.user_id,
        canteen_id=order.canteen_id,
        order_id=order.id,
        status="active",
        expires_at=utcnow() + timedelta(minutes=hold_minutes()),
    )
    db.add(hold)
    db.flush()

    for cart in carts:
        for cart_item in cart.items:
            db.add(
                HoldItem(hold_id=hold.id, menu_item_id=cart_item.menu_item_id, qty=cart_item.qty)
            )

    for stall_id, slot_id in slot_ids.items():
        slot = db.get(PickupSlot, slot_id)
        if slot is None:
            raise ConflictError("That pickup time is not available.")
        for _ in range(max(seats, 1)):
            db.add(HoldSlot(hold_id=hold.id, pickup_slot_id=slot.id))

    db.commit()
    db.refresh(hold)
    _announce_slots(db, hold)
    return hold


def is_expired(hold: Hold) -> bool:
    """Whether the hold has run out."""
    return hold.status == "active" and hold.expires_at <= utcnow()


def release_hold(db: Session, hold: Hold) -> None:
    """Give the stock and the slot back."""
    if hold.status != "active":
        return
    hold.status = "expired"
    db.commit()
    _announce_slots(db, hold)


def commit_hold(db: Session, hold: Hold) -> None:
    """Turn the reservation into a real booking."""
    if hold.status != "active":
        return
    hold.status = "committed"

    # The slot is now really taken, not just reserved: without this the
    # capacity would look free again the moment the hold stops being active.
    for hold_slot in hold.slots:
        slot = db.get(PickupSlot, hold_slot.pickup_slot_id)
        if slot is not None:
            slot.taken_count += 1

    db.commit()
    _announce_slots(db, hold)


def expire_holds(db: Session) -> int:
    """Release every hold that has run out. Returns how many were released."""
    now = utcnow()
    holds = db.scalars(
        select(Hold).where(Hold.status == "active", Hold.expires_at <= now)
    ).all()
    for hold in holds:
        hold.status = "expired"
    if holds:
        db.commit()
    for hold in holds:
        _announce_slots(db, hold)
    return len(holds)


def active_hold_for_order(db: Session, order: Order) -> Hold | None:
    """The hold belonging to an order, if it has one."""
    if order.id is not None:
        hold = db.scalar(
            select(Hold).where(Hold.order_id == order.id, Hold.status == "active")
            .order_by(Hold.id.desc())
        )
        if hold is not None:
            return hold
    # Older holds, made before the order link existed, are found the old
    # way: the newest active hold of that person at that canteen.
    return db.scalar(
        select(Hold).where(Hold.user_id == order.user_id, Hold.canteen_id == order.canteen_id)
        .order_by(Hold.id.desc())
    )
