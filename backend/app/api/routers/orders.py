"""The cart, the checkout and the receipt.

The customer flow: the cart is a server-side thing, the checkout creates
the order and the hold, and the receipt is the proof of the order.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.errors import ConflictError, NotFoundError
from app.db.session import get_db
from app.models.catalog import Stall
from app.models.user import User
from app.schemas.orders import CartItemAdd, CartItemUpdate, OrderCreate
from app.services import cart as cart_service
from app.services import order as order_service
from app.services import payment as payment_service
from app.services import slot as slot_service

router = APIRouter(prefix="/api", tags=["orders"])


# --- The cart -------------------------------------------------------------


@router.get("/cart")
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """What is in my cart."""
    cart = cart_service.get_active_cart(db, user)
    return cart_service.cart_view(db, cart)


@router.post("/cart/items", status_code=201)
def add_to_cart(
    payload: CartItemAdd,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Put a dish in the cart."""
    cart_service.add_item(
        db, user, payload.menu_item_id, payload.quantity, payload.choice_ids, payload.note
    )
    cart = cart_service.get_active_cart(db, user)
    return cart_service.cart_view(db, cart)


@router.patch("/cart/items/{item_id}")
def update_cart_item(
    item_id: int,
    payload: CartItemUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Change a line in the cart."""
    cart_service.update_item(db, user, item_id, payload.quantity, payload.choice_ids)
    cart = cart_service.get_active_cart(db, user)
    return cart_service.cart_view(db, cart)


@router.delete("/cart/items/{item_id}")
def remove_cart_item(
    item_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Take a line out of the cart."""
    cart_service.remove_item(db, user, item_id)
    cart = cart_service.get_active_cart(db, user)
    return cart_service.cart_view(db, cart)


@router.delete("/cart")
def clear_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """Empty the cart."""
    cart_service.clear_cart(db, user)
    return cart_service.cart_view(db, None)


# --- The checkout ----------------------------------------------------------


@router.post("/orders", status_code=201)
def create_order(
    payload: OrderCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Check out.

    For a cash order the receipt comes straight back. For LINE Pay the
    answer carries the URL the customer has to go to.
    """
    cart = cart_service.get_active_cart(db, user)
    if cart is None:
        raise ConflictError("Your cart is empty.")

    # Every stall in the cart needs a pickup slot.
    slot_ids = dict(payload.slot_ids)
    for item in cart.items:
        stall = db.get(Stall, item.stall_id)
        if stall is None:
            raise NotFoundError("That stall does not exist.")
        slot_id = slot_ids.get(stall.id)
        if not slot_id:
            raise ConflictError("Choose a pickup time for every stall.")
        slot = slot_service.find_slot(db, stall.id, slot_id)
        slot_service.check_slot_free(db, slot)

    # The cash rules are checked **before** the order is created, so a
    # refused cash order never leaves a half-made order behind.
    if payload.payment_method == "cash":
        total = cart_service.cart_view(db, cart)["total_twd"]
        payment_service.check_cash_allowed(db, user, total)

    order = order_service.create_order(db, user, cart, payload.payment_method, slot_ids)

    if payload.payment_method == "cash":
        payment_service.confirm_cash(db, order)
        # The cart has become an order -- ``confirm_order`` puts it away.
        return order_service.order_view(db, order)

    try:
        redirect_url = payment_service.start_payment(db, order)
    except Exception:
        # The payment provider refused the request, so no money has
        # changed hands: the order is thrown away and the customer can
        # simply try again with the cart they still have.
        order_service.discard_order(db, order)
        raise

    view = order_service.order_view(db, order)
    view["payment_url"] = redirect_url
    return view


@router.get("/orders")
def order_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    """My past orders, newest first."""
    return order_service.history(db, user)


@router.get("/orders/spending")
def order_spending(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    """How much I have spent."""
    return order_service.spending(db, user)


@router.get("/orders/{code}")
def get_order(
    code: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    """One of my orders -- the receipt."""
    order = order_service.find_order(db, user, code)
    return order_service.order_view(db, order)
