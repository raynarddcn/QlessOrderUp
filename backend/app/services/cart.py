"""The shopping cart.

One active cart per user, and it may only ever hold items from **one**
canteen -- that is the rule the multi-stall checkout is built on.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.catalog import MenuItem, OptionGroup
from app.models.order import Cart, CartItem, CartItemChoice
from app.models.user import User
from app.services.pricing import PricedLine, price_line


def get_active_cart(db: Session, user: User, group_id: int | None = None) -> Cart | None:
    """The user's active cart, if there is one.

    A group order has a cart of its own, so that the food a member puts in
    for the group stays apart from the food they order for themselves.
    """
    query = (
        select(Cart)
        .options(
            selectinload(Cart.items).selectinload(CartItem.choices),
        )
        .where(Cart.user_id == user.id, Cart.status == "active")
    )
    if group_id is None:
        query = query.where(Cart.group_id.is_(None))
    else:
        query = query.where(Cart.group_id == group_id)
    return db.scalar(query.order_by(Cart.id.desc()))


def create_cart(db: Session, user: User, canteen_id: int, group_id: int | None = None) -> Cart:
    """A new cart for the user."""
    cart = Cart(user_id=user.id, canteen_id=canteen_id, group_id=group_id, status="active")
    db.add(cart)
    db.commit()
    db.refresh(cart)
    return cart


def get_or_create_cart(db: Session, user: User, canteen_id: int) -> Cart:
    """The user's active cart, created if there is none."""
    cart = get_active_cart(db, user)
    if cart is not None:
        return cart
    return create_cart(db, user, canteen_id)


def _menu_item(db: Session, menu_item_id: int) -> MenuItem:
    item = db.scalar(
        select(MenuItem)
        .options(selectinload(MenuItem.option_groups).selectinload(OptionGroup.choices))
        .where(MenuItem.id == menu_item_id)
    )
    if item is None or item.is_hidden:
        raise NotFoundError("That dish is not on the menu.")
    return item


def _group_for_choice(item: MenuItem, choice_id: int):
    """The option group a chosen option belongs to."""
    for group in item.option_groups:
        for choice in group.choices:
            if choice.id == choice_id:
                return group
    return None


def add_item(
    db: Session,
    user: User,
    menu_item_id: int,
    quantity: int,
    choice_ids: list[int],
    note: str = "",
    group_id: int | None = None,
    stall_id: int | None = None,
) -> CartItem:
    """Put a dish in the cart.

    A cart holds the food of **one stall**: the order is collected at one
    counter, so mixing stalls in one basket makes a mess of the pickup. A
    group order is collected at one counter too, so a group cart only takes
    dishes from that stall.

    An **empty** cart never stands in the way: there is nothing in it to
    conflict with, so it simply follows the new dish.
    """
    item = _menu_item(db, menu_item_id)
    canteen_id = item.stall.canteen_id

    if stall_id is not None and item.stall_id != stall_id:
        raise ConflictError("That dish is not from this group's stall.")

    if group_id is None:
        cart = get_or_create_cart(db, user, canteen_id)
    else:
        cart = get_active_cart(db, user, group_id=group_id)
        if cart is None:
            cart = create_cart(db, user, canteen_id, group_id=group_id)

    # The stalls the cart already holds food from. A cart is one stall:
    # the food is collected at one counter.
    cart_stalls = {row.stall_id for row in cart.items}
    if cart_stalls and item.stall_id not in cart_stalls:
        raise ConflictError(
            "Your cart already has items from other stalls.",
            code="cart_other_stall",
            details={"cart_stall_ids": sorted(cart_stalls), "item_stall_id": item.stall_id},
        )

    if not cart.items:
        # An empty cart follows the dish that is being added.
        cart.canteen_id = canteen_id
        db.commit()

    if not item.is_available:
        raise ConflictError("That dish is sold out.")

    # The prices are worked out here, not taken from the client.
    priced = price_line(db, item, quantity, choice_ids)

    cart_item = CartItem(
        cart_id=cart.id,
        menu_item_id=item.id,
        stall_id=item.stall_id,
        qty=priced.quantity,
        note=note,
    )
    db.add(cart_item)
    db.flush()

    for choice in priced.options:
        group = _group_for_choice(item, choice["id"])
        if group is None:
            continue
        db.add(
            CartItemChoice(
                cart_item_id=cart_item.id,
                option_group_id=group.id,
                option_choice_id=choice["id"],
                price_delta_twd=choice["price_delta_twd"],
            )
        )

    db.commit()
    db.refresh(cart_item)
    return cart_item


def update_item(
    db: Session,
    user: User,
    cart_item_id: int,
    quantity: int,
    choice_ids: list[int],
    group_id: int | None = None,
) -> CartItem:
    """Change a line in the cart."""
    cart_item = _cart_item(db, user, cart_item_id, group_id=group_id)
    item = _menu_item(db, cart_item.menu_item_id)

    priced = price_line(db, item, quantity, choice_ids)
    cart_item.qty = priced.quantity

    for choice in cart_item.choices:
        db.delete(choice)
    db.flush()

    for choice in priced.options:
        group = _group_for_choice(item, choice["id"])
        if group is None:
            continue
        db.add(
            CartItemChoice(
                cart_item_id=cart_item.id,
                option_group_id=group.id,
                option_choice_id=choice["id"],
                price_delta_twd=choice["price_delta_twd"],
            )
        )

    db.commit()
    db.refresh(cart_item)
    return cart_item


def remove_item(db: Session, user: User, cart_item_id: int, group_id: int | None = None) -> None:
    """Take a line out of the cart."""
    cart_item = _cart_item(db, user, cart_item_id, group_id=group_id)
    db.delete(cart_item)
    db.commit()


def clear_cart(db: Session, user: User, group_id: int | None = None) -> None:
    """Empty the cart."""
    cart = get_active_cart(db, user, group_id=group_id)
    if cart is None:
        return
    for item in list(cart.items):
        db.delete(item)
    db.commit()


def consume_cart(db: Session, user: User, group_id: int | None = None) -> None:
    """The cart has become an order, so it is put away.

    The rows stay, marked *converted*, so the order can be traced back to
    what was ordered. The customer gets a fresh cart the next time.
    """
    cart = get_active_cart(db, user, group_id=group_id)
    if cart is None:
        return
    cart.status = "converted"
    db.commit()


def _cart_item(
    db: Session, user: User, cart_item_id: int, group_id: int | None = None
) -> CartItem:
    """A line in the user's own cart."""
    query = (
        select(CartItem)
        .options(selectinload(CartItem.choices))
        .join(Cart)
        .where(CartItem.id == cart_item_id, Cart.user_id == user.id, Cart.status == "active")
    )
    if group_id is None:
        query = query.where(Cart.group_id.is_(None))
    else:
        query = query.where(Cart.group_id == group_id)
    cart_item = db.scalar(query)
    if cart_item is None:
        raise NotFoundError("That item is not in your cart.")
    return cart_item


def priced_lines(db: Session, cart: Cart) -> list[tuple[CartItem, PricedLine]]:
    """Every line of the cart, priced from the database.

    A dish the vendor has taken off the menu is dropped from the cart
    rather than making the whole basket unreadable.
    """
    lines: list[tuple[CartItem, PricedLine]] = []
    for cart_item in list(cart.items):
        item = db.get(MenuItem, cart_item.menu_item_id)
        if item is None or item.is_hidden:
            db.delete(cart_item)
            continue
        choice_ids = [choice.option_choice_id for choice in cart_item.choices]
        lines.append((cart_item, price_line(db, item, cart_item.qty, choice_ids)))
    db.commit()
    return lines


def cart_view(db: Session, cart: Cart | None) -> dict:
    """What the customer sees in the cart."""
    if cart is None:
        return {
            "items": [],
            "canteen_id": None,
            "canteen_name_en": None,
            "canteen_name_zh": None,
            "group_id": None,
            "subtotal_twd": 0,
            "options_total_twd": 0,
            "total_twd": 0,
        }

    from app.models.catalog import Canteen

    canteen = db.get(Canteen, cart.canteen_id)
    priced = priced_lines(db, cart)

    items = []
    for cart_item, line in priced:
        items.append(
            {
                "id": cart_item.id,
                "menu_item_id": line.menu_item.id,
                "stall_id": line.menu_item.stall_id,
                "name_en": line.menu_item.name_en,
                "name_zh": line.menu_item.name_zh,
                "quantity": line.quantity,
                "unit_price_twd": line.unit_price_twd,
                "options_total_twd": line.options_total_twd,
                "line_total_twd": line.line_total_twd,
                "options": line.options,
                "note": cart_item.note,
            }
        )

    subtotal = sum(line.unit_price_twd * line.quantity for _, line in priced)
    options_total = sum(line.options_total_twd * line.quantity for _, line in priced)

    return {
        "canteen_id": cart.canteen_id,
        "canteen_name_en": canteen.name_en if canteen else None,
        "canteen_name_zh": canteen.name_zh if canteen else None,
        "group_id": cart.group_id,
        "items": items,
        "subtotal_twd": subtotal,
        "options_total_twd": options_total,
        "total_twd": subtotal + options_total,
    }
