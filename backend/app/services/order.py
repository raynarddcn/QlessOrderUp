"""Orders and tickets.

One checkout produces one **order** and one **ticket per stall**. Each
ticket then moves through its own status: paid, cooking, ready, picked up.

Everything here is decided on the server: the totals are recomputed from
the database, the split into tickets is done here, and the pickup numbers
are handed out here.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.core.events import EVENT_ORDER_PAID, broker
from app.db.types import utcnow
from app.models.catalog import MenuItem, Stall
from app.models.order import (
    Cart,
    Order,
    StallPickupCounter,
    Ticket,
    TicketItem,
)
from app.models.user import User
from app.services import cart as cart_service
from app.services import hold as hold_service
from app.services import order_code, slot as slot_service
from app.services.pricing import PricedLine


def _check_stock(db: Session, lines: list[PricedLine]) -> None:
    """Refuse a dish that is sold out or short of stock."""
    for line in lines:
        item = db.get(MenuItem, line.menu_item.id)
        if item is None or item.is_hidden:
            raise ConflictError("One of the dishes is no longer on the menu.")
        if not item.is_available:
            raise ConflictError(f"'{item.name_en}' is sold out.")
        if item.stock_qty is not None and item.stock_qty < line.quantity:
            raise ConflictError(f"Only {item.stock_qty} of '{item.name_en}' are left.")


def create_order(
    db: Session,
    user: User,
    cart: Cart,
    payment_method: str,
    slot_ids: dict[int, int],
) -> Order:
    """Turn a cart into an order with one ticket per stall."""
    if payment_method not in {"linepay", "cash"}:
        raise ConflictError("Unknown payment method.")

    lines = cart_service.priced_lines(db, cart)
    if not lines:
        raise ConflictError("The cart is empty.")

    _check_stock(db, lines)

    subtotal = sum(line.unit_price_twd * line.quantity for line in lines)
    options_total = sum(line.options_total_twd * line.quantity for line in lines)

    order = Order(
        code=order_code.new_order_code(),
        user_id=user.id,
        canteen_id=cart.canteen_id,
        payment_method=payment_method,
        payment_status="unpaid",
        status="pending_payment",
        subtotal_twd=subtotal,
        options_total_twd=options_total,
        total_twd=subtotal + options_total,
    )
    db.add(order)
    db.flush()

    # One ticket per stall.
    by_stall: dict[int, list[PricedLine]] = {}
    for line in lines:
        by_stall.setdefault(line.menu_item.stall_id, []).append(line)

    for stall_id, stall_lines in by_stall.items():
        ticket = Ticket(
            order_id=order.id,
            stall_id=stall_id,
            status="pending",
            subtotal_twd=sum(line.unit_price_twd * line.quantity for line in stall_lines),
            total_twd=sum(line.line_total_twd for line in stall_lines),
        )
        db.add(ticket)
        db.flush()

        for line in stall_lines:
            db.add(
                TicketItem(
                    ticket_id=ticket.id,
                    menu_item_id=line.menu_item.id,
                    # The name and the price are copied, so the receipt stays
                    # right even after the vendor renames or hides the dish.
                    name_en=line.menu_item.name_en,
                    name_zh=line.menu_item.name_zh,
                    unit_price_twd=line.unit_price_twd,
                    qty=line.quantity,
                    options_json=_options_json(line.options),
                )
            )

    db.commit()
    db.refresh(order)

    # The hold: the stock and the slots are reserved for ten minutes.
    hold_service.create_hold(db, order, cart, slot_ids)
    order.hold_expires_at = utcnow() + _minutes(hold_service.hold_minutes())
    db.commit()
    db.refresh(order)

    return order


def _minutes(count: int):
    from datetime import timedelta

    return timedelta(minutes=count)


def _options_json(options: list[dict]) -> str:
    import json

    return json.dumps(options, ensure_ascii=False)


def assign_pickup_numbers(db: Session, order: Order) -> None:
    """Hand out the pickup numbers, one sequence per stall per day."""
    today = date.today().isoformat()
    for ticket in order.tickets:
        counter = db.get(StallPickupCounter, (ticket.stall_id, today))
        if counter is None:
            counter = StallPickupCounter(stall_id=ticket.stall_id, service_date=today, last_number=0)
            db.add(counter)
            db.flush()
        counter.last_number += 1
        ticket.pickup_number = counter.last_number
    db.commit()


def confirm_order(db: Session, order: Order, paid: bool = True) -> Order:
    """Mark an order as paid (or cash due) and hand out the pickup numbers."""
    if order.payment_status in {"paid", "cash_due"}:
        return order

    order.payment_status = "paid" if paid else "cash_due"
    order.status = "confirmed"
    order.paid_at = utcnow()

    for ticket in order.tickets:
        ticket.status = "paid" if paid else "cash_due"

    assign_pickup_numbers(db, order)

    hold = hold_service.active_hold_for_order(db, order)
    if hold is not None:
        hold_service.commit_hold(db, hold)

    db.commit()
    db.refresh(order)

    # Tell the vendor's queue and the customer.
    for ticket in order.tickets:
        broker.publish(
            f"stall:{ticket.stall_id}",
            "ticket.status",
            {"ticket_id": ticket.id, "order_code": order.code, "status": ticket.status},
        )
    broker.publish(
        f"user:{order.user_id}",
        EVENT_ORDER_PAID,
        {"order_code": order.code, "status": order.payment_status},
    )
    return order


def order_view(db: Session, order: Order) -> dict:
    """What the receipt shows."""
    from app.models.catalog import Canteen

    canteen = db.get(Canteen, order.canteen_id)
    hold = hold_service.active_hold_for_order(db, order)

    tickets = []
    for ticket in order.tickets:
        stall = db.get(Stall, ticket.stall_id)
        items = db.scalars(
            select(TicketItem).where(TicketItem.ticket_id == ticket.id)
        ).all()
        import json

        tickets.append(
            {
                "id": ticket.id,
                "stall_id": ticket.stall_id,
                "stall_name_en": stall.name_en if stall else "",
                "stall_name_zh": stall.name_zh if stall else "",
                "status": ticket.status,
                "subtotal_twd": ticket.subtotal_twd,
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
                "items": [
                    {
                        "name_en": item.name_en,
                        "name_zh": item.name_zh,
                        "quantity": item.qty,
                        "unit_price_twd": item.unit_price_twd,
                        "options": json.loads(item.options_json or "[]"),
                        "note": item.note,
                    }
                    for item in items
                ],
            }
        )

    return {
        "code": order.code,
        "canteen_id": order.canteen_id,
        "canteen_name_en": canteen.name_en if canteen else "",
        "canteen_name_zh": canteen.name_zh if canteen else "",
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "status": order.status,
        "subtotal_twd": order.subtotal_twd,
        "options_total_twd": order.options_total_twd,
        "total_twd": order.total_twd,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "hold_expires_at": order.hold_expires_at.isoformat() if order.hold_expires_at else None,
        "hold_seconds_left": _seconds_left(hold),
        "tickets": tickets,
    }


def _seconds_left(hold) -> int:
    """How long the hold still has, in seconds."""
    if hold is None or hold.status != "active":
        return 0
    remaining = (hold.expires_at - utcnow()).total_seconds()
    return max(int(remaining), 0)


def find_order(db: Session, user: User, code: str) -> Order:
    """One of the user's own orders, by its code."""
    order = db.scalar(select(Order).where(Order.code == code.upper().strip()))
    if order is None or order.user_id != user.id:
        raise NotFoundError("We could not find that order.")
    return order


def history(db: Session, user: User, limit: int = 50) -> list[dict]:
    """The user's past orders, newest first."""
    orders = db.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc()).limit(limit)
    ).all()
    return [order_view(db, order) for order in orders]


def spending(db: Session, user: User) -> dict:
    """How much the user has spent."""
    orders = db.scalars(
        select(Order).where(
            Order.user_id == user.id, Order.payment_status.in_(["paid", "cash_due"])
        )
    ).all()
    total = sum(order.total_twd for order in orders)
    return {"total_twd": total, "order_count": len(orders)}
