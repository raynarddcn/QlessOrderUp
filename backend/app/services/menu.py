"""Vendor menu management.

A vendor may only touch the stalls they are a member of; an administrator
may touch any stall. Every change here publishes a live update so the
customer-facing menu reacts immediately.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFoundError, PermissionError_, ValidationError
from app.core.events import EVENT_MENU_UPDATED, broker
from app.core.jsonio import dumps_list, loads_list
from app.models.catalog import (
    MenuCategory,
    MenuItem,
    OptionChoice,
    OptionGroup,
    Stall,
    StallHour,
)
from app.models.user import StallMember, User

#: How long a hidden dish stays in the list before it can be purged.
HIDDEN_RETENTION_DAYS = 30


# --- Access ---------------------------------------------------------------


def manageable_stall_ids(db: Session, user: User) -> list[int]:
    """The stalls this account may change."""
    if user.role == "admin":
        return [stall.id for stall in db.scalars(select(Stall)).all()]
    return list(
        db.scalars(select(StallMember.stall_id).where(StallMember.user_id == user.id)).all()
    )


def resolve_stall(db: Session, user: User, stall_id: int) -> Stall:
    """The stall, if this account is allowed to manage it."""
    stall = db.get(Stall, stall_id)
    if stall is None:
        raise NotFoundError("That stall does not exist.")
    if stall.id not in manageable_stall_ids(db, user):
        raise PermissionError_("You do not manage that stall.")
    return stall


def resolve_item(db: Session, user: User, item_id: int) -> MenuItem:
    """A menu item, if this account is allowed to manage it."""
    item = db.scalar(
        select(MenuItem)
        .options(selectinload(MenuItem.option_groups))
        .where(MenuItem.id == item_id)
    )
    if item is None:
        raise NotFoundError("That menu item does not exist.")
    resolve_stall(db, user, item.stall_id)
    return item


def resolve_group(db: Session, user: User, group_id: int) -> OptionGroup:
    """An option group, if this account is allowed to manage it."""
    group = db.get(OptionGroup, group_id)
    if group is None:
        raise NotFoundError("That option group does not exist.")
    item = db.get(MenuItem, group.menu_item_id)
    if item is None:
        raise NotFoundError("That option group does not exist.")
    resolve_stall(db, user, item.stall_id)
    return group


def resolve_choice(db: Session, user: User, choice_id: int) -> OptionChoice:
    """An option choice, if this account is allowed to manage it."""
    choice = db.get(OptionChoice, choice_id)
    if choice is None:
        raise NotFoundError("That option does not exist.")
    resolve_group(db, user, choice.option_group_id)
    return choice


# --- Reading --------------------------------------------------------------


def vendor_stalls(db: Session, user: User) -> list[dict]:
    """The stalls this vendor works at."""
    stalls = db.scalars(
        select(Stall)
        .options(selectinload(Stall.hours))
        .where(Stall.id.in_(manageable_stall_ids(db, user)))
        .order_by(Stall.id)
    ).all()
    return [
        {
            "id": stall.id,
            "canteen_id": stall.canteen_id,
            "canteen_name_en": stall.canteen.name_en,
            "canteen_name_zh": stall.canteen.name_zh,
            "name_en": stall.name_en,
            "name_zh": stall.name_zh,
            "image_url": stall.image_url,
            "is_active": stall.is_active,
            # The administrator may have hidden the stall from the
            # customers; the vendor still sees it.
            "hidden": stall.hidden,
            "pause_orders": stall.pause_orders,
            "slot_interval_minutes": stall.slot_interval_minutes,
            "slot_capacity": stall.slot_capacity,
            "slot_horizon_days": stall.slot_horizon_days,
        }
        for stall in stalls
    ]


def vendor_menu(db: Session, stall_id: int) -> list[dict]:
    """The whole menu of a stall, including the hidden dishes.

    The vendor has to see the hidden dishes -- they may want to bring one
    back -- while customers never do.
    """
    items = db.scalars(
        select(MenuItem)
        .options(
            selectinload(MenuItem.option_groups).selectinload(OptionGroup.choices),
            selectinload(MenuItem.category),
        )
        .where(MenuItem.stall_id == stall_id)
        .order_by(MenuItem.id)
    ).all()

    categories = db.scalars(
        select(MenuCategory)
        .where(MenuCategory.stall_id == stall_id)
        .order_by(MenuCategory.sort_order, MenuCategory.id)
    ).all()

    grouped: list[dict] = []
    index: dict[int, dict] = {}
    for category in categories:
        entry = {"id": category.id, "name_en": category.name_en, "name_zh": category.name_zh, "items": []}
        index[category.id] = entry
        grouped.append(entry)

    uncategorised = {"id": None, "name_en": "Other", "name_zh": "其他", "items": []}

    for item in items:
        payload = {
            "id": item.id,
            "stall_id": item.stall_id,
            "category_id": item.category_id,
            "name_en": item.name_en,
            "name_zh": item.name_zh,
            "desc_en": item.desc_en,
            "desc_zh": item.desc_zh,
            "price_twd": item.price_twd,
            "image_url": item.image_url,
            "stock_qty": item.stock_qty,
            "is_available": item.is_available,
            "is_hidden": item.is_hidden,
            "dietary_flags": loads_list(item.dietary_flags),
            "allergens": loads_list(item.allergens),
            "option_groups": [
                {
                    "id": group.id,
                    "name_en": group.name_en,
                    "name_zh": group.name_zh,
                    "selection_type": group.selection_type,
                    "is_required": group.is_required,
                    "min_selections": group.min_selections,
                    "max_selections": group.max_selections,
                    "sort_order": group.sort_order,
                    "choices": [
                        {
                            "id": choice.id,
                            "name_en": choice.name_en,
                            "name_zh": choice.name_zh,
                            "price_delta_twd": choice.price_delta_twd,
                            "is_default": choice.is_default,
                            "is_available": choice.is_available,
                            "sort_order": choice.sort_order,
                        }
                        for choice in group.choices
                    ],
                }
                for group in sorted(item.option_groups, key=lambda g: g.sort_order)
            ],
        }
        target = index.get(item.category_id) if item.category_id else None
        (target or uncategorised)["items"].append(payload)

    if uncategorised["items"]:
        grouped.append(uncategorised)
    return grouped

    return grouped


# --- Writing --------------------------------------------------------------


def _announce(stall: Stall, kind: str, **extra) -> None:
    """Tell the browsers that the menu changed."""
    payload = {"stall_id": stall.id, "canteen_id": stall.canteen_id, "change": kind, **extra}
    broker.publish(f"stall:{stall.id}", EVENT_MENU_UPDATED, payload)
    broker.publish(f"canteen:{stall.canteen_id}", EVENT_MENU_UPDATED, payload)
    broker.publish("public", EVENT_MENU_UPDATED, payload)


def create_item(db: Session, stall: Stall, payload: dict) -> MenuItem:
    """Add a dish to a stall's menu."""
    if payload.get("category_id") is not None:
        category = db.get(MenuCategory, payload["category_id"])
        if category is None or category.stall_id != stall.id:
            raise ValidationError("That category does not belong to this stall.")

    item = MenuItem(
        stall_id=stall.id,
        category_id=payload.get("category_id"),
        name_en=payload["name_en"],
        name_zh=payload["name_zh"],
        desc_en=payload.get("desc_en", ""),
        desc_zh=payload.get("desc_zh", ""),
        price_twd=payload["price_twd"],
        image_url=payload.get("image_url"),
        stock_qty=payload.get("stock_qty"),
        is_available=payload.get("is_available", True),
        is_hidden=False,
        dietary_flags=dumps_list(payload.get("dietary_flags")),
        allergens=dumps_list(payload.get("allergens")),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    _announce(stall, "item.created", item_id=item.id)
    return item


def update_item(db: Session, stall: Stall, item: MenuItem, payload: dict) -> MenuItem:
    """Change the details of a dish."""
    if "category_id" in payload and payload["category_id"] is not None:
        category = db.get(MenuCategory, payload["category_id"])
        if category is None or category.stall_id != stall.id:
            raise ValidationError("That category does not belong to this stall.")
        item.category_id = payload["category_id"]

    for field in ("name_en", "name_zh", "desc_en", "desc_zh", "price_twd", "image_url"):
        if field in payload and payload[field] is not None:
            setattr(item, field, payload[field])

    # ``stock_qty`` is the one field where None is meaningful: it means
    # "unlimited", so an explicit null has to be honoured.
    if "stock_qty" in payload:
        item.stock_qty = payload["stock_qty"]

    if "is_available" in payload and payload["is_available"] is not None:
        item.is_available = payload["is_available"]
    if "dietary_flags" in payload and payload["dietary_flags"] is not None:
        item.dietary_flags = dumps_list(payload["dietary_flags"])
    if "allergens" in payload and payload["allergens"] is not None:
        item.allergens = dumps_list(payload["allergens"])

    db.commit()
    db.refresh(item)
    _announce(stall, "item.updated", item_id=item.id)
    return item


def set_availability(db: Session, stall: Stall, item: MenuItem, available: bool) -> MenuItem:
    """The real-time "sold out" switch."""
    item.is_available = available
    db.commit()
    db.refresh(item)
    _announce(stall, "item.availability", item_id=item.id, is_available=available)
    return item


def set_hidden(db: Session, stall: Stall, item: MenuItem, hidden: bool) -> MenuItem:
    """Hide a dish, or bring it back.

    Hiding is a soft delete: the dish stays in the database so that past
    receipts still make sense.
    """
    item.is_hidden = hidden
    db.commit()
    db.refresh(item)
    _announce(stall, "item.hidden" if hidden else "item.restored", item_id=item.id)
    return item


# --- Option groups --------------------------------------------------------


def _validate_group(
    selection_type: str, is_required: bool, min_selections: int, max_selections: int
) -> None:
    """Check that the selection rules of a group make sense."""
    if selection_type not in {"single", "multiple"}:
        raise ValidationError("An option group is either 'single' or 'multiple'.")
    if min_selections < 0 or max_selections < 0:
        raise ValidationError("The number of choices cannot be negative.")
    if max_selections < min_selections:
        raise ValidationError("The maximum number of choices cannot be below the minimum.")
    if selection_type == "single" and max_selections != 1:
        raise ValidationError("A single-choice group allows exactly one choice.")
    if is_required and min_selections < 1:
        raise ValidationError("A required group needs a minimum of one choice.")


def create_option_group(db: Session, stall: Stall, item: MenuItem, payload: dict) -> OptionGroup:
    """Attach an option group to a dish."""
    _validate_group(
        payload.get("selection_type", "single"),
        payload.get("is_required", False),
        payload.get("min_selections", 0),
        payload.get("max_selections", 1),
    )
    group = OptionGroup(
        menu_item_id=item.id,
        name_en=payload["name_en"],
        name_zh=payload["name_zh"],
        selection_type=payload.get("selection_type", "single"),
        is_required=payload.get("is_required", False),
        min_selections=payload.get("min_selections", 0),
        max_selections=payload.get("max_selections", 1),
        sort_order=payload.get("sort_order", 0),
    )
    db.add(group)
    db.commit()
    db.refresh(group)
    _announce(stall, "option_group.created", item_id=item.id, group_id=group.id)
    return group


def update_option_group(db: Session, stall: Stall, group: OptionGroup, payload: dict) -> OptionGroup:
    """Change an option group."""
    selection_type = payload.get("selection_type", group.selection_type)
    is_required = payload.get("is_required", group.is_required)
    min_selections = payload.get("min_selections", group.min_selections)
    max_selections = payload.get("max_selections", group.max_selections)
    _validate_group(selection_type, is_required, min_selections, max_selections)

    group.selection_type = selection_type
    group.is_required = is_required
    group.min_selections = min_selections
    group.max_selections = max_selections
    for field in ("name_en", "name_zh", "sort_order"):
        if field in payload and payload[field] is not None:
            setattr(group, field, payload[field])

    db.commit()
    db.refresh(group)
    item = db.get(MenuItem, group.menu_item_id)
    _announce(stall, "option_group.updated", item_id=group.menu_item_id, group_id=group.id)
    return group


def delete_option_group(db: Session, stall: Stall, group: OptionGroup) -> None:
    """Remove an option group and its choices."""
    item_id = group.menu_item_id
    db.delete(group)
    db.commit()
    _announce(stall, "option_group.deleted", item_id=item_id, group_id=group.id)


def create_choice(db: Session, stall: Stall, group: OptionGroup, payload: dict) -> OptionChoice:
    """Add a choice to an option group."""
    choice = OptionChoice(
        option_group_id=group.id,
        name_en=payload["name_en"],
        name_zh=payload["name_zh"],
        price_delta_twd=payload.get("price_delta_twd", 0),
        is_default=payload.get("is_default", False),
        is_available=payload.get("is_available", True),
        sort_order=payload.get("sort_order", 0),
    )
    db.add(choice)
    db.commit()
    db.refresh(choice)
    _announce(stall, "choice.created", item_id=group.menu_item_id, group_id=group.id)
    return choice


def update_choice(db: Session, stall: Stall, choice: OptionChoice, payload: dict) -> OptionChoice:
    """Change a choice."""
    for field in (
        "name_en",
        "name_zh",
        "price_delta_twd",
        "is_default",
        "is_available",
        "sort_order",
    ):
        if field in payload and payload[field] is not None:
            setattr(choice, field, payload[field])

    db.commit()
    db.refresh(choice)
    group = db.get(OptionGroup, choice.option_group_id)
    _announce(stall, "choice.updated", item_id=group.menu_item_id, group_id=group.id)
    return choice


def delete_choice(db: Session, stall: Stall, choice: OptionChoice) -> None:
    """Remove a choice."""
    group_id = choice.option_group_id
    db.delete(choice)
    db.commit()
    group = db.get(OptionGroup, group_id)
    _announce(stall, "choice.deleted", item_id=group.menu_item_id, group_id=group_id)


# --- Stall settings -------------------------------------------------------


def resolve_ticket(db: Session, user: User, ticket_id: int):
    """A ticket, if this account may work on it."""
    from app.models.order import Ticket

    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise NotFoundError("That order ticket does not exist.")
    resolve_stall(db, user, ticket.stall_id)
    return ticket


def update_stall(db: Session, stall: Stall, payload: dict) -> Stall:
    """Change a stall's settings and opening hours."""
    for field in ("desc_en", "desc_zh", "image_url"):
        if field in payload and payload[field] is not None:
            setattr(stall, field, payload[field])

    if "pause_orders" in payload and payload["pause_orders"] is not None:
        stall.pause_orders = payload["pause_orders"]

    if "hours" in payload and payload["hours"] is not None:
        for entry in payload["hours"]:
            weekday = entry.get("weekday")
            if weekday is None or not 0 <= int(weekday) <= 6:
                raise ValidationError("A weekday is a number from 0 (Monday) to 6 (Sunday).")
            open_time = entry.get("open_time")
            close_time = entry.get("close_time")
            for value in (open_time, close_time):
                if not value or len(str(value)) != 5 or str(value)[2] != ":":
                    raise ValidationError("Opening times look like 'HH:MM'.")

            existing = db.scalar(
                select(StallHour).where(
                    StallHour.stall_id == stall.id, StallHour.weekday == int(weekday)
                )
            )
            if existing is None:
                existing = StallHour(stall_id=stall.id, weekday=int(weekday))
                db.add(existing)
            existing.open_time = open_time
            existing.close_time = close_time
            existing.is_closed = bool(entry.get("is_closed", False))

    db.commit()
    db.refresh(stall)
    _announce(stall, "stall.updated")
    return stall
