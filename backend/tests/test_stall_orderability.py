"""Tests for when a stall can still take an order.

A closed stall is not a dead end: if it has a pickup time left today the
customer can still preorder, and only when there is no time left does the
stall say when it opens again.
"""

from __future__ import annotations

from datetime import time, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.timezone import local_now
from app.models.catalog import Canteen, Stall, StallHour
from app.models.order import PickupSlot
from app.services import slot as slot_service


def _stall(db: Session, *, paused: bool = False, open_all_day: bool = True) -> Stall:
    """A stall, with hours either all day or closed for today."""
    canteen = Canteen(name_en="Hua-Ling", name_zh="華齡餐廳")
    db.add(canteen)
    db.flush()

    stall = Stall(
        canteen_id=canteen.id,
        name_en="Rice Bowls",
        name_zh="現炒飯",
        pause_orders=paused,
    )
    db.add(stall)
    db.flush()

    today = local_now().weekday()
    for weekday in range(7):
        if open_all_day:
            opens, closes = time(0, 0), time(23, 59)
        else:
            # Closed today, open the rest of the week.
            if weekday == today:
                opens, closes = time(0, 0), time(0, 1)
            else:
                opens, closes = time(11, 0), time(14, 0)
        db.add(
            StallHour(
                stall_id=stall.id,
                weekday=weekday,
                open_time=opens.strftime("%H:%M"),
                close_time=closes.strftime("%H:%M"),
            )
        )
    db.commit()
    db.refresh(stall)
    return stall


def _hours(db: Session, stall: Stall) -> list[StallHour]:
    return db.query(StallHour).filter_by(stall_id=stall.id).all()


def test_an_open_stall_takes_orders(db: Session) -> None:
    stall = _stall(db)
    result = slot_service.orderability(db, stall, True, _hours(db, stall))
    assert result["can_order"] is True
    assert result["reason"] == "open"
    assert result["preorder_for"] is None


def test_a_paused_stall_takes_no_orders(db: Session) -> None:
    stall = _stall(db, paused=True)
    result = slot_service.orderability(db, stall, True, _hours(db, stall))
    assert result["can_order"] is False
    assert result["reason"] == "paused"


def test_a_closed_stall_with_a_slot_left_today_takes_preorders(db: Session) -> None:
    """A closed stall still takes orders when it has a pickup time left today."""
    stall = _stall(db, open_all_day=False)

    # A fixed "now" so the test does not depend on the hour of the day.
    now = local_now().replace(hour=12, minute=0, second=0, microsecond=0)
    later = now + timedelta(hours=1)
    db.add(PickupSlot(stall_id=stall.id, slot_start=later, capacity=5))
    db.commit()

    result = slot_service.orderability(db, stall, False, _hours(db, stall), now=now)
    assert result["can_order"] is True
    assert result["reason"] == "preorder"
    assert result["preorder_for"] is not None


def test_a_closed_stall_with_nothing_left_today_says_when_it_opens(
    db: Session,
) -> None:
    stall = _stall(db, open_all_day=False)
    result = slot_service.orderability(db, stall, False, _hours(db, stall))
    assert result["can_order"] is False
    assert result["reason"] == "closed"
    assert result["opens_next"] is not None


def test_the_stall_page_reports_it(client: TestClient, db: Session) -> None:
    stall = _stall(db, open_all_day=False)
    body = client.get(f"/api/catalog/stalls/{stall.id}").json()
    assert body["can_order"] is False
    assert body["reason"] == "closed"
    assert body["opens_next"]
