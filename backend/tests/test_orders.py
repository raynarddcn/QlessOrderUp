"""Tests for the cart, the checkout and the hold."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.catalog import Canteen, MenuItem, OptionChoice, OptionGroup, Stall, StallHour
from app.models.order import Hold, Ticket
from app.models.user import User


def _make_catalogue(db: Session) -> tuple[MenuItem, MenuItem, int]:
    """Two stalls in one canteen.

    The **rice** stall has two dishes: the rice, which has a **required**
    option group, and the noodles, which has no group at all. The drinks
    stall is empty -- a test that needs a dish there adds one.

    A cart holds the food of one stall, so the two dishes of the rice
    stall are what a customer can put in one basket.
    """
    canteen = Canteen(name_en="Hua-Ling", name_zh="華齡餐廳")
    db.add(canteen)
    db.flush()

    first = Stall(canteen_id=canteen.id, name_en="Rice Bowls", name_zh="現炒飯")
    second = Stall(canteen_id=canteen.id, name_en="Drinks", name_zh="飲料")
    db.add_all([first, second])
    db.flush()

    # The pickup times only exist inside the opening hours, so the stalls
    # need some.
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
    noodle = MenuItem(
        stall_id=first.id,
        name_en="Fried Noodles",
        name_zh="炒麵",
        price_twd=55,
        dietary_flags="[]",
        allergens="[]",
    )
    db.add_all([rice, noodle])
    db.flush()

    group = OptionGroup(
        menu_item_id=rice.id,
        name_en="Spice",
        name_zh="辣度",
        selection_type="single",
        is_required=True,
        min_selections=1,
        max_selections=1,
    )
    db.add(group)
    db.flush()
    mild = OptionChoice(option_group_id=group.id, name_en="Mild", name_zh="微辣", price_delta_twd=0)
    db.add(mild)
    db.commit()
    db.refresh(rice)
    db.refresh(noodle)
    db.refresh(mild)
    return rice, noodle, mild.id


def _drink(db: Session, canteen_id: int) -> MenuItem:
    """A dish in the drinks stall, for the tests that need a second stall."""
    from app.models.catalog import Stall

    stall = db.query(Stall).filter(Stall.canteen_id == canteen_id, Stall.name_en == "Drinks").one()
    drink = MenuItem(
        stall_id=stall.id,
        name_en="Bubble Tea",
        name_zh="珍珠奶茶",
        price_twd=55,
        dietary_flags="[]",
        allergens="[]",
    )
    db.add(drink)
    db.commit()
    db.refresh(drink)
    return drink


def _consumer(db: Session) -> User:
    user = User(email="student@gapp.nthu.edu.tw", name="Student", role="consumer")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _sign_in(client: TestClient, email: str = "student@gapp.nthu.edu.tw") -> None:
    response = client.post("/api/auth/dev/login", json={"email": email})
    assert response.status_code == 204


# --- The cart -------------------------------------------------------------


def test_adding_a_dish_computes_the_price_on_the_server(
    client: TestClient, db: Session
) -> None:
    rice, _, mild = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)

    response = client.post(
        "/api/cart/items", json={"menu_item_id": rice.id, "quantity": 2, "choice_ids": [mild]}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["total_twd"] == 150
    assert body["items"][0]["unit_price_twd"] == 75


def test_the_client_cannot_set_the_price(client: TestClient, db: Session) -> None:
    rice, _, mild = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)

    response = client.post(
        "/api/cart/items",
        json={"menu_item_id": rice.id, "quantity": 1, "choice_ids": [mild], "price_twd": 1},
    )
    assert response.status_code == 201
    assert response.json()["total_twd"] == 75


def test_an_option_price_is_added(client: TestClient, db: Session) -> None:
    rice, _, mild = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)

    group = db.query(OptionGroup).first()
    db.add(
        OptionChoice(
            option_group_id=group.id, name_en="Large", name_zh="大份", price_delta_twd=10
        )
    )
    db.commit()
    large = db.query(OptionChoice).filter_by(name_en="Large").one().id

    response = client.post(
        "/api/cart/items", json={"menu_item_id": rice.id, "quantity": 1, "choice_ids": [large]}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["options_total_twd"] == 10
    assert body["total_twd"] == 85


def test_a_required_option_group_has_to_be_answered(
    client: TestClient, db: Session
) -> None:
    rice, _, _ = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)

    response = client.post("/api/cart/items", json={"menu_item_id": rice.id, "quantity": 1})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_a_dish_without_options_goes_in_plainly(client: TestClient, db: Session) -> None:
    _, drink, _ = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)

    response = client.post("/api/cart/items", json={"menu_item_id": drink.id, "quantity": 1})
    assert response.status_code == 201
    assert response.json()["total_twd"] == 55


def test_a_sold_out_dish_cannot_be_added(client: TestClient, db: Session) -> None:
    rice, _, mild = _make_catalogue(db)
    rice.is_available = False
    db.commit()
    _consumer(db)
    _sign_in(client)

    response = client.post(
        "/api/cart/items", json={"menu_item_id": rice.id, "quantity": 1, "choice_ids": [mild]}
    )
    assert response.status_code == 409


def test_the_cart_belongs_to_one_canteen(client: TestClient, db: Session) -> None:
    """A dish from another canteen is another stall, so it is refused too."""
    rice, _, mild = _make_catalogue(db)
    other_canteen = Canteen(name_en="Ching-Shin", name_zh="清心園")
    db.add(other_canteen)
    db.flush()
    other_stall = Stall(canteen_id=other_canteen.id, name_en="Sandwiches", name_zh="三明治")
    db.add(other_stall)
    db.flush()
    other_item = MenuItem(
        stall_id=other_stall.id,
        name_en="Toast",
        name_zh="吐司",
        price_twd=40,
        dietary_flags="[]",
        allergens="[]",
    )
    db.add(other_item)
    db.commit()

    _consumer(db)
    _sign_in(client)

    client.post(
        "/api/cart/items", json={"menu_item_id": rice.id, "quantity": 1, "choice_ids": [mild]}
    )
    response = client.post(
        "/api/cart/items", json={"menu_item_id": other_item.id, "quantity": 1}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "cart_other_stall"


def test_an_empty_cart_does_not_stand_in_the_way(client: TestClient, db: Session) -> None:
    """A cart left over from an earlier order must not block a new one.

    The row is still there, pointing at the old canteen, but there is
    nothing in it -- so the dish goes in.
    """
    rice, noodle, mild = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)

    # A cart with a dish, emptied afterwards: the row survives.
    client.post(
        "/api/cart/items", json={"menu_item_id": rice.id, "quantity": 1, "choice_ids": [mild]}
    )
    client.delete("/api/cart")

    response = client.post(
        "/api/cart/items", json={"menu_item_id": noodle.id, "quantity": 1}
    )
    assert response.status_code == 201
    assert response.json()["total_twd"] == 55


def test_the_cart_belongs_to_one_stall(client: TestClient, db: Session) -> None:
    """The food is collected at one counter, so one stall per cart."""
    rice, _, mild = _make_catalogue(db)
    drink = _drink(db, rice.stall.canteen_id)
    _consumer(db)
    _sign_in(client)

    client.post(
        "/api/cart/items", json={"menu_item_id": rice.id, "quantity": 1, "choice_ids": [mild]}
    )
    response = client.post(
        "/api/cart/items", json={"menu_item_id": drink.id, "quantity": 1}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "cart_other_stall"
    assert "stall" in response.json()["error"]["message"].lower()


def test_the_cart_can_be_emptied(client: TestClient, db: Session) -> None:
    _, drink, _ = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)

    client.post("/api/cart/items", json={"menu_item_id": drink.id, "quantity": 1})
    client.delete("/api/cart")
    assert client.get("/api/cart").json()["items"] == []


# --- The checkout ---------------------------------------------------------


def _checkout(client: TestClient, db: Session, payment_method: str = "cash") -> dict:
    """Put two dishes in the cart and check out."""
    rice, noodle, mild = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)

    client.post(
        "/api/cart/items", json={"menu_item_id": rice.id, "quantity": 1, "choice_ids": [mild]}
    )
    client.post("/api/cart/items", json={"menu_item_id": noodle.id, "quantity": 1})

    rice_slots = client.get(f"/api/catalog/stalls/{rice.stall_id}/slots").json()
    response = client.post(
        "/api/orders",
        json={
            "payment_method": payment_method,
            "slot_ids": {str(rice.stall_id): rice_slots[0]["id"]},
        },
    )
    return response.json()


def test_an_order_is_one_ticket_for_the_stall(client: TestClient, db: Session) -> None:
    """A cart holds one stall, so an order is one ticket."""
    body = _checkout(client, db)
    assert len(body["tickets"]) == 1
    assert body["total_twd"] == 130
    assert body["payment_status"] == "cash_due"


def test_a_cash_order_gets_its_pickup_numbers(client: TestClient, db: Session) -> None:
    body = _checkout(client, db)
    for ticket in body["tickets"]:
        assert ticket["pickup_number"] is not None
        assert ticket["pickup_label"]
        assert ticket["status"] == "cash_due"


def test_an_order_code_is_issued(client: TestClient, db: Session) -> None:
    body = _checkout(client, db)
    assert body["code"].startswith("OU-")
    assert len(body["code"]) == len("OU-") + 7


def test_a_hold_is_created_with_the_order(client: TestClient, db: Session) -> None:
    """A cash order is confirmed at once, so its hold is committed."""
    _checkout(client, db)
    holds = db.query(Hold).all()
    assert len(holds) == 1
    assert holds[0].status == "committed"


def test_an_unpaid_linepay_order_keeps_its_hold(client: TestClient, db: Session, monkeypatch) -> None:
    """A LINE Pay order holds the stock until the payment comes back."""
    from app.services import payment as payment_service

    class FakeClient:
        configured = True

        def request_payment(self, **kwargs):
            return {
                "transactionId": "tx-123",
                "paymentUrl": {"web": "https://sandbox.example/pay"},
            }

    monkeypatch.setattr(payment_service, "LinePayClient", FakeClient)

    body = _checkout(client, db, payment_method="linepay")
    assert body["payment_url"] == "https://sandbox.example/pay"
    assert body["payment_status"] == "unpaid"

    holds = db.query(Hold).all()
    assert len(holds) == 1
    assert holds[0].status == "active"


def test_an_expired_hold_is_never_confirmed(
    client: TestClient, db: Session, monkeypatch
) -> None:
    """The whole point of the hold: an expired one is not paid for."""
    from app.db.types import utcnow
    from app.services import payment as payment_service

    class FakeClient:
        configured = True

        def request_payment(self, **kwargs):
            return {
                "transactionId": "tx-123",
                "paymentUrl": {"web": "https://sandbox.example/pay"},
            }

        def confirm_payment(self, transaction_id, amount):
            raise AssertionError("the payment must not be confirmed")

    monkeypatch.setattr(payment_service, "LinePayClient", FakeClient)

    body = _checkout(client, db, payment_method="linepay")
    hold = db.query(Hold).one()
    hold.expires_at = utcnow() - __import__("datetime").timedelta(minutes=1)
    db.commit()

    response = client.get(f"/api/payments/linepay/confirm?orderId={body['code']}", follow_redirects=False)
    assert response.status_code == 302
    assert "payment_failed" in response.headers["location"]


def test_the_ticket_keeps_a_snapshot_of_the_dish(client: TestClient, db: Session) -> None:
    body = _checkout(client, db)
    ticket = db.query(Ticket).first()
    ticket_item = ticket.items[0]
    assert ticket_item.name_en == "Chicken Rice"

    # Renaming the dish does not change the receipt.
    dish = db.query(MenuItem).filter_by(name_en="Chicken Rice").one()
    dish.name_en = "Renamed Rice"
    db.commit()
    db.expire_all()
    from app.models.order import TicketItem

    stored = db.query(TicketItem).filter_by(id=ticket_item.id).one()
    assert stored.name_en == "Chicken Rice"


def test_the_receipt_is_reachable_by_its_code(client: TestClient, db: Session) -> None:
    body = _checkout(client, db)
    receipt = client.get(f"/api/orders/{body['code']}")
    assert receipt.status_code == 200
    assert receipt.json()["code"] == body["code"]


def test_somebody_elses_order_is_not_found(client: TestClient, db: Session) -> None:
    body = _checkout(client, db)
    client.post("/api/auth/dev/login", json={"email": "someone.else@gapp.nthu.edu.tw"})
    response = client.get(f"/api/orders/{body['code']}")
    assert response.status_code == 404


def test_checking_out_needs_a_pickup_slot(client: TestClient, db: Session) -> None:
    _, drink, _ = _make_catalogue(db)
    _consumer(db)
    _sign_in(client)
    client.post("/api/cart/items", json={"menu_item_id": drink.id, "quantity": 1})

    response = client.post("/api/orders", json={"payment_method": "cash", "slot_ids": {}})
    assert response.status_code == 409


def test_the_history_and_the_spending(client: TestClient, db: Session) -> None:
    _checkout(client, db)
    history = client.get("/api/orders").json()
    assert len(history) == 1
    assert client.get("/api/orders/spending").json()["total_twd"] == 130


def test_an_empty_cart_cannot_be_checked_out(client: TestClient, db: Session) -> None:
    _consumer(db)
    _sign_in(client)
    response = client.post("/api/orders", json={"payment_method": "cash", "slot_ids": {}})
    assert response.status_code == 409
