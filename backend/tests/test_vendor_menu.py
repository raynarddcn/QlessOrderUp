"""Tests for the vendor menu management API."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.catalog import Canteen, MenuCategory, MenuItem, Stall
from app.models.user import StallMember, User, VendorApplication


def _make_vendor(db: Session, email: str = "chef@gapp.nthu.edu.tw") -> User:
    """A vendor account with one stall to manage."""
    canteen = Canteen(name_en="Hua-Ling", name_zh="華齡餐廳")
    db.add(canteen)
    db.flush()

    stall = Stall(canteen_id=canteen.id, name_en="Fresh Rice Bowls", name_zh="現炒飯")
    db.add(stall)
    db.flush()

    user = User(email=email, name="Chef", role="vendor", email_verified=True)
    db.add(user)
    db.flush()

    db.add(StallMember(stall_id=stall.id, user_id=user.id, staff_role="owner"))
    db.add(
        VendorApplication(email=email, status="approved", stall_id=stall.id)
    )
    db.commit()
    db.refresh(user)
    db.refresh(stall)
    return user


def _sign_in(client: TestClient, email: str, role: str = "vendor") -> None:
    response = client.post("/api/auth/dev/login", json={"email": email, "role": role})
    assert response.status_code == 204


def _add_item(db: Session, stall: Stall, name: str = "Chicken Rice") -> MenuItem:
    category = MenuCategory(stall_id=stall.id, name_en="Dishes", name_zh="餐點")
    db.add(category)
    db.flush()
    item = MenuItem(
        stall_id=stall.id,
        category_id=category.id,
        name_en=name,
        name_zh="雞肉飯",
        price_twd=75,
        dietary_flags="[]",
        allergens="[]",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


# --- Access ---------------------------------------------------------------


def test_vendor_needs_a_session(client: TestClient) -> None:
    response = client.get("/api/vendor/stalls")
    assert response.status_code == 401


def test_consumer_cannot_manage_a_menu(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    _sign_in(client, "student@gapp.nthu.edu.tw", role="consumer")
    assert client.get("/api/vendor/stalls").status_code == 403


def test_vendor_sees_only_their_own_stalls(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    _sign_in(client, "chef@gapp.nthu.edu.tw")
    stalls = client.get("/api/vendor/stalls").json()
    assert len(stalls) == 1
    assert stalls[0]["name_en"] == "Fresh Rice Bowls"


def test_vendor_cannot_touch_another_vendors_stall(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    other = Stall(canteen_id=1, name_en="Other Stall", name_zh="別家")
    db.add(other)
    db.commit()
    db.refresh(other)

    response = client.get(f"/api/vendor/menu?stall_id={other.id}")
    assert response.status_code == 403


# --- Dishes ---------------------------------------------------------------


def test_vendor_can_add_a_dish(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    _sign_in(client, "chef@gapp.nthu.edu.tw")
    stall_id = client.get("/api/vendor/stalls").json()[0]["id"]

    response = client.post(
        "/api/vendor/menu-items",
        json={
            "stall_id": stall_id,
            "name_en": "Braised Pork Rice",
            "name_zh": "滷肉飯",
            "price_twd": 80,
            "dietary_flags": [],
            "allergens": ["soy"],
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["name_en"] == "Braised Pork Rice"
    assert body["price_twd"] == 80
    assert body["is_available"] is True


def test_vendor_can_change_the_price(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    response = client.patch(f"/api/vendor/menu-items/{item.id}", json={"price_twd": 88})
    assert response.status_code == 200
    assert response.json()["price_twd"] == 88


def test_price_cannot_be_negative(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    response = client.patch(f"/api/vendor/menu-items/{item.id}", json={"price_twd": -5})
    assert response.status_code == 422


def test_sold_out_toggle(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    response = client.post(
        f"/api/vendor/menu-items/{item.id}/availability", json={"is_available": False}
    )
    assert response.status_code == 200
    assert response.json()["is_available"] is False

    # ... and it shows up as sold out in the public menu straight away.
    public = client.get(f"/api/catalog/stalls/{item.stall_id}/menu").json()
    assert public[0]["items"][0]["is_available"] is False


def test_hiding_a_dish_removes_it_from_the_public_menu(
    client: TestClient, db: Session
) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    response = client.post(
        f"/api/vendor/menu-items/{item.id}/visibility", json={"is_hidden": True}
    )
    assert response.status_code == 200
    assert response.json()["is_hidden"] is True

    assert client.get(f"/api/catalog/stalls/{item.stall_id}/menu").json() == []
    # ... but the vendor still sees it, so it can be brought back.
    vendor_menu = client.get(f"/api/vendor/menu?stall_id={item.stall_id}").json()
    assert vendor_menu[0]["items"][0]["is_hidden"] is True


def test_restoring_a_dish_brings_it_back(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    client.post(f"/api/vendor/menu-items/{item.id}/visibility", json={"is_hidden": True})
    client.post(f"/api/vendor/menu-items/{item.id}/visibility", json={"is_hidden": False})

    public = client.get(f"/api/catalog/stalls/{item.stall_id}/menu").json()
    assert len(public[0]["items"]) == 1


# --- Option groups --------------------------------------------------------


def test_vendor_can_add_an_option_group(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    response = client.post(
        f"/api/vendor/menu-items/{item.id}/option-groups",
        json={
            "menu_item_id": item.id,
            "name_en": "Size",
            "name_zh": "份量",
            "selection_type": "single",
            "is_required": True,
            "min_selections": 1,
            "max_selections": 1,
        },
    )
    assert response.status_code == 201
    assert response.json()["name_en"] == "Size"


def test_a_single_choice_group_may_only_allow_one_choice(
    client: TestClient, db: Session
) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    response = client.post(
        f"/api/vendor/menu-items/{item.id}/option-groups",
        json={
            "menu_item_id": item.id,
            "name_en": "Size",
            "name_zh": "份量",
            "selection_type": "single",
            "max_selections": 3,
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_a_required_group_needs_a_minimum_of_one(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    response = client.post(
        f"/api/vendor/menu-items/{item.id}/option-groups",
        json={
            "menu_item_id": item.id,
            "name_en": "Spice",
            "name_zh": "辣度",
            "selection_type": "single",
            "is_required": True,
            "min_selections": 0,
            "max_selections": 1,
        },
    )
    assert response.status_code == 422


def test_vendor_can_add_a_choice(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    group = client.post(
        f"/api/vendor/menu-items/{item.id}/option-groups",
        json={
            "menu_item_id": item.id,
            "name_en": "Add-ons",
            "name_zh": "加料",
            "selection_type": "multiple",
            "max_selections": 5,
        },
    ).json()

    response = client.post(
        f"/api/vendor/option-groups/{group['id']}/choices",
        json={"name_en": "Fried Egg", "name_zh": "加蛋", "price_delta_twd": 15},
    )
    assert response.status_code == 201
    assert response.json()["price_delta_twd"] == 15


def test_deleting_an_option_group_removes_its_choices(
    client: TestClient, db: Session
) -> None:
    _make_vendor(db)
    item = _add_item(db, db.get(Stall, 1))
    _sign_in(client, "chef@gapp.nthu.edu.tw")

    group = client.post(
        f"/api/vendor/menu-items/{item.id}/option-groups",
        json={
            "menu_item_id": item.id,
            "name_en": "Spice",
            "name_zh": "辣度",
            "selection_type": "single",
            "max_selections": 1,
        },
    ).json()
    client.post(
        f"/api/vendor/option-groups/{group['id']}/choices",
        json={"name_en": "Hot", "name_zh": "特辣"},
    )

    assert client.delete(f"/api/vendor/option-groups/{group['id']}").status_code == 204

    public = client.get(f"/api/catalog/stalls/{item.stall_id}/menu").json()
    assert public[0]["items"][0]["option_groups"] == []


# --- Stall settings -------------------------------------------------------


def test_vendor_can_pause_orders(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    _sign_in(client, "chef@gapp.nthu.edu.tw")
    stall_id = client.get("/api/vendor/stalls").json()[0]["id"]

    response = client.patch(
        f"/api/vendor/stalls/{stall_id}", json={"pause_orders": True}
    )
    assert response.status_code == 200
    assert response.json()["pause_orders"] is True

    # A paused stall no longer counts as open.
    canteens = client.get("/api/catalog/canteens").json()
    assert canteens[0]["stalls"][0]["is_open"] is False


def test_vendor_can_set_opening_hours(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    _sign_in(client, "chef@gapp.nthu.edu.tw")
    stall_id = client.get("/api/vendor/stalls").json()[0]["id"]

    response = client.patch(
        f"/api/vendor/stalls/{stall_id}",
        json={
            "hours": [
                {
                    "weekday": 0,
                    "open_time": "11:30",
                    "close_time": "13:30",
                    "is_closed": False,
                }
            ]
        },
    )
    assert response.status_code == 200

    stall = client.get(f"/api/catalog/stalls/{stall_id}").json()
    assert stall["hours"][0]["open_time"] == "11:30"


def test_bad_opening_hours_are_rejected(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    _sign_in(client, "chef@gapp.nthu.edu.tw")
    stall_id = client.get("/api/vendor/stalls").json()[0]["id"]

    response = client.patch(
        f"/api/vendor/stalls/{stall_id}",
        json={"hours": [{"weekday": 9, "open_time": "11:00", "close_time": "14:00"}]},
    )
    assert response.status_code == 422
