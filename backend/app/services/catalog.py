"""Reading the catalogue -- the public side of the menu.

Consumers browse canteens, stalls and menus here. Nothing in this module
changes anything; it only reads and shapes the data for the API.
"""

from __future__ import annotations

from datetime import datetime, time

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.jsonio import loads_list
from app.core.timezone import TAIPEI, local_now
from app.models.catalog import (
    Canteen,
    MenuCategory,
    MenuItem,
    OptionChoice,
    OptionGroup,
    Stall,
    StallHour,
)
from app.services import slot as slot_service

#: The dietary flags the app understands.
DIETARY_FLAGS = ("veg", "halal")

#: The allergens the app understands.
ALLERGENS = ("peanut", "dairy", "gluten", "soy", "shellfish", "egg")


def local_now() -> datetime:
    """The current time in Taiwan."""
    return datetime.now(TAIPEI)


def is_open(stall: Stall, hours: list[StallHour], now: datetime | None = None) -> bool:
    """Whether a stall is currently taking orders.

    A paused stall is closed, and a stall with no hours for today is closed.
    """
    if stall.pause_orders or stall.is_active is False:
        return False

    moment = now or local_now()
    for entry in hours:
        if entry.weekday != moment.weekday() or entry.is_closed:
            continue
        try:
            opens = time.fromisoformat(entry.open_time)
            closes = time.fromisoformat(entry.close_time)
        except ValueError:
            continue
        if opens <= moment.time() < closes:
            return True
    return False


def _stall_hours(db: Session, stall_ids: list[int]) -> dict[int, list[StallHour]]:
    """All opening hours for the given stalls, grouped by stall."""
    if not stall_ids:
        return {}
    rows = db.scalars(
        select(StallHour)
        .where(StallHour.stall_id.in_(stall_ids))
        .order_by(StallHour.weekday, StallHour.open_time)
    ).all()
    grouped: dict[int, list[StallHour]] = {}
    for row in rows:
        grouped.setdefault(row.stall_id, []).append(row)
    return grouped


def stall_tags(db: Session, stall_ids: list[int]) -> dict[int, dict[str, list[str]]]:
    """What each stall serves: the dietary flags and allergens of its dishes.

    The home screen filters stalls by these -- "show me somewhere without
    peanut" needs to know what each stall uses.
    """
    if not stall_ids:
        return {}

    items = db.scalars(
        select(MenuItem).where(
            MenuItem.stall_id.in_(stall_ids),
            MenuItem.is_hidden.is_(False),
            MenuItem.is_available.is_(True),
        )
    ).all()

    tags: dict[int, dict[str, set[str]]] = {}
    for item in items:
        entry = tags.setdefault(item.stall_id, {"dietary": set(), "allergens": set()})
        entry["dietary"].update(loads_list(item.dietary_flags))
        entry["allergens"].update(loads_list(item.allergens))

    return {
        stall_id: {
            "dietary": sorted(entry["dietary"]),
            "allergens": sorted(entry["allergens"]),
        }
        for stall_id, entry in tags.items()
    }


def list_canteens(
    db: Session, include_inactive: bool = False, include_hidden: bool = False
) -> list[dict]:
    """Every canteen with a summary of its stalls.

    The stalls an administrator has hidden stay out of the customers' way
    unless ``include_hidden`` says otherwise.
    """
    statement = select(Canteen).order_by(Canteen.sort_order, Canteen.id)
    if not include_inactive:
        statement = statement.where(Canteen.is_active.is_(True))
    canteens = db.scalars(statement).all()

    stall_ids = [stall.id for canteen in canteens for stall in canteen.stalls]
    hours = _stall_hours(db, stall_ids)
    tags = stall_tags(db, stall_ids)

    result: list[dict] = []
    for canteen in canteens:
        stalls = [
            s
            for s in canteen.stalls
            if (include_inactive or s.is_active) and (include_hidden or not s.hidden)
        ]
        result.append(
            {
                "id": canteen.id,
                "name_en": canteen.name_en,
                "name_zh": canteen.name_zh,
                "desc_en": canteen.desc_en,
                "desc_zh": canteen.desc_zh,
                "image_url": canteen.image_url,
                "stalls": [
                    {
                        "id": stall.id,
                        "name_en": stall.name_en,
                        "name_zh": stall.name_zh,
                        "image_url": stall.image_url,
                        "is_open": is_open(stall, hours.get(stall.id, [])),
                        "pause_orders": stall.pause_orders,
                        # How long the customer has to wait for this stall.
                        **slot_service.wait_summary(
                            db, stall, is_open(stall, hours.get(stall.id, []))
                        ),
                        # Whether it can still take an order.
                        **slot_service.orderability(
                            db, stall, is_open(stall, hours.get(stall.id, [])), hours.get(stall.id, [])
                        ),
                        # What this stall serves, so the filters can work.
                        **tags.get(stall.id, {"dietary": [], "allergens": []}),
                    }
                    for stall in stalls
                ],
            }
        )
    return result


def get_stall(db: Session, stall_id: int, include_hidden: bool = False) -> dict | None:
    """One stall, with its opening hours.

    A stall an administrator has hidden is not there for the customers.
    """
    stall = db.get(Stall, stall_id)
    if stall is None:
        return None
    if stall.hidden and not include_hidden:
        return None

    hours = _stall_hours(db, [stall.id]).get(stall.id, [])
    return {
        "id": stall.id,
        "canteen_id": stall.canteen_id,
        "canteen_name_en": stall.canteen.name_en,
        "canteen_name_zh": stall.canteen.name_zh,
        "name_en": stall.name_en,
        "name_zh": stall.name_zh,
        "desc_en": stall.desc_en,
        "desc_zh": stall.desc_zh,
        "image_url": stall.image_url,
        "is_active": stall.is_active,
        "pause_orders": stall.pause_orders,
        "is_open": is_open(stall, hours),
        **slot_service.wait_summary(db, stall, is_open(stall, hours)),
        **slot_service.orderability(db, stall, is_open(stall, hours), hours),
        "hours": [
            {
                "weekday": entry.weekday,
                "open_time": entry.open_time,
                "close_time": entry.close_time,
                "is_closed": entry.is_closed,
            }
            for entry in hours
        ],
    }


def _item_dict(item: MenuItem, groups: list[OptionGroup]) -> dict:
    """Shape one menu item, with its option groups."""
    return {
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
                "choices": [
                    {
                        "id": choice.id,
                        "name_en": choice.name_en,
                        "name_zh": choice.name_zh,
                        "price_delta_twd": choice.price_delta_twd,
                        "is_default": choice.is_default,
                        "is_available": choice.is_available,
                    }
                    for choice in group.choices
                ],
            }
            for group in groups
        ],
    }


def get_menu(
    db: Session,
    stall_id: int,
    *,
    include_hidden: bool = False,
    dietary: list[str] | None = None,
    exclude_allergens: list[str] | None = None,
    available_only: bool = False,
    search: str | None = None,
) -> list[dict]:
    """The menu of one stall, grouped by category.

    Hidden items are left out unless ``include_hidden`` is set -- the vendor
    sees them, the customers do not.
    """
    statement = (
        select(MenuItem)
        .options(
            selectinload(MenuItem.option_groups).selectinload(OptionGroup.choices),
            selectinload(MenuItem.category),
        )
        .where(MenuItem.stall_id == stall_id)
    )
    if not include_hidden:
        statement = statement.where(MenuItem.is_hidden.is_(False))
    if available_only:
        statement = statement.where(MenuItem.is_available.is_(True))
    if dietary:
        flags = [f.strip().lower() for f in dietary if f.strip()]
        for flag in flags:
            statement = statement.where(MenuItem.dietary_flags.like(f'%"{flag}"%'))
    if exclude_allergens:
        for allergen in [a.strip().lower() for a in exclude_allergens if a.strip()]:
            statement = statement.where(
                ~MenuItem.allergens.like(f'%"{allergen}"%')
            )
    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(MenuItem.name_en).like(pattern),
                func.lower(MenuItem.name_zh).like(pattern),
                func.lower(MenuItem.desc_en).like(pattern),
            )
        )

    items = db.scalars(statement.order_by(MenuItem.id)).all()

    categories = db.scalars(
        select(MenuCategory)
        .where(MenuCategory.stall_id == stall_id)
        .order_by(MenuCategory.sort_order, MenuCategory.id)
    ).all()

    grouped: list[dict] = []
    category_index: dict[int, dict] = {}

    for category in categories:
        entry = {
            "id": category.id,
            "name_en": category.name_en,
            "name_zh": category.name_zh,
            "items": [],
        }
        category_index[category.id] = entry
        grouped.append(entry)

    uncategorised = {"id": None, "name_en": "Other", "name_zh": "其他", "items": []}

    for item in items:
        groups = sorted(item.option_groups, key=lambda g: g.sort_order)
        payload = _item_dict(item, groups)
        target = category_index.get(item.category_id) if item.category_id else None
        (target or uncategorised)["items"].append(payload)

    if uncategorised["items"]:
        grouped.append(uncategorised)

    # A category with nothing in it (everything sold out or hidden) is not
    # worth showing to a customer.
    return [category for category in grouped if category["items"]]


def search_menu(db: Session, query: str, limit: int = 20) -> list[dict]:
    """Search every menu for a name or description."""
    term = query.strip()
    if not term:
        return []
    pattern = f"%{term.lower()}%"
    items = db.scalars(
        select(MenuItem)
        .options(selectinload(MenuItem.stall))
        .where(
            MenuItem.is_hidden.is_(False),
            or_(
                func.lower(MenuItem.name_en).like(pattern),
                func.lower(MenuItem.name_zh).like(pattern),
                func.lower(MenuItem.desc_en).like(pattern),
            ),
        )
        .limit(limit)
    ).all()

    return [
        {
            "id": item.id,
            "name_en": item.name_en,
            "name_zh": item.name_zh,
            "price_twd": item.price_twd,
            "is_available": item.is_available,
            "stall_id": item.stall_id,
            "stall_name_en": item.stall.name_en,
            "stall_name_zh": item.stall.name_zh,
            "canteen_id": item.stall.canteen_id,
        }
        for item in items
    ]
