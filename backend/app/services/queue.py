"""The vendor's order queue.

What a stall owner sees: the orders waiting for their stall, oldest first,
with the pickup number, the dish lines and the time the order was picked
for.
"""

from __future__ import annotations

import json
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.types import utcnow
from app.models.catalog import Stall
from app.models.order import Order, PickupSlot, Ticket
from app.services import order_code

#: The statuses that are still in the kitchen.
OPEN_STATUSES = ("paid", "cash_due", "cooking", "ready")

#: The statuses a vendor may see at all.
#:
#: A ticket only exists for the vendor once the money has changed hands:
#: paid with LINE Pay, or cash due at the counter. An order that has not
#: been paid for is not the kitchen's business.
VISIBLE_STATUSES = (
    "paid",
    "cash_due",
    "cooking",
    "ready",
    "picked_up",
    "no_show",
)

#: How long after the pickup time a cash order may be marked as a no-show.
NO_SHOW_GRACE_MINUTES = 30


def queue_for_stall(db: Session, stall_id: int) -> list[dict]:
    """The tickets of one stall, oldest first."""
    tickets = db.scalars(
        select(Ticket)
        .options(
            selectinload(Ticket.items),
            selectinload(Ticket.order),
            selectinload(Ticket.pickup_slot),
        )
        .where(
            Ticket.stall_id == stall_id,
            # A vendor only ever sees an order that has been paid for
            # (or is cash on its way). An unpaid one is not theirs yet.
            Ticket.status.in_(VISIBLE_STATUSES),
        )
        .order_by(Ticket.id)
    ).all()

    result = []
    for ticket in tickets:
        order = ticket.order
        slot = ticket.pickup_slot
        stall = db.get(Stall, stall_id)

        early_mark = None
        if slot is not None and stall is not None:
            early_mark = slot.slot_start + timedelta(
                minutes=stall.slot_interval_minutes + NO_SHOW_GRACE_MINUTES
            )

        result.append(
            {
                "id": ticket.id,
                "order_id": order.id,
                "order_code": order.code,
                "status": ticket.status,
                "payment_method": order.payment_method,
                "payment_status": order.payment_status,
                "total_twd": ticket.total_twd,
                "pickup_number": ticket.pickup_number,
                "pickup_label": (
                    order_code.format_pickup_number(
                        order_code.stall_short_code(stall.name_en if stall else "--"),
                        ticket.pickup_number,
                    )
                    if ticket.pickup_number
                    else None
                ),
                "pickup_at": slot.slot_start.isoformat() if slot else None,
                "no_show_earliest_at": early_mark.isoformat() if early_mark else None,
                "can_mark_no_show": bool(
                    ticket.status == "cash_due"
                    and early_mark is not None
                    and utcnow() >= early_mark
                ),
                "created_at": order.created_at.isoformat() if order.created_at else None,
                "customer": _customer(db, order),
                # A group order where the host pays for everybody has one
                # ticket with all the dishes on it, so the vendor needs to
                # know whose dish is whose.
                "is_group": order.group_id is not None,
                "items": [
                    {
                        "name_en": item.name_en,
                        "name_zh": item.name_zh,
                        "quantity": item.qty,
                        "options": json.loads(item.options_json or "[]"),
                        "note": item.note,
                        "ordered_by": _ordered_by(db, item, order),
                    }
                    for item in ticket.items
                ],
            }
        )
    return result


def _ordered_by(db: Session, item, order: Order) -> str | None:
    """Who ordered this line, when it was somebody other than the customer.

    Only a group order where somebody else pays has another name on a
    line; an ordinary order always says the customer's own name, which is
    already at the top of the ticket.
    """
    from app.models.user import User

    if item.added_by is None or item.added_by == order.user_id:
        return None
    user = db.get(User, item.added_by)
    if user is None:
        return None
    return user.name or user.email.split("@")[0]


def _customer(db: Session, order: Order) -> dict:
    """Who the order is for. The vendor sees the name, not the address."""
    from app.models.user import User

    user = db.get(User, order.user_id)
    if user is None:
        return {"name": "Customer"}
    return {
        "name": user.name or user.email.split("@")[0],
        "is_new": user.no_show_count == 0,
        "no_show_count": user.no_show_count,
    }


def my_stall_ids(db: Session, user) -> list[int]:
    """The stalls this vendor works at."""
    from app.services.menu import manageable_stall_ids

    return manageable_stall_ids(db, user)


def pickup_time(ticket: Ticket) -> str | None:
    """When the order was picked for."""
    slot = ticket.pickup_slot
    return slot.slot_start.isoformat() if slot else None
