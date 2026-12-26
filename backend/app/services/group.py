"""Group orders (團購).

A group is a pickup time, a deadline and a link that other people can
join. There are two ways a group can be paid for:

* **individual** -- everybody pays for their own share. Each member checks
  out their own dishes with LINE Pay, as an ordinary order tagged with the
  group. The stall sees it once the money has changed hands. Anybody who
  has not paid by the deadline is dropped from the group.
* **host_pays** ("my treat") -- the members put their dishes in the group
  and the host pays for the lot, once, before the deadline. The app then
  works out who owes what; the repayment is between friends, and the group
  only keeps the tick that says it happened.

A group hangs off **one pickup slot**, so it is collected at one counter
at one time. The slot's stall names the canteen, which is kept on the group
as well, so the catalogue can be asked about it without a join.
"""

from __future__ import annotations

import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError, NotFoundError, PermissionError_
from app.core.events import EVENT_GROUP_UPDATED, broker
from app.core.timezone import local_now
from app.db.types import utcnow
from app.models.catalog import Canteen, Stall
from app.models.group import GroupOrder, GroupParticipant
from app.models.order import Cart, Order, PickupSlot
from app.models.user import User

#: The two ways a group can be paid for.
MODE_INDIVIDUAL = "individual"
MODE_HOST_PAYS = "host_pays"
MODES = (MODE_INDIVIDUAL, MODE_HOST_PAYS)

#: How long before the pickup time the group has to be settled. The
#: deadline is never later than this, so everybody has a fair chance.
MINIMUM_LEAD_MINUTES = 15

#: The letters and digits a join code may use. It leaves out I, L, O and U,
#: because those are the characters people mix up when reading a code out
#: loud -- the same reason the order code leaves them out.
CODE_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CODE_LENGTH = 6


# --- The join code --------------------------------------------------------


def new_join_code(db: Session) -> str:
    """A join code nobody else is using."""
    for _ in range(50):
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        if db.scalar(select(GroupOrder).where(GroupOrder.join_code == code)) is None:
            return code
    raise ConflictError("Could not make a join code. Try again.")


def get_group(db: Session, code: str) -> GroupOrder:
    """The group with that join code."""
    normalised = (code or "").strip().upper()
    group = db.scalar(
        select(GroupOrder)
        .options(selectinload(GroupOrder.participants))
        .where(GroupOrder.join_code == normalised)
    )
    if group is None:
        raise NotFoundError("There is no group with that link.")
    return group


def group_stall_id(db: Session, group: GroupOrder) -> int:
    """The stall a group is collected from."""
    slot = db.get(PickupSlot, group.pickup_slot_id) if group.pickup_slot_id else None
    if slot is None:
        raise NotFoundError("That pickup time is not available.")
    return slot.stall_id


# --- Creating and joining -------------------------------------------------


def create_group(
    db: Session,
    host: User,
    pickup_slot_id: int,
    mode: str = MODE_INDIVIDUAL,
    lead_minutes: int | None = None,
) -> GroupOrder:
    """Start a group and join it as the host.

    ``lead_minutes`` is how long before the pickup time the group closes.
    It is never shorter than :data:`MINIMUM_LEAD_MINUTES`, so everybody has
    a fair chance to pay; a longer lead simply means the group settles
    earlier.
    """
    if mode not in MODES:
        raise ConflictError("Unknown group mode.")

    slot = db.get(PickupSlot, pickup_slot_id)
    if slot is None:
        raise NotFoundError("That pickup time is not available.")

    stall = db.get(Stall, slot.stall_id)
    if stall is None:
        raise NotFoundError("That stall does not exist.")

    lead = lead_minutes if lead_minutes is not None else MINIMUM_LEAD_MINUTES
    if lead < MINIMUM_LEAD_MINUTES:
        raise ConflictError(
            f"The group has to close at least {MINIMUM_LEAD_MINUTES} minutes "
            "before the pickup time."
        )

    deadline = slot.slot_start - timedelta(minutes=lead)
    if deadline <= local_now():
        raise ConflictError("That pickup time is too soon to start a group.")

    group = GroupOrder(
        join_code=new_join_code(db),
        host_user_id=host.id,
        canteen_id=stall.canteen_id,
        pickup_slot_id=pickup_slot_id,
        mode=mode,
        deadline_at=deadline,
        status="open",
    )
    db.add(group)
    db.flush()

    db.add(
        GroupParticipant(
            group=group,
            user_id=host.id,
            share_twd=0,
            status="joined",
        )
    )
    db.commit()
    db.refresh(group)
    return group


def participant_for(db: Session, group: GroupOrder, user: User) -> GroupParticipant | None:
    """The participant row of one member, if they are in the group."""
    return db.scalar(
        select(GroupParticipant).where(
            GroupParticipant.group_id == group.id,
            GroupParticipant.user_id == user.id,
        )
    )


def join_group(db: Session, group: GroupOrder, user: User) -> GroupParticipant:
    """Join a group."""
    if group.status != "open":
        raise ConflictError("This group is closed.")
    if group.deadline_at <= local_now():
        raise ConflictError("This group has closed.")

    existing = participant_for(db, group, user)
    if existing is not None:
        return existing

    participant = GroupParticipant(
        group=group,
        user_id=user.id,
        share_twd=0,
        status="joined",
    )
    db.add(participant)
    db.commit()
    db.refresh(participant)
    announce(db, group)
    return participant


def require_member(db: Session, group: GroupOrder, user: User) -> GroupParticipant:
    """The participant row of a member, or a refusal."""
    participant = participant_for(db, group, user)
    if participant is None:
        raise PermissionError_("Join the group before ordering from it.")
    return participant


def leave_group(db: Session, group: GroupOrder, user: User) -> None:
    """Leave a group.

    Somebody who has already paid cannot leave: the stall is cooking their
    food, and there are no refunds.
    """
    participant = participant_for(db, group, user)
    if participant is None:
        return
    if participant.status == "paid":
        raise ConflictError("You have already paid for this group.")
    db.delete(participant)
    db.commit()
    announce(db, group)


def cancel_group(db: Session, group: GroupOrder, user: User) -> None:
    """The host cancels the group."""
    if group.host_user_id != user.id:
        raise PermissionError_("Only the host can cancel the group.")
    if group.status != "open":
        raise ConflictError("This group is closed.")
    group.status = "cancelled"
    for participant in group.participants:
        if participant.status != "paid":
            participant.status = "excluded"
    db.commit()
    announce(db, group)


def mark_repaid(db: Session, group: GroupOrder, user: User) -> GroupParticipant:
    """The member says they have paid the host back.

    The money itself moves between friends, outside the app; this is only
    the tick that stops the host having to ask.
    """
    if group.mode != MODE_HOST_PAYS:
        raise ConflictError("Only a host-paid group has anything to pay back.")
    participant = participant_for(db, group, user)
    if participant is None:
        raise NotFoundError("You are not in this group.")
    if participant.status != "paid":
        raise ConflictError("The host has not paid for the group yet.")
    participant.repaid_at = utcnow()
    db.commit()
    db.refresh(participant)
    announce(db, group)
    return participant


# --- The group cart -------------------------------------------------------


def group_cart(db: Session, group: GroupOrder, user: User) -> Cart:
    """The member's cart for this group, created if it is not there yet."""
    from app.services import cart as cart_service

    cart = cart_service.get_active_cart(db, user, group_id=group.id)
    if cart is not None:
        return cart
    return cart_service.create_cart(db, user, group.canteen_id, group_id=group.id)


def pooled_carts(db: Session, group: GroupOrder) -> list[tuple[User, Cart]]:
    """The group carts of everybody who has put something in them.

    This is what the host pays for in *my treat* mode.
    """
    from app.services import cart as cart_service

    pooled: list[tuple[User, Cart]] = []
    for participant in group.participants:
        member = db.get(User, participant.user_id)
        if member is None:
            continue
        cart = cart_service.get_active_cart(db, member, group_id=group.id)
        if cart is None or not cart.items:
            continue
        pooled.append((member, cart))
    return pooled


# --- Paying ---------------------------------------------------------------


def check_member_can_pay(db: Session, group: GroupOrder, user: User) -> GroupParticipant:
    """Check that this member may check out for the group right now."""
    if group.status != "open":
        raise ConflictError("This group is closed.")
    if group.deadline_at <= local_now():
        raise ConflictError("This group has closed.")

    participant = participant_for(db, group, user)
    if participant is None:
        raise PermissionError_("Join the group before ordering from it.")

    if participant.order_id is not None:
        previous = db.get(Order, participant.order_id)
        if previous is not None and _order_is_live(db, previous):
            raise ConflictError("You already have an order in this group.")
        # The earlier order expired, so it may be replaced.
        participant.order_id = None
        db.commit()

    return participant


def _order_is_live(db: Session, order: Order) -> bool:
    """Whether an order is still waiting for its money."""
    from app.services import hold as hold_service

    if order.payment_status in {"paid", "cash_due"}:
        return True
    hold = hold_service.active_hold_for_order(db, order)
    return hold is not None and not hold_service.is_expired(hold)


def forget_order(db: Session, group: GroupOrder, order: Order) -> None:
    """Undo the link between a group order and its members.

    Used when the payment never started: the members keep their carts and
    may try again.
    """
    for participant in group.participants:
        if participant.order_id == order.id:
            participant.order_id = None
            participant.share_twd = 0
    db.commit()


def mark_paid(db: Session, order: Order) -> None:
    """Record that a group order has been paid for.

    In *individual* mode the member who paid is settled. In *my treat*
    mode the host has paid for everybody who ordered, so each of them is
    settled and owes the host their share.
    """
    from app.services import cart as cart_service

    group = db.get(GroupOrder, order.group_id) if order.group_id else None
    if group is None:
        return

    if group.mode == MODE_INDIVIDUAL:
        rows = [row for row in group.participants if row.user_id == order.user_id]
    else:
        # Only the members whose dishes are on this order.
        rows = [row for row in group.participants if row.order_id == order.id]

    for row in rows:
        row.status = "paid"
        row.paid_at = order.paid_at or utcnow()
        if group.mode == MODE_INDIVIDUAL:
            row.share_twd = order.total_twd
        # The group cart has become an order.
        member = db.get(User, row.user_id)
        if member is not None:
            cart_service.consume_cart(db, member, group_id=group.id)

    if rows and all(row.status == "paid" for row in group.participants):
        group.status = "completed"

    db.commit()
    announce(db, group)


# --- The deadline ---------------------------------------------------------


def expire_groups(db: Session) -> int:
    """Close the groups whose deadline has passed.

    A member who has not paid by then is dropped from the group and their
    group cart is emptied: the stall is only going to cook for the people
    who paid. Returns how many groups were closed.
    """
    from app.services import cart as cart_service

    now = local_now()
    groups = db.scalars(
        select(GroupOrder)
        .options(selectinload(GroupOrder.participants))
        .where(GroupOrder.status == "open", GroupOrder.deadline_at <= now)
    ).all()

    for group in groups:
        for participant in group.participants:
            if participant.status == "paid":
                continue
            participant.status = "excluded"
            member = db.get(User, participant.user_id)
            if member is not None:
                cart_service.clear_cart(db, member, group_id=group.id)
        group.status = (
            "completed"
            if all(row.status == "paid" for row in group.participants)
            else "closed"
        )

    if groups:
        db.commit()
        for group in groups:
            announce(db, group)
    return len(groups)


# --- What the interface sees ---------------------------------------------


def _ordered_items(db: Session, order: Order, user_id: int) -> list[dict]:
    """What one member ordered, as it ended up on the order.

    The kitchen bags the dishes by name, so the group page shows the same
    split.
    """
    from app.models.order import Ticket, TicketItem

    rows = db.scalars(
        select(TicketItem)
        .join(Ticket, Ticket.id == TicketItem.ticket_id)
        .where(Ticket.order_id == order.id, TicketItem.added_by == user_id)
    ).all()
    return [
        {
            "name_en": item.name_en,
            "name_zh": item.name_zh,
            "quantity": item.qty,
            "line_total_twd": item.unit_price_twd * item.qty,
        }
        for item in rows
    ]


def group_view(db: Session, group: GroupOrder, viewer: User | None = None) -> dict:
    """What the group page shows."""
    from app.services import cart as cart_service

    canteen = db.get(Canteen, group.canteen_id)
    slot = db.get(PickupSlot, group.pickup_slot_id) if group.pickup_slot_id else None
    stall = db.get(Stall, slot.stall_id) if slot else None

    seconds_left = max(int((group.deadline_at - local_now()).total_seconds()), 0)

    members = []
    paid_total = 0
    owed_total = 0
    for participant in group.participants:
        member = db.get(User, participant.user_id)
        order = db.get(Order, participant.order_id) if participant.order_id else None

        if order is not None:
            # They have ordered: what they owe is settled by the order.
            items = _ordered_items(db, order, participant.user_id)
            owed = participant.share_twd
        else:
            # They have not ordered yet: what they owe is what is in
            # their group cart.
            cart = cart_service.get_active_cart(db, member, group_id=group.id) if member else None
            items = []
            owed = 0
            if cart is not None:
                lines = cart_service.priced_lines(db, cart)
                owed = sum(line.line_total_twd for _, line in lines)
                for _, line in lines:
                    items.append(
                        {
                            "name_en": line.menu_item.name_en,
                            "name_zh": line.menu_item.name_zh,
                            "quantity": line.quantity,
                            "line_total_twd": line.line_total_twd,
                        }
                    )

        if group.mode == MODE_HOST_PAYS:
            # The host pays for the lot: everybody owes the host their
            # share.
            owed_total += owed
        else:
            paid_total += participant.share_twd

        members.append(
            {
                "user_id": participant.user_id,
                "name": (member.name if member else "") or "Customer",
                "is_host": participant.user_id == group.host_user_id,
                "is_viewer": viewer is not None and participant.user_id == viewer.id,
                "status": participant.status,
                "share_twd": participant.share_twd,
                "owed_twd": owed,
                "paid_at": participant.paid_at.isoformat() if participant.paid_at else None,
                "repaid_at": participant.repaid_at.isoformat() if participant.repaid_at else None,
                "order_code": order.code if order else None,
                "items": items,
            }
        )

    my_share = 0
    for entry in members:
        if entry["is_viewer"]:
            my_share = entry["owed_twd"]

    return {
        "code": group.join_code,
        "status": group.status,
        "mode": group.mode,
        "canteen_id": group.canteen_id,
        "canteen_name_en": canteen.name_en if canteen else "",
        "canteen_name_zh": canteen.name_zh if canteen else "",
        "stall_id": stall.id if stall else None,
        "stall_name_en": stall.name_en if stall else "",
        "stall_name_zh": stall.name_zh if stall else "",
        "pickup_at": slot.slot_start.isoformat() if slot else None,
        "pickup_slot_id": group.pickup_slot_id,
        "deadline_at": group.deadline_at.isoformat(),
        "seconds_left": seconds_left,
        "is_open": group.status == "open" and seconds_left > 0,
        "is_host": viewer is not None and viewer.id == group.host_user_id,
        "is_member": viewer is not None and any(entry["is_viewer"] for entry in members),
        "member_count": len(members),
        "members": members,
        "paid_total_twd": paid_total,
        "owed_total_twd": owed_total,
        "my_share_twd": my_share,
        "can_pay": _can_pay(db, group, viewer),
        "can_cancel": viewer is not None
        and viewer.id == group.host_user_id
        and group.status == "open",
    }


def _can_pay(db: Session, group: GroupOrder, viewer: User | None) -> bool:
    """Whether this viewer may check out for the group right now."""
    if viewer is None or group.status != "open":
        return False
    if group.deadline_at <= local_now():
        return False
    participant = participant_for(db, group, viewer)
    if participant is None or participant.status == "paid":
        return False
    if group.mode == MODE_HOST_PAYS:
        # Only the host pays, and only once.
        return viewer.id == group.host_user_id and participant.order_id is None
    return participant.order_id is None


def my_groups(db: Session, user: User) -> list[dict]:
    """The groups the user is in, newest first."""
    groups = db.scalars(
        select(GroupOrder)
        .options(selectinload(GroupOrder.participants))
        .where(GroupOrder.participants.any(GroupParticipant.user_id == user.id))
        .order_by(GroupOrder.created_at.desc())
    ).all()
    return [group_view(db, group, user) for group in groups]


def announce(db: Session, group: GroupOrder) -> None:
    """Tell the members that the group changed."""
    for participant in group.participants:
        broker.publish(
            f"user:{participant.user_id}",
            EVENT_GROUP_UPDATED,
            {"code": group.join_code, "status": group.status},
        )
