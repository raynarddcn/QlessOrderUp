"""Tests for the picture upload pipeline."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.models.catalog import Canteen, MenuItem, Stall
from app.models.user import StallMember, User, VendorApplication
from app.services import media


def _make_image(width: int = 1200, height: int = 900, colour: str = "#3355ff") -> bytes:
    """A real JPEG of the given size, for the tests."""
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), colour).save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


def _make_vendor(db: Session) -> tuple[User, Stall]:
    """A vendor with one stall and one dish."""
    canteen = Canteen(name_en="Hua-Ling", name_zh="華齡餐廳")
    db.add(canteen)
    db.flush()

    stall = Stall(canteen_id=canteen.id, name_en="Fresh Rice Bowls", name_zh="現炒飯")
    db.add(stall)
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

    user = User(email="chef@gapp.nthu.edu.tw", name="Chef", role="vendor", email_verified=True)
    db.add(user)
    db.flush()

    db.add(StallMember(stall_id=stall.id, user_id=user.id, staff_role="owner"))
    db.add(VendorApplication(email="chef@gapp.nthu.edu.tw", status="approved", stall_id=stall.id))
    db.commit()
    db.refresh(user)
    db.refresh(stall)
    db.refresh(item)
    return user, stall


# --- The service ----------------------------------------------------------


def test_an_upload_is_stored_in_two_sizes(tmp_path, monkeypatch) -> None:
    from app.core import config

    monkeypatch.setattr(config.get_settings(), "media_dir", str(tmp_path))

    base = media.save_upload("menu-item", _make_image())

    assert base.startswith("/media/menu-items/")
    for size in media.SIZES:
        path = tmp_path / "menu-items" / f"{base.rsplit('/', 1)[-1]}-{size}.jpg"
        assert path.exists(), f"{path} should exist"
        with Image.open(path) as image:
            assert image.width <= size
            assert image.format == "JPEG"


def test_the_url_convention_builds_both_sizes() -> None:
    base = "/media/menu-items/abc123"
    assert media.sizes_for(base) == [
        "/media/menu-items/abc123-320.jpg",
        "/media/menu-items/abc123-960.jpg",
    ]


def test_an_external_url_is_left_alone() -> None:
    assert media.sizes_for("https://example.com/photo.jpg") == ["https://example.com/photo.jpg"]
    assert media.sizes_for(None) == []


def test_a_file_that_is_not_an_image_is_refused(tmp_path, monkeypatch) -> None:
    from app.core import config

    monkeypatch.setattr(config.get_settings(), "media_dir", str(tmp_path))

    with pytest.raises(ValidationError):
        media.save_upload("menu-item", b"this is not a picture at all")


def test_an_oversized_file_is_refused(tmp_path, monkeypatch) -> None:
    from app.core import config

    settings = config.get_settings()
    monkeypatch.setattr(settings, "media_dir", str(tmp_path))
    monkeypatch.setattr(settings, "max_upload_bytes", 1024)

    with pytest.raises(ValidationError):
        media.save_upload("menu-item", _make_image(2000, 2000))


def test_deleting_removes_both_sizes(tmp_path, monkeypatch) -> None:
    from app.core import config

    monkeypatch.setattr(config.get_settings(), "media_dir", str(tmp_path))

    base = media.save_upload("menu-item", _make_image())
    assert list((tmp_path / "menu-items").glob("*.jpg"))

    media.delete_upload(base)
    assert not list((tmp_path / "menu-items").glob("*.jpg"))


def test_a_transparent_picture_is_flattened(tmp_path, monkeypatch) -> None:
    from app.core import config

    monkeypatch.setattr(config.get_settings(), "media_dir", str(tmp_path))

    buffer = io.BytesIO()
    Image.new("RGBA", (400, 300), (255, 0, 0, 0)).save(buffer, format="PNG")

    base = media.save_upload("menu-item", buffer.getvalue())
    path = tmp_path / "menu-items" / f"{base.rsplit('/', 1)[-1]}-320.jpg"
    with Image.open(path) as image:
        assert image.mode == "RGB"


# --- The API --------------------------------------------------------------


def test_a_vendor_can_upload_a_photo(client: TestClient, db: Session) -> None:
    user, stall = _make_vendor(db)
    item = db.query(MenuItem).filter_by(stall_id=stall.id).one()

    client.post("/api/auth/dev/login", json={"email": "chef@gapp.nthu.edu.tw", "role": "vendor"})
    response = client.post(
        f"/api/vendor/menu-items/{item.id}/image",
        files={"file": ("photo.jpg", _make_image(), "image/jpeg")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["image_url"].startswith("/media/menu-items/")
    assert len(body["sizes"]) == 2

    db.expire_all()
    assert db.get(MenuItem, item.id).image_url == body["image_url"]


def test_a_wrong_content_type_is_refused(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = db.query(MenuItem).first()

    client.post("/api/auth/dev/login", json={"email": "chef@gapp.nthu.edu.tw", "role": "vendor"})
    response = client.post(
        f"/api/vendor/menu-items/{item.id}/image",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_a_consumer_cannot_upload(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = db.query(MenuItem).first()

    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    response = client.post(
        f"/api/vendor/menu-items/{item.id}/image",
        files={"file": ("photo.jpg", _make_image(), "image/jpeg")},
    )
    assert response.status_code == 403


def test_a_vendor_cannot_upload_to_another_stall(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    other = Stall(canteen_id=1, name_en="Other Stall", name_zh="別家")
    db.add(other)
    db.commit()
    db.refresh(other)
    item = MenuItem(
        stall_id=other.id,
        name_en="Soup",
        name_zh="湯",
        price_twd=50,
        dietary_flags="[]",
        allergens="[]",
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    client.post("/api/auth/dev/login", json={"email": "chef@gapp.nthu.edu.tw", "role": "vendor"})
    response = client.post(
        f"/api/vendor/menu-items/{item.id}/image",
        files={"file": ("photo.jpg", _make_image(), "image/jpeg")},
    )
    assert response.status_code == 403


def test_the_photo_can_be_removed(client: TestClient, db: Session) -> None:
    _make_vendor(db)
    item = db.query(MenuItem).first()

    client.post("/api/auth/dev/login", json={"email": "chef@gapp.nthu.edu.tw", "role": "vendor"})
    client.post(
        f"/api/vendor/menu-items/{item.id}/image",
        files={"file": ("photo.jpg", _make_image(), "image/jpeg")},
    )
    assert client.delete(f"/api/vendor/menu-items/{item.id}/image").status_code == 204

    db.expire_all()
    assert db.get(MenuItem, item.id).image_url is None
