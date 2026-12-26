"""Tests for the group orders (團購).

Two modes are covered: everybody pays for their own share, and the host
pays for everybody. The deadline, the share split and the "paid me back"
tick are the rules that matter.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.timezone import local_now
from app.models.catalog import Canteen, MenuItem, Stall, StallHour
from app.models.group import GroupOrder, GroupParticipant
from app.models.order import Cart, Hold, Order, PickupSlot, Ticket
from app.models.user import User


def _make_catalogue(db: Session) -> tuple[MenuItem, MenuItem]:
    """Two stalls in one canteen, each with one dish."""
    canteen = Canteen(name_en="Shui Mu", name_zh="水木")
    db.add(canteen)
    db.flush()

    first = Stall(canteen_id=canteen.id, name_en="Rice Bowls", name_zh="飯")
    second = Stall(canteen_id=canteen.id, name_en="Drinks", name_zh="飲料")
    db.add_all([first, second])
    db.flush()

    for stall in (first, second):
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

    rice = MenuItem(
        stall_id=first.id,
        name_en="Chicken Rice",
        name_zh="雞肉飯",
        price_twd=75,
        dietary_flags="[]",
        allergens="[]",
    )
    drink = MenuItem(
        stall_id=second.id,
        name_en="Bubble Tea",
        name_zh="珍珠奶茶",
        price_twd=55,
        dietary_flags="[]",
        allergens="[]",
    )
    db.add_all([rice, drink])
    db.commit()
    db.refresh(rice)
    db.refresh(drink)
    return rice, drink


def _user(db: Session, email: str, name: str = "Student") -> User:
    user = User(email=email, name=name, role="consumer")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _sign_in(client: TestClient, email: str) -> None:
    response = client.post("/api/auth/dev/login", json={"email": email})
    assert response.status_code == 204


def _slot(db: Session, stall_id: int) -> PickupSlot:
    """A pickup slot for the stall, an hour from now."""
    from app.models.order import PickupSlot as Slot

    slot = Slot(
        stall_id=stall_id,
        slot_start=local_now().replace(second=0, microsecond=0) + timedelta(hours=1),
        capacity=20,
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


@pytest.fixture()
def fake_linepay(monkeypatch):
    """A LINE Pay that always says yes."""
    from app.services import payment as payment_service

    class FakeClient:
        configured = True

        def request_payment(self, **kwargs):
            return {
                "transactionId": "tx-123",
                "paymentUrl": {"web": "https://sandbox.example/pay"},
            }

        def confirm_payment(self, transaction_id, amount):
            return {"transactionId": transaction_id, "amount": amount, "status": "SUCCESS"}

    monkeypatch.setattr(payment_service, "LinePayClient", FakeClient)
    return FakeClient


# --- Creating and joining -------------------------------------------------


def test_the_host_starts_a_group(client: TestClient, db: Session) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw", "Host")
    _sign_in(client, "host@gapp.nthu.edu.tw")

    slot = _slot(db, rice.stall_id)
    response = client.post("/api/groups", json={"pickup_slot_id": slot.id})
    assert response.status_code == 201

    body = response.json()
    assert body["mode"] == "individual"
    assert body["is_host"] is True
    assert body["is_member"] is True
    assert len(body["members"]) == 1
    assert body["stall_name_en"] == "Rice Bowls"
    assert body["canteen_name_en"] == "Shui Mu"


def test_the_deadline_is_at_least_fifteen_minutes_before_the_pickup(
    client: TestClient, db: Session
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")

    slot = _slot(db, rice.stall_id)
    # Ten minutes before the pickup is too late: the group would close
    # after the kitchen has to start.
    response = client.post(
        "/api/groups",
        json={"pickup_slot_id": slot.id, "lead_minutes": 10},
    )
    assert response.status_code == 422  # the schema refuses it


def test_a_group_may_close_earlier_than_the_pickup(
    client: TestClient, db: Session
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")

    slot = _slot(db, rice.stall_id)
    response = client.post(
        "/api/groups", json={"pickup_slot_id": slot.id, "lead_minutes": 30}
    )
    assert response.status_code == 201

    group = db.query(GroupOrder).one()
    assert group.deadline_at == slot.slot_start - timedelta(minutes=30)


def test_another_member_joins_the_group(client: TestClient, db: Session) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw", "Host")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    _user(db, "friend@gapp.nthu.edu.tw", "Friend")
    _sign_in(client, "friend@gapp.nthu.edu.tw")
    response = client.post(f"/api/groups/{code}/join")
    assert response.status_code == 200
    body = response.json()
    assert body["is_member"] is True
    assert body["member_count"] == 2
    names = {member["name"] for member in body["members"]}
    assert names == {"Host", "Friend"}


def test_the_groups_of_a_member_are_listed(client: TestClient, db: Session) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    client.post("/api/groups", json={"pickup_slot_id": slot.id})

    response = client.get("/api/groups")
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_a_member_who_has_paid_cannot_leave(client: TestClient, db: Session) -> None:
    """The stall is cooking their food, and there are no refunds."""
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    group = db.query(GroupOrder).filter(GroupOrder.join_code == code).one()
    participant = db.query(GroupParticipant).filter(
        GroupParticipant.group_id == group.id
    ).one()
    participant.status = "paid"
    db.commit()

    response = client.post(f"/api/groups/{code}/leave")
    assert response.status_code == 409
    assert "already paid" in response.json()["error"]["message"]


# --- The group cart -------------------------------------------------------


def test_a_dish_goes_into_the_group_and_not_into_the_own_basket(
    client: TestClient, db: Session
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    response = client.post(
        f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 2}
    )
    assert response.status_code == 201
    assert response.json()["total_twd"] == 150

    # The ordinary cart is still empty.
    own = client.get("/api/cart").json()
    assert own["items"] == []

    group_cart = client.get(f"/api/groups/{code}/cart").json()
    assert group_cart["total_twd"] == 150


def test_only_the_groups_own_stall_can_be_ordered(client: TestClient, db: Session) -> None:
    rice, drink = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    response = client.post(
        f"/api/groups/{code}/cart/items", json={"menu_item_id": drink.id, "quantity": 1}
    )
    assert response.status_code == 409
    assert "stall" in response.json()["error"]["message"]


def test_the_price_of_a_group_dish_is_computed_on_the_server(
    client: TestClient, db: Session
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    response = client.post(
        f"/api/groups/{code}/cart/items",
        json={"menu_item_id": rice.id, "quantity": 1, "price_twd": 1},
    )
    assert response.status_code == 201
    assert response.json()["total_twd"] == 75


# --- Paying ---------------------------------------------------------------


def test_a_member_pays_for_their_own_share(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    response = client.post(f"/api/groups/{code}/checkout")
    assert response.status_code == 200
    body = response.json()
    assert body["total_twd"] == 75
    assert body["payment_url"] == "https://sandbox.example/pay"

    # The order belongs to the group.
    order = db.query(Order).one()
    assert order.group_id is not None
    assert order.payment_method == "linepay"


def test_a_paid_group_order_marks_the_member_as_paid(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    checkout = client.post(f"/api/groups/{code}/checkout").json()

    # The customer comes back from LINE Pay.
    client.get(f"/api/payments/linepay/confirm?orderId={checkout['code']}")

    view = client.get(f"/api/groups/{code}").json()
    assert view["members"][0]["status"] == "paid"
    assert view["members"][0]["share_twd"] == 75
    assert view["members"][0]["paid_at"]


def test_the_host_pays_for_everybody(client: TestClient, db: Session, fake_linepay) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw", "Host")
    _user(db, "friend@gapp.nthu.edu.tw", "Friend")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post(
        "/api/groups", json={"pickup_slot_id": slot.id, "mode": "host_pays"}
    ).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})

    _sign_in(client, "friend@gapp.nthu.edu.tw")
    client.post(f"/api/groups/{code}/join")
    client.post(
        f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 2}
    )

    _sign_in(client, "host@gapp.nthu.edu.tw")
    response = client.post(f"/api/groups/{code}/checkout")
    assert response.status_code == 200
    body = response.json()
    # 75 for the host, 150 for the friend.
    assert body["total_twd"] == 225
    assert len(body["tickets"]) == 1

    # The kitchen knows whose dish is whose.
    ticket = db.query(Ticket).one()
    owners = {item.added_by for item in ticket.items}
    assert len(owners) == 2


def test_the_host_pays_for_everybody_and_the_shares_are_split(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    host = _user(db, "host@gapp.nthu.edu.tw", "Host")
    friend = _user(db, "friend@gapp.nthu.edu.tw", "Friend")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post(
        "/api/groups", json={"pickup_slot_id": slot.id, "mode": "host_pays"}
    ).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})

    _sign_in(client, "friend@gapp.nthu.edu.tw")
    client.post(f"/api/groups/{code}/join")
    client.post(
        f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 2}
    )

    _sign_in(client, "host@gapp.nthu.edu.tw")
    checkout = client.post(f"/api/groups/{code}/checkout").json()
    client.get(f"/api/payments/linepay/confirm?orderId={checkout['code']}")

    view = client.get(f"/api/groups/{code}").json()
    shares = {member["name"]: member["share_twd"] for member in view["members"]}
    assert shares == {"Host": 75, "Friend": 150}
    assert all(member["status"] == "paid" for member in view["members"])


def test_only_the_host_may_pay_for_a_host_paid_group(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw", "Host")
    _user(db, "friend@gapp.nthu.edu.tw", "Friend")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post(
        "/api/groups", json={"pickup_slot_id": slot.id, "mode": "host_pays"}
    ).json()["code"]

    _sign_in(client, "friend@gapp.nthu.edu.tw")
    client.post(f"/api/groups/{code}/join")
    client.post(
        f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1}
    )

    response = client.post(f"/api/groups/{code}/checkout")
    assert response.status_code == 403
    assert "host" in response.json()["error"]["message"].lower()


def test_a_member_can_tick_that_they_paid_the_host_back(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw", "Host")
    _user(db, "friend@gapp.nthu.edu.tw", "Friend")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post(
        "/api/groups", json={"pickup_slot_id": slot.id, "mode": "host_pays"}
    ).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    _sign_in(client, "friend@gapp.nthu.edu.tw")
    client.post(f"/api/groups/{code}/join")
    client.post(
        f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1}
    )

    _sign_in(client, "host@gapp.nthu.edu.tw")
    checkout = client.post(f"/api/groups/{code}/checkout").json()
    client.get(f"/api/payments/linepay/confirm?orderId={checkout['code']}")

    # Before the tick, nobody has paid the host back.
    view = client.get(f"/api/groups/{code}").json()
    assert all(member["repaid_at"] is None for member in view["members"])

    _sign_in(client, "friend@gapp.nthu.edu.tw")
    response = client.post(f"/api/groups/{code}/repay")
    assert response.status_code == 200
    ticked = [member for member in response.json()["members"] if member["name"] == "Friend"]
    assert ticked[0]["repaid_at"] is not None


def test_an_individual_group_has_nothing_to_pay_back(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    response = client.post(f"/api/groups/{code}/repay")
    assert response.status_code == 409


# --- The deadline ---------------------------------------------------------


def test_a_group_closes_at_its_deadline_and_drops_the_unpaid(
    client: TestClient, db: Session
) -> None:
    from app.services import group as group_service

    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw", "Host")
    _user(db, "friend@gapp.nthu.edu.tw", "Friend")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    _sign_in(client, "friend@gapp.nthu.edu.tw")
    client.post(f"/api/groups/{code}/join")
    client.post(
        f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1}
    )

    # The deadline passes.
    group = db.query(GroupOrder).filter(GroupOrder.join_code == code).one()
    group.deadline_at = local_now() - timedelta(minutes=1)
    db.commit()

    closed = group_service.expire_groups(db)
    assert closed == 1

    view = client.get(f"/api/groups/{code}").json()
    assert view["status"] == "closed"
    statuses = {member["name"]: member["status"] for member in view["members"]}
    assert statuses["Friend"] == "excluded"

    # The cart of the dropped member is emptied.
    _sign_in(client, "friend@gapp.nthu.edu.tw")
    cart = client.get(f"/api/groups/{code}/cart").json()
    assert cart["items"] == []


def test_nobody_can_check_out_after_the_deadline(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})

    group = db.query(GroupOrder).filter(GroupOrder.join_code == code).one()
    group.deadline_at = local_now() - timedelta(minutes=1)
    db.commit()

    response = client.post(f"/api/groups/{code}/checkout")
    assert response.status_code == 409
    assert "closed" in response.json()["error"]["message"].lower()


def test_a_member_cannot_order_twice_in_the_same_group(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    assert client.post(f"/api/groups/{code}/checkout").status_code == 200

    response = client.post(f"/api/groups/{code}/checkout")
    assert response.status_code == 409
    assert "already have an order" in response.json()["error"]["message"]


def test_a_group_order_holds_the_slot_for_everybody(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw", "Host")
    _user(db, "friend@gapp.nthu.edu.tw", "Friend")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post(
        "/api/groups", json={"pickup_slot_id": slot.id, "mode": "host_pays"}
    ).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    _sign_in(client, "friend@gapp.nthu.edu.tw")
    client.post(f"/api/groups/{code}/join")
    client.post(
        f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1}
    )

    _sign_in(client, "host@gapp.nthu.edu.tw")
    client.post(f"/api/groups/{code}/checkout")

    # Two people, two places in the pickup slot.
    holds = db.query(Hold).all()
    assert len(holds) == 1
    assert len(holds[0].slots) == 2


def test_a_group_order_keeps_the_group_cart_out_of_the_own_basket(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    client.post(f"/api/groups/{code}/checkout")

    # The member's own cart is still empty, and the group cart is a cart of
    # its own.
    assert client.get("/api/cart").json()["items"] == []
    carts = db.query(Cart).all()
    assert any(cart.group_id is not None for cart in carts)


def test_the_group_cart_is_put_away_when_the_payment_goes_through(
    client: TestClient, db: Session, fake_linepay
) -> None:
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    checkout = client.post(f"/api/groups/{code}/checkout").json()
    client.get(f"/api/payments/linepay/confirm?orderId={checkout['code']}")

    # The dishes are on the order now, not in the cart.
    cart = client.get(f"/api/groups/{code}/cart").json()
    assert cart["items"] == []

    view = client.get(f"/api/groups/{code}").json()
    assert view["members"][0]["items"][0]["name_en"] == "Chicken Rice"


def test_a_refused_payment_leaves_the_group_as_it_was(
    client: TestClient, db: Session, monkeypatch
) -> None:
    """A payment that never starts must not lock anybody out."""
    from app.services import payment as payment_service

    class RefusingClient:
        configured = True

        def request_payment(self, **kwargs):
            raise payment_service.PaymentError("LINE Pay refused the request (1104).")

    monkeypatch.setattr(payment_service, "LinePayClient", RefusingClient)

    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    response = client.post(f"/api/groups/{code}/checkout")
    assert response.status_code == 402

    # The dishes are still in the cart, and the member may try again.
    cart = client.get(f"/api/groups/{code}/cart").json()
    assert cart["total_twd"] == 75

    view = client.get(f"/api/groups/{code}").json()
    assert view["members"][0]["status"] == "joined"
    assert view["members"][0]["order_code"] is None

    # The hold went back, so the stock is free again.
    holds = db.query(Hold).all()
    assert all(hold.status == "expired" for hold in holds)


def test_a_group_order_can_be_paid_in_cash(client: TestClient, db: Session) -> None:
    """A group order may be paid at the counter, like any other."""
    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post("/api/groups", json={"pickup_slot_id": slot.id}).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    response = client.post(f"/api/groups/{code}/checkout", json={"payment_method": "cash"})
    assert response.status_code == 200
    body = response.json()
    assert body["payment_status"] == "cash_due"
    assert body["total_twd"] == 75
    # Cash is confirmed at once, so the member is settled.
    view = client.get(f"/api/groups/{code}").json()
    assert view["members"][0]["status"] == "paid"


def test_the_own_cart_survives_a_refused_payment(
    client: TestClient, db: Session, monkeypatch
) -> None:
    from app.services import payment as payment_service

    class RefusingClient:
        configured = True

        def request_payment(self, **kwargs):
            raise payment_service.PaymentError("LINE Pay refused the request (1104).")

    monkeypatch.setattr(payment_service, "LinePayClient", RefusingClient)

    rice, _ = _make_catalogue(db)
    _user(db, "host@gapp.nthu.edu.tw")
    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)

    client.post("/api/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    response = client.post(
        "/api/orders",
        json={"payment_method": "linepay", "slot_ids": {str(rice.stall_id): slot.id}},
    )
    assert response.status_code == 402

    # The customer still has their cart and can try again.
    assert client.get("/api/cart").json()["total_twd"] == 75


def test_the_vendor_sees_whose_dish_is_whose(
    client: TestClient, db: Session, fake_linepay
) -> None:
    """A host-paid group ticket has everybody's dishes on it."""
    from app.models.user import StallMember

    rice, _ = _make_catalogue(db)
    host = _user(db, "host@gapp.nthu.edu.tw", "Host")
    _user(db, "friend@gapp.nthu.edu.tw", "Friend")

    # A vendor who works at the stall.
    vendor = User(email="chef@gapp.nthu.edu.tw", name="Chef", role="vendor")
    db.add(vendor)
    db.flush()
    db.add(StallMember(stall_id=rice.stall_id, user_id=vendor.id, staff_role="owner"))
    db.commit()

    _sign_in(client, "host@gapp.nthu.edu.tw")
    slot = _slot(db, rice.stall_id)
    code = client.post(
        "/api/groups", json={"pickup_slot_id": slot.id, "mode": "host_pays"}
    ).json()["code"]

    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    _sign_in(client, "friend@gapp.nthu.edu.tw")
    client.post(f"/api/groups/{code}/join")
    client.post(f"/api/groups/{code}/cart/items", json={"menu_item_id": rice.id, "quantity": 2})

    _sign_in(client, "host@gapp.nthu.edu.tw")
    checkout = client.post(f"/api/groups/{code}/checkout").json()
    client.get(f"/api/payments/linepay/confirm?orderId={checkout['code']}")

    # The vendor's queue has one ticket with both members' dishes on it.
    client.post(
        "/api/auth/dev/login", json={"email": "chef@gapp.nthu.edu.tw", "role": "vendor"}
    )
    queue = client.get(f"/api/vendor/queue?stall_id={rice.stall_id}").json()
    assert len(queue) == 1
    ticket = queue[0]
    assert ticket["is_group"] is True
    # The ticket says the host's name at the top, so only the other
    # member's line is tagged.
    owners = {item["ordered_by"] for item in ticket["items"] if item["ordered_by"]}
    assert owners == {"Friend"}
    assert sum(item["quantity"] for item in ticket["items"]) == 3
