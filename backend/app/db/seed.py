"""Prepare the database for use.

``mise run seed`` leaves the **catalogue empty** -- the real canteen data
arrives later as a folder of CSV files and images, and until then the app
shows an honest empty state.

``mise run seed:demo`` fills the catalogue with a small invented one, so
there is something to look at while developing. It is a demo fixture, not
part of the product.
"""

from __future__ import annotations

import argparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import (
    Canteen,
    MenuCategory,
    MenuItem,
    OptionChoice,
    OptionGroup,
    Stall,
    StallHour,
)
from app.models.user import User

#: (canteen name_en, name_zh, description_en, description_zh)
DEMO_CANTEENS = [
    (
        "Hua-Ling",
        "華齡餐廳",
        "The main canteen in the student activity centre.",
        "學生活動中心裡的主力餐廳。",
    ),
    (
        "Ching-Shin",
        "清心園",
        "A quiet courtyard canteen with plenty of seating.",
        "座位充足的安靜園區餐廳。",
    ),
    (
        "Kang-In",
        "康寧街餐廳",
        "The food-street style canteen on Kang-In Street.",
        "康寧街上的美食街風格餐廳。",
    ),
]

#: stall definitions per canteen: (name_en, name_zh, items)
DEMO_STALLS: dict[str, list[tuple[str, str, list[tuple]]]] = {
    "華齡餐廳": [
        (
            "Fresh Rice Bowls",
            "現炒飯",
            [
                ("Chicken Rice", "雞肉飯", 75, ["veg"], ["soy"]),
                ("Braised Pork Rice", "滷肉飯", 80, [], ["soy"]),
                ("Vegetable Rice", "素食飯", 70, ["veg"], []),
                ("Tomato Egg Rice", "番茄蛋飯", 70, ["veg"], ["egg"]),
            ],
        ),
        (
            "Noodles & Soups",
            "麵食與湯品",
            [
                ("Beef Noodle Soup", "牛肉麵", 90, [], ["gluten", "soy"]),
                ("Vegetable Noodles", "素炒麵", 75, ["veg"], ["gluten", "soy"]),
                ("Pork Dumplings (6)", "豬肉水餃 (6顆)", 85, [], ["gluten", "soy"]),
                ("Hot & Sour Soup", "酸辣湯", 45, ["veg"], ["egg", "soy"]),
            ],
        ),
        (
            "Drinks",
            "飲料",
            [
                ("Bubble Tea (Large)", "珍珠奶茶 (大杯)", 55, ["veg"], []),
                ("Iced Black Tea", "冰紅茶", 35, ["veg"], []),
                ("Soy Milk", "豆漿", 30, ["veg"], ["soy"]),
            ],
        ),
    ],
    "清心園": [
        (
            "Sandwiches",
            "三明治",
            [
                ("Chicken Sandwich", "雞肉三明治", 70, [], ["gluten", "soy", "egg"]),
                ("Ham & Cheese Sandwich", "火腿起司三明治", 80, [], ["gluten", "dairy", "soy"]),
                ("Tofu Sandwich", "素食三明治", 65, ["veg"], ["gluten", "soy"]),
            ],
        ),
        (
            "Salads",
            "沙拉",
            [
                ("Chicken Caesar Salad", "雞肉凱薩沙拉", 95, [], ["dairy", "egg", "gluten"]),
                ("Vegetable Salad", "蔬菜沙拉", 85, ["veg"], []),
            ],
        ),
    ],
    "康寧街餐廳": [
        (
            "Stir-fry",
            "熱炒",
            [
                ("Gong Bao Chicken", "宮保雞丁", 95, [], ["peanut", "soy"]),
                ("Mapo Tofu", "麻婆豆腐", 85, ["veg"], ["soy"]),
                ("Black Pepper Beef", "黑椒牛柳", 110, [], ["soy"]),
            ],
        ),
        (
            "Halal Corner",
            "清真專區",
            [
                ("Halal Beef Noodles", "清真牛肉麵", 95, ["halal"], ["gluten", "soy"]),
                ("Halal Chicken Rice", "清真雞肉飯", 80, ["halal"], ["soy"]),
            ],
        ),
    ],
}

#: Option groups attached to every rice bowl and noodle dish.
SPICE_GROUP = ("Spice", "辣度", [("None", "不辣", 0), ("Mild", "微辣", 0), ("Hot", "特辣", 0)])
SIZE_GROUP = ("Size", "份量", [("Regular", "一般", 0), ("Large", "大份", 10)])
ADDON_GROUP = (
    "Add-ons",
    "加料",
    [("Fried Egg", "加蛋", 15), ("Extra Rice", "加飯", 10), ("Extra Vegetables", "加青菜", 15)],
)
LEAVE_OUT_GROUP = ("Leave out", "不要", [("Cilantro", "不要香菜", 0), ("Scallion", "不要蔥", 0)])


def _add_option_groups(db: Session, item: MenuItem) -> None:
    """Attach the standard option groups to a dish."""
    for index, (name_en, name_zh, choices) in enumerate(
        [SPICE_GROUP, SIZE_GROUP, ADDON_GROUP, LEAVE_OUT_GROUP]
    ):
        group = OptionGroup(
            menu_item_id=item.id,
            name_en=name_en,
            name_zh=name_zh,
            selection_type="single" if index < 2 else "multiple",
            is_required=index == 0,
            min_selections=1 if index == 0 else 0,
            max_selections=1 if index < 2 else 5,
            sort_order=index,
        )
        db.add(group)
        db.flush()
        for order, (choice_en, choice_zh, delta) in enumerate(choices):
            db.add(
                OptionChoice(
                    option_group_id=group.id,
                    name_en=choice_en,
                    name_zh=choice_zh,
                    price_delta_twd=delta,
                    is_default=order == 0,
                    sort_order=order,
                )
            )
    db.flush()


def seed_demo_catalogue(db: Session) -> dict:
    """Insert the demo catalogue. Returns a small summary.

    This is a development fixture. The real canteen data replaces it.
    """
    summary = {"canteens": 0, "stalls": 0, "menu_items": 0}

    for index, (name_en, name_zh, desc_en, desc_zh) in enumerate(DEMO_CANTEENS):
        canteen = db.scalar(select(Canteen).where(Canteen.name_en == name_en))
        if canteen is None:
            canteen = Canteen(
                name_en=name_en,
                name_zh=name_zh,
                desc_en=desc_en,
                desc_zh=desc_zh,
                sort_order=index,
            )
            db.add(canteen)
            db.flush()
            summary["canteens"] += 1

        for stall_index, (stall_en, stall_zh, items) in enumerate(DEMO_STALLS.get(name_zh, [])):
            stall = db.scalar(
                select(Stall).where(Stall.canteen_id == canteen.id, Stall.name_en == stall_en)
            )
            if stall is None:
                stall = Stall(
                    canteen_id=canteen.id,
                    name_en=stall_en,
                    name_zh=stall_zh,
                    slot_interval_minutes=10,
                    slot_capacity=20,
                    slot_horizon_days=3,
                )
                db.add(stall)
                db.flush()
                summary["stalls"] += 1

            for weekday in range(5):
                db.add(
                    StallHour(
                        stall_id=stall.id,
                        weekday=weekday,
                        open_time="11:00",
                        close_time="14:00",
                    )
                )

            category = db.scalar(
                select(MenuCategory).where(
                    MenuCategory.stall_id == stall.id, MenuCategory.name_en == "Dishes"
                )
            )
            if category is None:
                category = MenuCategory(
                    stall_id=stall.id, name_en="Dishes", name_zh="餐點", sort_order=0
                )
                db.add(category)
                db.flush()

            for name_en, name_zh, price, flags, allergens in items:
                item = db.scalar(
                    select(MenuItem).where(
                        MenuItem.stall_id == stall.id, MenuItem.name_en == name_en
                    )
                )
                if item is not None:
                    continue
                item = MenuItem(
                    stall_id=stall.id,
                    category_id=category.id,
                    name_en=name_en,
                    name_zh=name_zh,
                    price_twd=price,
                    stock_qty=None,
                    is_available=True,
                    dietary_flags="[]" if not flags else '["%s"]' % '","'.join(flags),
                    allergens="[]" if not allergens else '["%s"]' % '","'.join(allergens),
                )
                db.add(item)
                db.flush()
                summary["menu_items"] += 1
                _add_option_groups(db, item)

    db.commit()
    return summary


def ensure_admin(db: Session, email: str | None) -> User | None:
    """Make sure the configured administrator has an account."""
    from app.core.config import get_settings

    settings = get_settings()
    target = (email or next(iter(sorted(settings.admin_email_set)), "")).strip().lower()
    if not target:
        return None

    user = db.scalar(select(User).where(User.email == target))
    if user is None:
        user = User(
            google_sub=None,
            email=target,
            email_verified=True,
            name=target.split("@")[0],
            role="admin",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def seed(db: Session) -> dict:
    """Insert the base data: the administrator account and nothing else.

    The catalogue deliberately stays empty -- the real canteen data arrives
    as a folder of CSV files and images.
    """
    summary = {"admin": 0}
    if ensure_admin(db, None) is not None:
        summary["admin"] = 1
    return summary


def clear_catalogue(db: Session) -> dict:
    """Remove every canteen, stall, dish and order from the database.

    Used to go back to a clean slate. The accounts are left alone.

    The tables are emptied children first, so the foreign keys stay happy.
    """
    from app.models.catalog import StallHour
    from app.models.group import GroupOrder, GroupParticipant
    from app.models.order import (
        Cart,
        CartItem,
        CartItemChoice,
        Hold,
        HoldItem,
        HoldSlot,
        NoShowEvent,
        Order,
        Payment,
        PickupSlot,
        Ticket,
        TicketItem,
    )
    from app.models.support import Notification

    counts = {
        "notifications": db.query(Notification).delete(),
        "group_participants": db.query(GroupParticipant).delete(),
        "group_orders": db.query(GroupOrder).delete(),
        "ticket_items": db.query(TicketItem).delete(),
        "tickets": db.query(Ticket).delete(),
        "payments": db.query(Payment).delete(),
        "no_show_events": db.query(NoShowEvent).delete(),
        "orders": db.query(Order).delete(),
        "hold_items": db.query(HoldItem).delete(),
        "hold_slots": db.query(HoldSlot).delete(),
        "holds": db.query(Hold).delete(),
        "cart_item_choices": db.query(CartItemChoice).delete(),
        "cart_items": db.query(CartItem).delete(),
        "carts": db.query(Cart).delete(),
        "pickup_slots": db.query(PickupSlot).delete(),
        "option_choices": db.query(OptionChoice).delete(),
        "option_groups": db.query(OptionGroup).delete(),
        "menu_items": db.query(MenuItem).delete(),
        "menu_categories": db.query(MenuCategory).delete(),
        "stall_hours": db.query(StallHour).delete(),
        "stalls": db.query(Stall).delete(),
        "canteens": db.query(Canteen).delete(),
    }
    db.commit()
    return {name: count for name, count in counts.items() if count}


def main(argv: list[str] | None = None) -> int:
    """Command line entry point: migrate the database, then seed it."""
    from alembic import command
    from alembic.config import Config

    from app.core.config import BACKEND_DIR
    from app.db.session import session_scope

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--demo",
        action="store_true",
        help="also insert the invented demo catalogue",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="insert the small mock catalogue used to test the customer flow",
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="remove every canteen, stall and dish first",
    )
    args = parser.parse_args(argv)

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")

    with session_scope() as db:
        if args.clear:
            removed = clear_catalogue(db)
            print(
                "Cleared: "
                + ", ".join(f"{count} {name}" for name, count in removed.items())
            )
        summary = seed(db)
        if args.demo:
            summary.update(seed_demo_catalogue(db))
        if args.mock:
            from app.db.mock_data import seed_mock_catalogue

            summary.update(seed_mock_catalogue(db))

    print(
        "Seeded: "
        + ", ".join(f"{count} {name}" for name, count in summary.items())
        + " (already-present rows were left alone)"
    )
    if not args.demo and not args.mock:
        print("The catalogue is empty -- run `mise run seed:mock` for a test one.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
