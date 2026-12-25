"""Tests for the live wait times."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.catalog import Canteen, Stall, StallHour
from app.models.order import PickupSlot


def _stall(db: Session, capacity: int = 20) -> Stall:
    """A stall that is open all week."""
    canteen = Canteen(name_en="Hua-Ling", name_zh="華齡餐廳")
    db.add(canteen)
    db.flush()

    stall = Stall(
        canteen_id=canteen.id,
        name_en="Rice Bowls",
        name_zh="現炒飯",
        slot_capacity=capacity,
    )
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
    db.commit()
    db.refresh(stall)
    return stall


def test_a_stall_reports_its_wait(client: TestClient, db: Session) -> None:
    stall = _stall(db)
    canteens = client.get("/api/catalog/canteens").json()
    entry = next(s for s in canteens[0]["stalls"] if s["id"] == stall.id)
    assert entry["wait_minutes"] is not None
    assert entry["next_slot_at"]
    assert entry["is_busy"] is False


def test_a_full_stall_has_no_wait(client: TestClient, db: Session) -> None:
    """A stall with no room left says so instead of promising a time."""
    stall = _stall(db, capacity=1)
    slots = client.get(f"/api/catalog/stalls/{stall.id}/slots").json()
    assert slots, "the stall should have slots"

    for slot in slots:
        db.get(PickupSlot, slot["id"]).taken_count = 1
    db.commit()

    entry = client.get("/api/catalog/stalls/%d" % stall.id).json()
    assert entry["wait_minutes"] is None
    assert entry["message"] == "full"


def test_the_wait_is_the_earliest_slot(client: TestClient, db: Session) -> None:
    stall = _stall(db)
    slots = client.get(f"/api/catalog/stalls/{stall.id}/slots").json()
    assert slots

    entry = client.get(f"/api/catalog/stalls/{stall.id}").json()
    assert entry["next_slot_at"] == slots[0]["slot_start"]
