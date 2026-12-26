"""Tests for the vendor queue, the ticket state machine and the cash rules."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, PermissionError_
from app.db.types import utcnow
from app.models.catalog import Canteen, MenuItem, Stall, StallHour
from app.models.order import NoShowEvent, Order, PickupSlot, Ticket
from app.models.user import User


def _catalogue(db: Session) -> tuple[Stall, MenuItem]:
    """A stall with one dish and opening hours all week."""
    canteen = Canteen(name_en="Hua-Ling", name_zh="華齡餐廳")
    db.add(canteen)
    db.flush()

    stall = Stall(canteen_id=canteen.id, name_en="Rice Bowls", name_zh="現炒飯")
    db.add(stall)
    db.flush()

    for weekday in range(7):
        db.add(
            StallHour(
                stall_id=stall.id,
                weekday=weekday,
                open_time="00:00",
                close_time="23:59",
            )
        )
    db.flush()

    item = MenuItem(
        stall_id=stall.id,
        name_en="Chicken Rice",
        name_zh="雞肉飯",
        price_twd=75,
        dietary_flags="[]",
        allergens="[]",
    )
    db.add(item)
    db.commit()
    db.refresh(stall)
    db.refresh(item)
    return stall, item


def _people(db: Session, stall: Stall | None = None) -> tuple[User, User]:
    """A vendor (attached to the stall) and a customer."""
    from app.models.user import StallMember

    vendor = User(email="chef@gapp.nthu.edu.tw", name="Chef", role="vendor")
    customer = User(email="student@gapp.nthu.edu.tw", name="Student", role="consumer")
    db.add_all([vendor, customer])
    db.flush()

    if stall is not None:
        db.add(StallMember(stall_id=stall.id, user_id=vendor.id, staff_role="owner"))

    db.commit()
    db.refresh(vendor)
    db.refresh(customer)
    return vendor, customer


def _order(
    client: TestClient,
    db: Session,
    stall: Stall,
    item: MenuItem,
    *,
    method: str = "cash",
    quantity: int = 1,
) -> dict:
    """Put a dish in the cart and check out."""
    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    client.post("/api/cart/items", json={"menu_item_id": item.id, "quantity": quantity})

    slots = client.get(f"/api/catalog/stalls/{stall.id}/slots").json()
    response = client.post(
        "/api/orders",
        json={"payment_method": method, "slot_ids": {str(stall.id): slots[0]["id"]}},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _sign_in_vendor(client: TestClient) -> None:
    response = client.post(
        "/api/auth/dev/login", json={"email": "chef@gapp.nthu.edu.tw", "role": "vendor"}
    )
    assert response.status_code == 204


# --- The queue ------------------------------------------------------------


def test_the_queue_shows_the_ticket(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    order = _order(client, db, stall, item)

    _sign_in_vendor(client)
    queue = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()
    assert len(queue) == 1
    ticket = queue[0]
    assert ticket["order_code"] == order["code"]
    assert ticket["status"] == "cash_due"
    assert ticket["pickup_label"]
    assert ticket["pickup_at"]
    assert ticket["items"][0]["name_en"] == "Chicken Rice"
    assert ticket["customer"]["name"] == "Student"


def test_a_consumer_cannot_see_the_queue(client: TestClient, db: Session) -> None:
    stall, _ = _catalogue(db)
    _people(db, stall)
    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    assert client.get("/api/vendor/queue").status_code == 403


# --- The state machine ----------------------------------------------------


def test_a_ticket_moves_forward(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    _sign_in_vendor(client)
    tickets = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()
    ticket_id = tickets[0]["id"]

    for status in ("cooking", "ready", "picked_up"):
        response = client.patch(f"/api/vendor/tickets/{ticket_id}/status", json={"status": status})
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status


def test_a_ticket_does_not_go_backwards(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    _sign_in_vendor(client)
    ticket_id = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()[0]["id"]

    client.patch(f"/api/vendor/tickets/{ticket_id}/status", json={"status": "cooking"})
    client.patch(f"/api/vendor/tickets/{ticket_id}/status", json={"status": "ready"})

    # Ready is the end of the road: it cannot go back to cooking.
    response = client.patch(f"/api/vendor/tickets/{ticket_id}/status", json={"status": "cooking"})
    assert response.status_code == 409


def test_a_picked_up_ticket_is_finished(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    _sign_in_vendor(client)
    ticket_id = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()[0]["id"]
    for status in ("cooking", "ready", "picked_up"):
        client.patch(f"/api/vendor/tickets/{ticket_id}/status", json={"status": status})

    response = client.patch(f"/api/vendor/tickets/{ticket_id}/status", json={"status": "cooking"})
    assert response.status_code == 409


def test_a_vendor_cannot_move_another_stalls_ticket(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    other = Stall(canteen_id=1, name_en="Other", name_zh="別家")
    db.add(other)
    db.commit()
    db.refresh(other)

    _sign_in_vendor(client)
    ticket_id = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()[0]["id"]
    response = client.patch(f"/api/vendor/tickets/{ticket_id}/status", json={"status": "cooking"})
    assert response.status_code == 200  # the vendor owns that stall

    # A ticket of a stall they do not work at is refused.
    foreign = Ticket(order_id=1, stall_id=other.id, status="cash_due")
    db.add(foreign)
    db.commit()
    db.refresh(foreign)
    response = client.patch(f"/api/vendor/tickets/{foreign.id}/status", json={"status": "cooking"})
    assert response.status_code == 403


# --- The no-show rules -----------------------------------------------------


def test_a_no_show_before_the_pickup_time_is_refused(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    _sign_in_vendor(client)
    ticket_id = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()[0]["id"]

    response = client.post(f"/api/vendor/tickets/{ticket_id}/no-show", json={"reason": "late"})
    assert response.status_code == 409
    assert "still collect" in response.json()["error"]["message"]


def test_a_no_show_after_the_pickup_time_is_allowed(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    # Move the pickup time into the past.
    slot = db.get(PickupSlot, db.query(Ticket).first().pickup_slot_id)
    slot.slot_start = utcnow() - timedelta(hours=3)
    db.commit()

    _sign_in_vendor(client)
    ticket_id = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()[0]["id"]

    response = client.post(f"/api/vendor/tickets/{ticket_id}/no-show", json={"reason": "late"})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "no_show"

    # The first one is a warning only.
    customer = db.query(User).filter_by(email="student@gapp.nthu.edu.tw").one()
    db.refresh(customer)
    assert customer.no_show_count == 1
    assert customer.cash_banned is False


def test_the_second_no_show_bans_cash(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)

    for _ in range(2):
        _order(client, db, stall, item)
        slot = db.get(PickupSlot, db.query(Ticket).order_by(Ticket.id.desc()).first().pickup_slot_id)
        slot.slot_start = utcnow() - timedelta(hours=3)
        db.commit()

        _sign_in_vendor(client)
        ticket_id = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()[-1]["id"]
        response = client.post(f"/api/vendor/tickets/{ticket_id}/no-show", json={"reason": "late"})
        assert response.status_code == 200, response.text

    customer = db.query(User).filter_by(email="student@gapp.nthu.edu.tw").one()
    db.refresh(customer)
    assert customer.no_show_count == 2
    assert customer.cash_banned is True


def test_only_a_cash_order_can_be_a_no_show(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    # Make it look like a LINE Pay order: paid, not cash due.
    ticket = db.query(Ticket).first()
    ticket.status = "paid"
    db.commit()

    _sign_in_vendor(client)
    ticket_id = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()[0]["id"]
    response = client.post(f"/api/vendor/tickets/{ticket_id}/no-show", json={"reason": "late"})
    assert response.status_code == 409
    assert "cash" in response.json()["error"]["message"].lower()


def test_the_administrator_can_revert_a_no_show(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    slot = db.get(PickupSlot, db.query(Ticket).first().pickup_slot_id)
    slot.slot_start = utcnow() - timedelta(hours=3)
    db.commit()

    _sign_in_vendor(client)
    ticket_id = client.get(f"/api/vendor/queue?stall_id={stall.id}").json()[0]["id"]
    client.post(f"/api/vendor/tickets/{ticket_id}/no-show", json={"reason": "late"})

    customer = db.query(User).filter_by(email="student@gapp.nthu.edu.tw").one()
    db.refresh(customer)
    assert customer.no_show_count == 1

    client.post("/api/auth/dev/login", json={"email": "boss@test.local", "role": "admin"})
    events = client.get("/api/admin/no-shows").json()
    assert len(events) == 1

    response = client.post(f"/api/admin/no-shows/{events[0]['id']}/revert")
    assert response.status_code == 200

    db.expire_all()
    customer = db.query(User).filter_by(email="student@gapp.nthu.edu.tw").one()
    assert customer.no_show_count == 0
    assert db.query(NoShowEvent).one().is_active is False


def test_the_queue_only_shows_paid_orders(client: TestClient, db: Session) -> None:
    """An unpaid order is not the kitchen's business yet."""
    _, item = _catalogue(db)
    stall = db.query(Stall).first()
    _people(db, stall)
    _sign_in_vendor(client)

    order = Order(
        code="OU-QUEUE001",
        user_id=1,
        canteen_id=stall.canteen_id,
        payment_method="linepay",
        payment_status="unpaid",
        status="pending_payment",
        subtotal_twd=75,
        options_total_twd=0,
        total_twd=75,
    )
    db.add(order)
    db.flush()
    db.add(Ticket(order_id=order.id, stall_id=stall.id, status="pending"))
    db.commit()

    assert client.get("/api/vendor/queue").json() == []

    # Once it is paid for, it shows up.
    ticket = db.query(Ticket).one()
    ticket.status = "paid"
    order.payment_status = "paid"
    db.commit()

    queue = client.get("/api/vendor/queue").json()
    assert len(queue) == 1
    assert queue[0]["order_code"] == "OU-QUEUE001"


def test_a_vendor_lands_on_the_orders(client: TestClient, db: Session) -> None:
    """Signing in takes a vendor to the queue, which is what they are there for."""
    from app.api.routers.auth import ROLE_HOME
    from app.services.auth import ROLE_VENDOR

    assert ROLE_HOME[ROLE_VENDOR] == "/vendor/queue"


def test_the_administrator_can_lift_the_cash_ban(client: TestClient, db: Session) -> None:
    _people(db)
    customer = db.query(User).filter_by(email="student@gapp.nthu.edu.tw").one()
    customer.cash_banned = True
    db.commit()

    client.post("/api/auth/dev/login", json={"email": "boss@test.local", "role": "admin"})
    response = client.post(f"/api/admin/users/{customer.id}/lift-cash-ban")
    assert response.status_code == 200

    db.expire_all()
    customer = db.query(User).filter_by(email="student@gapp.nthu.edu.tw").one()
    assert customer.cash_banned is False


# --- The cash rules -------------------------------------------------------


def test_only_one_unpaid_cash_order_at_a_time(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)
    _order(client, db, stall, item)

    # The first order is still waiting to be collected.
    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    client.post("/api/cart/items", json={"menu_item_id": item.id, "quantity": 1})
    slots = client.get(f"/api/catalog/stalls/{stall.id}/slots").json()
    response = client.post(
        "/api/orders",
        json={"payment_method": "cash", "slot_ids": {str(stall.id): slots[1]["id"]}},
    )
    assert response.status_code == 409
    assert "cash order" in response.json()["error"]["message"]


def test_a_cash_order_over_the_cap_is_refused(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)

    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    client.post("/api/cart/items", json={"menu_item_id": item.id, "quantity": 20})  # 20 x 75
    slots = client.get(f"/api/catalog/stalls/{stall.id}/slots").json()
    response = client.post(
        "/api/orders",
        json={"payment_method": "cash", "slot_ids": {str(stall.id): slots[0]["id"]}},
    )
    assert response.status_code == 409
    assert "limit" in response.json()["error"]["message"].lower()


def test_a_banned_customer_cannot_pay_cash(client: TestClient, db: Session) -> None:
    stall, item = _catalogue(db)
    _people(db, stall)

    customer = db.query(User).filter_by(email="student@gapp.nthu.edu.tw").one()
    customer.cash_banned = True
    db.commit()

    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    client.post("/api/cart/items", json={"menu_item_id": item.id, "quantity": 1})
    slots = client.get(f"/api/catalog/stalls/{stall.id}/slots").json()
    response = client.post(
        "/api/orders",
        json={"payment_method": "cash", "slot_ids": {str(stall.id): slots[0]["id"]}},
    )
    assert response.status_code == 403
    assert "cash" in response.json()["error"]["message"].lower()

    # The account is not closed: LINE Pay still works.
    client.post("/api/cart/items", json={"menu_item_id": item.id, "quantity": 1})
    assert client.get("/api/cart").status_code == 200
