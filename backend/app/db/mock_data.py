"""A small, realistic catalogue for testing the customer flow.

This is the fixture the developers use to try the whole journey -- browse,
add a dish with options, pick a pickup time, pay, and read the receipt --
without waiting for the real canteen data.

It is deliberately small: two canteens, two stalls each, and a handful of
dishes with option groups. ``mise run seed:mock`` puts it in place.
"""

from __future__ import annotations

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

#: The three canteens NTHU has. They are fixed -- the administrator works
#: with the stalls inside them, not with the canteens themselves.
#: (name_en, name_zh, description_en, description_zh)
MOCK_CANTEENS = [
    (
        "Xiao Chi Bu",
        "小吃部",
        "The snack counter -- fast food and drinks.",
        "小吃部 -- 快餐與飲料。",
    ),
    (
        "Shui Mu",
        "水木",
        "The canteen by the water and the trees.",
        "水木 -- 依水而建的餐廳。",
    ),
    (
        "Feng Yun",
        "風雲樓",
        "The canteen by the sports field.",
        "風雲樓 -- 田徑場旁的餐廳。",
    ),
]

#: The stalls of each canteen, with the dishes on their menu.
#:
#: A dish is (name_en, name_zh, price, stock, dietary_flags, allergens).
#: ``stock`` of None means "unlimited"; a number shows up as "3 left".
MOCK_STALLS: dict[str, list[tuple[str, str, list[tuple]]]] = {
    "小吃部": [
        (
            "Snacks",
            "小食",
            [
                ("Fried Chicken Cutlet", "炸雞排", 60, None, [], ["gluten", "soy"]),
                ("Vegetable Cutlet", "炸蔬菜", 55, None, ["veg"], ["gluten"]),
                ("Cheese Corn Dog", "起司熱狗", 45, None, [], ["gluten", "dairy"]),
            ],
        ),
        (
            "Drinks",
            "飲料",
            [
                ("Bubble Tea (Large)", "珍珠奶茶 (大杯)", 60, None, ["veg"], []),
                ("Iced Black Tea", "冰紅茶", 40, None, ["veg"], []),
                ("Soy Milk", "豆漿", 35, None, ["veg"], ["soy"]),
            ],
        ),
    ],
    "水木": [
        (
            "Fresh Rice Bowls",
            "現炒飯",
            [
                ("Chicken Rice", "雞肉飯", 75, None, [], ["soy"]),
                ("Braised Pork Rice", "滷肉飯", 85, None, [], ["soy"]),
                ("Vegetable Rice", "素食飯", 70, 5, ["veg"], []),
                ("Tomato Egg Rice", "番茄蛋飯", 70, None, ["veg"], ["egg"]),
            ],
        ),
        (
            "Noodles & Soups",
            "麵食與湯品",
            [
                ("Beef Noodle Soup", "牛肉麵", 95, None, [], ["gluten", "soy"]),
                ("Vegetable Noodles", "素炒麵", 80, None, ["veg"], ["gluten", "soy"]),
                ("Hot and Sour Soup", "酸辣湯", 45, None, ["veg"], ["egg", "soy"]),
            ],
        ),
    ],
    "風雲樓": [
        (
            "Hot Pot",
            "鍋物",
            [
                ("Shabu Shabu", "涮涮鍋", 180, None, [], ["soy"]),
                ("Steak Bowl", "牛排飯", 165, None, [], ["soy"]),
            ],
        ),
        (
            "Sandwiches",
            "三明治",
            [
                ("Chicken Sandwich", "雞肉三明治", 70, None, [], ["gluten", "soy", "egg"]),
                ("Ham and Cheese Sandwich", "火腿起司三明治", 85, 3, [], ["gluten", "dairy", "soy"]),
                ("Tofu Sandwich", "素食三明治", 65, None, ["veg"], ["gluten", "soy"]),
            ],
        ),
    ],
}

#: The option groups every mock dish gets.
SPICE = ("Spice", "辣度", [("None", "不辣", 0), ("Mild", "微辣", 0), ("Hot", "特辣", 0)])
SIZE = ("Size", "份量", [("Regular", "一般", 0), ("Large", "大份", 10)])
ADDONS = (
    "Add-ons",
    "加料",
    [("Fried Egg", "加蛋", 15), ("Extra Rice", "加飯", 10), ("Extra Vegetables", "加青菜", 15)],
)
LEAVE_OUT = ("Leave out", "不要", [("Cilantro", "不要香菜", 0), ("Scallion", "不要蔥", 0)])

#: The opening hours of the mock stalls.
#:
#: The demo fixture is open **every day, all day**: the flow has to be
#: tryable at any hour, not only between lunch and dinner. A real stall gets
#: its hours from the vendor (see the administrator's default of Monday to
#: Friday, 11:00-14:00).
OPEN_TIME = "00:00"
CLOSE_TIME = "23:59"


def _add_option_groups(db: Session, item: MenuItem) -> None:
    """Attach the standard option groups to a dish."""
    for index, (name_en, name_zh, choices) in enumerate([SPICE, SIZE, ADDONS, LEAVE_OUT]):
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


def seed_mock_catalogue(db: Session) -> dict:
    """Insert the mock catalogue. Returns a summary."""
    summary = {"canteens": 0, "stalls": 0, "menu_items": 0}

    for index, (name_en, name_zh, desc_en, desc_zh) in enumerate(MOCK_CANTEENS):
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

        for stall_en, stall_zh, dishes in MOCK_STALLS.get(name_zh, []):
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

                for weekday in range(7):  # every day
                    db.add(
                        StallHour(
                            stall_id=stall.id,
                            weekday=weekday,
                            open_time=OPEN_TIME,
                            close_time=CLOSE_TIME,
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

            for name_en, name_zh, price, stock, flags, allergens in dishes:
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
                    stock_qty=stock,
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
