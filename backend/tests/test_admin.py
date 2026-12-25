"""Tests for the administrator's catalogue and vendor accounts."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.catalog import Canteen, MenuItem, Stall
from app.models.order import Order, Ticket
from app.models.user import User, VendorApplication


def _catalogue(db: Session) -> tuple[Canteen, Stall, Stall]:
    """A canteen with two stalls."""
    canteen = Canteen(name_en="Xiao Chi Bu", name_zh="小吃部")
    db.add(canteen)
    db.flush()

    first = Stall(canteen_id=canteen.id, name_en="Snacks", name_zh="小食")
    second = Stall(canteen_id=canteen.id, name_en="Drinks", name_zh="飲料")
    db.add_all([first, second])
    db.commit()
    db.refresh(canteen)
    db.refresh(first)
    db.refresh(second)
    return canteen, first, second


def _admin(client: TestClient) -> None:
    client.post(
        "/api/auth/dev/login", json={"email": "boss@test.local", "role": "admin"}
    )


def _consumer(client: TestClient) -> None:
    client.post(
        "/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw", "role": "consumer"}
    )


# --- The vendor accounts --------------------------------------------------


def test_the_admin_adds_a_vendor_account(client: TestClient, db: Session) -> None:
    _, snacks, _ = _catalogue(db)
    _admin(client)

    response = client.post(
        "/api/admin/vendor-accounts",
        json={"email": "Chef@Example.com", "stall_id": snacks.id},
    )
    assert response.status_code == 201
    assert response.json()["email"] == "chef@example.com"
    assert response.json()["stall_id"] == snacks.id


def test_the_same_address_cannot_be_added_twice(client: TestClient, db: Session) -> None:
    _, snacks, _ = _catalogue(db)
    _admin(client)

    client.post("/api/admin/vendor-accounts", json={"email": "chef@example.com", "stall_id": snacks.id})
    response = client.post(
        "/api/admin/vendor-accounts", json={"email": "chef@example.com", "stall_id": snacks.id}
    )
    assert response.status_code == 409


def test_a_vendor_is_moved_to_another_stall(client: TestClient, db: Session) -> None:
    _, snacks, drinks = _catalogue(db)
    _admin(client)

    created = client.post(
        "/api/admin/vendor-accounts", json={"email": "chef@example.com", "stall_id": snacks.id}
    ).json()

    response = client.patch(
        f"/api/admin/vendor-accounts/{created['id']}", json={"stall_id": drinks.id}
    )
    assert response.status_code == 200
    assert response.json()["stall_id"] == drinks.id

    listed = client.get("/api/admin/vendor-accounts").json()
    assert listed[0]["stall_id"] == drinks.id


def test_a_vendor_account_can_be_deleted(client: TestClient, db: Session) -> None:
    _, snacks, _ = _catalogue(db)
    _admin(client)

    created = client.post(
        "/api/admin/vendor-accounts", json={"email": "chef@example.com", "stall_id": snacks.id}
    ).json()

    assert client.delete(f"/api/admin/vendor-accounts/{created['id']}").status_code == 204
    assert client.get("/api/admin/vendor-accounts").json() == []
    assert db.query(VendorApplication).count() == 0


def test_a_vendor_sees_the_stall_they_were_assigned(client: TestClient, db: Session) -> None:
    _, snacks, drinks = _catalogue(db)
    _admin(client)
    client.post(
        "/api/admin/vendor-accounts", json={"email": "chef@example.com", "stall_id": snacks.id}
    )

    client.post("/api/auth/dev/login", json={"email": "chef@example.com", "role": "vendor"})
    stalls = client.get("/api/vendor/stalls").json()
    assert [stall["id"] for stall in stalls] == [snacks.id]


# --- The stalls -----------------------------------------------------------


def test_a_stall_can_be_hidden_from_the_customers(client: TestClient, db: Session) -> None:
    _, snacks, drinks = _catalogue(db)
    _admin(client)

    assert client.patch(f"/api/admin/stalls/{snacks.id}", json={"hidden": True}).status_code == 200

    # The customers do not see it any more...
    _consumer(client)
    canteens = client.get("/api/catalog/canteens").json()
    listed = {stall["id"] for stall in canteens[0]["stalls"]}
    assert snacks.id not in listed
    assert drinks.id in listed
    assert client.get(f"/api/catalog/stalls/{snacks.id}/menu").status_code == 404

    # ... but the administrator still does.
    _admin(client)
    admin_canteens = client.get("/api/admin/canteens").json()
    hidden = next(
        stall for stall in admin_canteens[0]["stalls"] if stall["id"] == snacks.id
    )
    assert hidden["hidden"] is True
    assert client.get(f"/api/admin/stalls/{snacks.id}/menu").status_code == 200


def test_a_stall_with_orders_cannot_be_deleted(client: TestClient, db: Session) -> None:
    _, snacks, _ = _catalogue(db)
    _admin(client)

    order = Order(
        code="OU-TEST0001",
        user_id=1,
        canteen_id=snacks.canteen_id,
        payment_method="cash",
        payment_status="cash_due",
        status="confirmed",
        subtotal_twd=100,
        options_total_twd=0,
        total_twd=100,
    )
    db.add(order)
    db.flush()
    db.add(Ticket(order_id=order.id, stall_id=snacks.id, status="cash_due"))
    db.commit()

    response = client.delete(f"/api/admin/stalls/{snacks.id}")
    assert response.status_code == 409
    assert "orders" in response.json()["error"]["message"]


def test_an_empty_stall_can_be_deleted(client: TestClient, db: Session) -> None:
    _, snacks, _ = _catalogue(db)
    _admin(client)

    assert client.delete(f"/api/admin/stalls/{snacks.id}").status_code == 204

    # The stall is gone from the administrator's list too.
    listed = client.get("/api/admin/canteens").json()
    assert all(stall["id"] != snacks.id for stall in listed[0]["stalls"])


def test_the_canteens_cannot_be_added_or_removed(client: TestClient, db: Session) -> None:
    """NTHU has three canteens; they are fixed."""
    _admin(client)

    assert client.post("/api/admin/canteens", json={"name_en": "X", "name_zh": "X"}).status_code == 405
    assert client.delete("/api/admin/canteens/1").status_code == 405


def test_a_consumer_cannot_reach_the_admin(client: TestClient, db: Session) -> None:
    _consumer(client)
    assert client.get("/api/admin/vendor-accounts").status_code == 403
    assert client.get("/api/admin/canteens").status_code == 403
