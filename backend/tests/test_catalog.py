"""Tests for the public catalogue API."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.jsonio import dumps_list
from app.models.catalog import (
    Canteen,
    MenuCategory,
    MenuItem,
    OptionChoice,
    OptionGroup,
    Stall,
    StallHour,
)
from app.services.catalog import TAIPEI, is_open


def _make_stall(
    db: Session,
    *,
    name: str = "Fresh Rice Bowls",
    price: int = 75,
    flags: list[str] | None = None,
    allergens: list[str] | None = None,
    available: bool = True,
    hidden: bool = False,
    with_options: bool = True,
) -> Stall:
    """A stall with one dish, for the catalogue tests."""
    canteen = Canteen(name_en="Hua-Ling", name_zh="華齡餐廳")
    db.add(canteen)
    db.flush()

    stall = Stall(canteen_id=canteen.id, name_en=name, name_zh="現炒飯")
    db.add(stall)
    db.flush()

    category = MenuCategory(stall_id=stall.id, name_en="Dishes", name_zh="餐點")
    db.add(category)
    db.flush()

    item = MenuItem(
        stall_id=stall.id,
        category_id=category.id,
        name_en="Chicken Rice",
        name_zh="雞肉飯",
        price_twd=price,
        stock_qty=None,
        is_available=available,
        is_hidden=hidden,
        dietary_flags=dumps_list(["veg"] if flags is None else flags),
        allergens=dumps_list(["soy"] if allergens is None else allergens),
    )
    db.add(item)
    db.flush()

    if with_options:
        group = OptionGroup(
            menu_item_id=item.id,
            name_en="Spice",
            name_zh="辣度",
            selection_type="single",
            is_required=True,
            min_selections=1,
            max_selections=1,
        )
        db.add(group)
        db.flush()
        db.add(
            OptionChoice(
                option_group_id=group.id,
                name_en="Mild",
                name_zh="微辣",
                price_delta_twd=0,
                is_default=True,
            )
        )
    db.commit()
    db.refresh(stall)
    return stall


# --- Opening hours --------------------------------------------------------


def test_stall_is_open_inside_its_hours() -> None:
    stall = Stall(canteen_id=1, name_en="A", name_zh="A")
    hours = [StallHour(stall_id=1, weekday=2, open_time="11:00", close_time="14:00")]
    wednesday_noon = datetime(2026, 12, 23, 12, 0, tzinfo=TAIPEI)
    assert is_open(stall, hours, wednesday_noon) is True


def test_stall_is_closed_outside_its_hours() -> None:
    stall = Stall(canteen_id=1, name_en="A", name_zh="A")
    hours = [StallHour(stall_id=1, weekday=2, open_time="11:00", close_time="14:00")]
    wednesday_evening = datetime(2026, 12, 23, 19, 0, tzinfo=TAIPEI)
    assert is_open(stall, hours, wednesday_evening) is False


def test_paused_stall_is_never_open() -> None:
    stall = Stall(canteen_id=1, name_en="A", name_zh="A", pause_orders=True)
    hours = [StallHour(stall_id=1, weekday=2, open_time="00:00", close_time="23:59")]
    wednesday_noon = datetime(2026, 12, 23, 12, 0, tzinfo=TAIPEI)
    assert is_open(stall, hours, wednesday_noon) is False


# --- Reading --------------------------------------------------------------


def test_canteens_include_their_stalls(client: TestClient, db: Session) -> None:
    _make_stall(db)
    body = client.get("/api/catalog/canteens").json()
    assert len(body) == 1
    assert body[0]["name_en"] == "Hua-Ling"
    assert body[0]["stalls"][0]["name_en"] == "Fresh Rice Bowls"
    assert "is_open" in body[0]["stalls"][0]


def test_menu_groups_items_by_category(client: TestClient, db: Session) -> None:
    stall = _make_stall(db)
    body = client.get(f"/api/catalog/stalls/{stall.id}/menu").json()
    assert len(body) == 1
    assert body[0]["name_en"] == "Dishes"
    item = body[0]["items"][0]
    assert item["name_en"] == "Chicken Rice"
    assert item["price_twd"] == 75
    assert item["dietary_flags"] == ["veg"]
    assert item["option_groups"][0]["name_en"] == "Spice"
    assert item["option_groups"][0]["choices"][0]["name_en"] == "Mild"


def test_hidden_items_are_not_public(client: TestClient, db: Session) -> None:
    stall = _make_stall(db, hidden=True)
    body = client.get(f"/api/catalog/stalls/{stall.id}/menu").json()
    assert body == []


def test_sold_out_items_are_still_listed(client: TestClient, db: Session) -> None:
    """A sold-out dish stays on the menu -- it is just marked as sold out."""
    stall = _make_stall(db, available=False)
    body = client.get(f"/api/catalog/stalls/{stall.id}/menu").json()
    assert len(body[0]["items"]) == 1
    assert body[0]["items"][0]["is_available"] is False


def test_available_only_filter_hides_sold_out_items(
    client: TestClient, db: Session
) -> None:
    stall = _make_stall(db, available=False)
    body = client.get(f"/api/catalog/stalls/{stall.id}/menu?available_only=true").json()
    assert body == []


def test_dietary_filter(client: TestClient, db: Session) -> None:
    veg_stall = _make_stall(db, name="Veg Stall", flags=["veg"])
    _make_stall(db, name="Meat Stall", flags=[])

    body = client.get("/api/catalog/canteens").json()
    all_stalls = {s["id"] for c in body for s in c["stalls"]}

    menu = client.get(f"/api/catalog/stalls/{veg_stall.id}/menu?dietary=veg").json()
    assert menu[0]["items"][0]["dietary_flags"] == ["veg"]
    assert veg_stall.id in all_stalls


def test_allergen_exclusion(client: TestClient, db: Session) -> None:
    stall = _make_stall(db, allergens=["peanut"])
    body = client.get(
        f"/api/catalog/stalls/{stall.id}/menu?exclude_allergens=peanut"
    ).json()
    assert body == []


def test_search_finds_a_dish(client: TestClient, db: Session) -> None:
    _make_stall(db)
    hits = client.get("/api/catalog/search?q=chicken").json()
    assert len(hits) == 1
    assert hits[0]["name_en"] == "Chicken Rice"
    assert hits[0]["stall_name_en"] == "Fresh Rice Bowls"


def test_search_does_not_return_hidden_dishes(client: TestClient, db: Session) -> None:
    _make_stall(db, hidden=True)
    assert client.get("/api/catalog/search?q=chicken").json() == []


def test_unknown_stall_is_a_404(client: TestClient) -> None:
    response = client.get("/api/catalog/stalls/999/menu")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_catalogue_needs_no_session(client: TestClient) -> None:
    """Browsing is public -- nobody has to sign in to look at the menu."""
    assert client.get("/api/catalog/canteens").status_code == 200
    assert client.get("/api/catalog/filters").status_code == 200
