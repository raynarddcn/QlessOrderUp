"""Group order endpoints -- starting a group, joining it and paying for it.

A group is a pickup time and a deadline with a link that other people can
join. See ``services.group`` for what the rules are.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.errors import ConflictError, NotFoundError, PermissionError_
from app.db.session import get_db
from app.models.user import User
from app.schemas.groups import GroupCheckout, GroupCreate
from app.schemas.orders import CartItemAdd, CartItemUpdate
from app.services import cart as cart_service
from app.services import group as group_service
from app.services import order as order_service
from app.services import payment as payment_service

router = APIRouter(prefix="/api/groups", tags=["groups"])


@router.get("")
def my_groups(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    """The groups I am in, newest first."""
    return group_service.my_groups(db, user)


@router.post("", status_code=201)
def create_group(
    payload: GroupCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Start a group and join it as the host."""
    group = group_service.create_group(
        db,
        user,
        payload.pickup_slot_id,
        mode=payload.mode,
        lead_minutes=payload.lead_minutes,
    )
    return group_service.group_view(db, group, user)


@router.get("/{code}")
def get_group(
    code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    """One group."""
    group = group_service.get_group(db, code)
    return group_service.group_view(db, group, user)


@router.post("/{code}/join")
def join_group(
    code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    """Join a group."""
    group = group_service.get_group(db, code)
    group_service.join_group(db, group, user)
    return group_service.group_view(db, group, user)


@router.post("/{code}/leave", status_code=204)
def leave_group(
    code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    """Leave a group."""
    group = group_service.get_group(db, code)
    group_service.leave_group(db, group, user)
    return Response(status_code=204)


@router.post("/{code}/cancel")
def cancel_group(
    code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    """Cancel the group. Only the host can."""
    group = group_service.get_group(db, code)
    group_service.cancel_group(db, group, user)
    return group_service.group_view(db, group, user)


@router.post("/{code}/repay")
def repay(
    code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    """Say that I have paid the host back."""
    group = group_service.get_group(db, code)
    group_service.mark_repaid(db, group, user)
    return group_service.group_view(db, group, user)


# --- The group cart -------------------------------------------------------


@router.get("/{code}/cart")
def group_cart(
    code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    """What I have put in this group."""
    group = group_service.get_group(db, code)
    group_service.require_member(db, group, user)
    cart = cart_service.get_active_cart(db, user, group_id=group.id)
    return cart_service.cart_view(db, cart)


@router.post("/{code}/cart/items", status_code=201)
def add_to_group_cart(
    code: str,
    payload: CartItemAdd,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Put a dish in the group's cart.

    Joining the group and adding to it are the same thing: the food goes
    into the group, not into the member's own basket.
    """
    group = group_service.get_group(db, code)
    group_service.require_member(db, group, user)

    stall_id = group_service.group_stall_id(db, group)
    cart_service.add_item(
        db,
        user,
        payload.menu_item_id,
        payload.quantity,
        payload.choice_ids,
        payload.note,
        group_id=group.id,
        stall_id=stall_id,
    )
    cart = cart_service.get_active_cart(db, user, group_id=group.id)
    return cart_service.cart_view(db, cart)


@router.patch("/{code}/cart/items/{item_id}")
def update_group_cart_item(
    code: str,
    item_id: int,
    payload: CartItemUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Change a line in the group's cart."""
    group = group_service.get_group(db, code)
    group_service.require_member(db, group, user)
    cart_service.update_item(
        db, user, item_id, payload.quantity, payload.choice_ids, group_id=group.id
    )
    cart = cart_service.get_active_cart(db, user, group_id=group.id)
    return cart_service.cart_view(db, cart)


@router.delete("/{code}/cart/items/{item_id}")
def remove_group_cart_item(
    code: str,
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Take a line out of the group's cart."""
    group = group_service.get_group(db, code)
    group_service.require_member(db, group, user)
    cart_service.remove_item(db, user, item_id, group_id=group.id)
    cart = cart_service.get_active_cart(db, user, group_id=group.id)
    return cart_service.cart_view(db, cart)


@router.delete("/{code}/cart")
def clear_group_cart(
    code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    """Empty my part of the group."""
    group = group_service.get_group(db, code)
    group_service.require_member(db, group, user)
    cart_service.clear_cart(db, user, group_id=group.id)
    return cart_service.cart_view(db, None)


@router.post("/{code}/checkout")
def checkout_group(
    code: str,
    payload: GroupCheckout = GroupCheckout(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Pay for a group.

    In *individual* mode a member pays for their own share: the order is
    an ordinary one, tagged with the group. In *my treat* mode the host
    pays for everybody at once, and the order holds all the dishes.
    """
    group = group_service.get_group(db, code)
    payment_method = payload.payment_method

    stall_id = group_service.group_stall_id(db, group)
    slot_ids = {stall_id: group.pickup_slot_id}

    if group.mode == group_service.MODE_HOST_PAYS:
        if group.host_user_id != user.id:
            raise PermissionError_("Only the host can pay for this group.")
        group_service.check_member_can_pay(db, group, user)

        pool = group_service.pooled_carts(db, group)
        if not pool:
            raise ConflictError("Nobody has added anything to the group yet.")

        shares = {
            member.id: cart_service.cart_view(db, member_cart)["total_twd"]
            for member, member_cart in pool
        }
        total = sum(shares.values())

        # The cash rules are checked **before** the order is created, so a
        # refused cash order never leaves a half-made order behind.
        if payment_method == "cash":
            payment_service.check_cash_allowed(db, user, total)

        order = order_service.create_order(
            db,
            user,
            pool[0][1],
            payment_method,
            slot_ids,
            group=group,
            pool=pool,
        )
        # Everybody's share is what is in their own cart.
        for member, member_cart in pool:
            participant = group_service.participant_for(db, group, member)
            if participant is not None:
                participant.share_twd = shares[member.id]
                participant.order_id = order.id
        db.commit()
    else:
        group_service.check_member_can_pay(db, group, user)
        cart = group_service.group_cart(db, group, user)
        if not cart.items:
            raise ConflictError("Your group order is empty.")

        total = cart_service.cart_view(db, cart)["total_twd"]

        if payment_method == "cash":
            payment_service.check_cash_allowed(db, user, total)

        order = order_service.create_order(
            db, user, cart, payment_method, slot_ids, group=group
        )
        participant = group_service.participant_for(db, group, user)
        if participant is not None:
            participant.order_id = order.id
            participant.share_twd = total
        db.commit()

    if payment_method == "cash":
        payment_service.confirm_cash(db, order)
        return order_service.order_view(db, order)

    redirect_url = _start_payment(db, group, order)
    view = order_service.order_view(db, order)
    view["payment_url"] = redirect_url
    return view


def _start_payment(db: Session, group, order) -> str:
    """Ask LINE Pay for a payment, undoing the order if it refuses.

    A refused request means no money has changed hands, so the order is
    thrown away: the hold goes back, the members may order again, and
    nothing is owed.
    """
    try:
        return payment_service.start_payment(db, order)
    except Exception:
        order_service.discard_order(db, order)
        group_service.forget_order(db, group, order)
        raise
