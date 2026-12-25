"""Role routing and session tests.

The project spec defines four outcomes for a sign-in attempt:

1. an approved vendor address  -> vendor
2. an address in ``ADMIN_EMAILS`` -> administrator
3. a verified consumer address -> consumer
4. anything else                -> rejected
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import PermissionError_
from app.models.catalog import Stall
from app.models.user import StallMember, User, VendorApplication
from app.services.auth import (
    ROLE_ADMIN,
    ROLE_CONSUMER,
    ROLE_VENDOR,
    GoogleProfile,
    resolve_role,
    sign_in_with_google,
)


def _make_stall(db: Session, name: str = "Test Stall") -> Stall:
    """A stall to hang a vendor application on."""
    from app.models.catalog import Canteen

    canteen = Canteen(name_en="Test Canteen", name_zh="測試餐廳")
    db.add(canteen)
    db.flush()
    stall = Stall(canteen_id=canteen.id, name_en=name, name_zh="測試攤販")
    db.add(stall)
    db.commit()
    db.refresh(stall)
    return stall


# --- Role resolution ------------------------------------------------------


def test_approved_vendor_address_becomes_vendor(db: Session) -> None:
    stall = _make_stall(db)
    db.add(
        VendorApplication(email="chef@gapp.nthu.edu.tw", status="approved", stall_id=stall.id)
    )
    db.commit()

    assert resolve_role(db, "chef@gapp.nthu.edu.tw", True) == ROLE_VENDOR


def test_pending_vendor_application_is_not_a_vendor(db: Session) -> None:
    db.add(VendorApplication(email="waiting@gapp.nthu.edu.tw", status="pending"))
    db.commit()

    # Falls through to the consumer rule, because the address is a NTHU one.
    assert resolve_role(db, "waiting@gapp.nthu.edu.tw", True) == ROLE_CONSUMER


def test_admin_email_becomes_admin(db: Session) -> None:
    assert resolve_role(db, "boss@test.local", True) == ROLE_ADMIN


def test_verified_consumer_domain_becomes_consumer(db: Session) -> None:
    assert resolve_role(db, "student@gapp.nthu.edu.tw", True) == ROLE_CONSUMER


def test_unverified_consumer_address_is_rejected(db: Session) -> None:
    assert resolve_role(db, "student@gapp.nthu.edu.tw", False) is None


def test_unknown_domain_is_rejected(db: Session) -> None:
    assert resolve_role(db, "stranger@gmail.com", True) is None


# --- Sign-in --------------------------------------------------------------


def test_google_sign_in_creates_a_consumer(db: Session) -> None:
    user = sign_in_with_google(
        db, GoogleProfile(sub="123", email="student@gapp.nthu.edu.tw", email_verified=True)
    )
    assert user.role == ROLE_CONSUMER
    assert user.google_sub == "123"


def test_google_sign_in_creates_a_vendor_and_assigns_the_stall(db: Session) -> None:
    stall = _make_stall(db)
    db.add(
        VendorApplication(email="chef@gapp.nthu.edu.tw", status="approved", stall_id=stall.id)
    )
    db.commit()

    user = sign_in_with_google(
        db, GoogleProfile(sub="chef-1", email="chef@gapp.nthu.edu.tw", email_verified=True)
    )
    assert user.role == ROLE_VENDOR

    membership = db.query(StallMember).filter_by(user_id=user.id).one()
    assert membership.stall_id == stall.id


def test_google_sign_in_rejects_an_unknown_address(db: Session) -> None:
    try:
        sign_in_with_google(
            db, GoogleProfile(sub="999", email="stranger@gmail.com", email_verified=True)
        )
    except PermissionError_ as error:
        assert error.status_code == 403
    else:  # pragma: no cover - the call must raise
        raise AssertionError("An unknown address must be rejected")


def test_signing_in_twice_reuses_the_same_account(db: Session) -> None:
    first = sign_in_with_google(
        db, GoogleProfile(sub="123", email="student@gapp.nthu.edu.tw", email_verified=True)
    )
    second = sign_in_with_google(
        db, GoogleProfile(sub="123", email="student@gapp.nthu.edu.tw", email_verified=True)
    )
    assert first.id == second.id
    assert db.query(User).filter_by(email="student@gapp.nthu.edu.tw").count() == 1


# --- The HTTP layer -------------------------------------------------------


def test_dev_login_sets_a_session_cookie(client: TestClient) -> None:
    response = client.post(
        "/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw", "role": "consumer"}
    )
    assert response.status_code == 204
    assert "orderup_session" in response.cookies


def test_me_returns_the_signed_in_user(client: TestClient) -> None:
    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    body = client.get("/api/auth/me").json()
    assert body["email"] == "student@gapp.nthu.edu.tw"
    assert body["role"] == ROLE_CONSUMER


def test_me_without_a_session_is_unauthorized(client: TestClient) -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


def test_logout_ends_the_session(client: TestClient) -> None:
    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    assert client.get("/api/auth/me").status_code == 200

    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401


def test_admin_endpoints_are_closed_to_consumers(client: TestClient) -> None:
    client.post("/api/auth/dev/login", json={"email": "student@gapp.nthu.edu.tw"})
    response = client.get("/api/admin/users")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_admin_can_approve_a_vendor(client: TestClient, db: Session) -> None:
    client.post("/api/auth/dev/login", json={"email": "boss@test.local", "role": "admin"})

    created = client.post(
        "/api/admin/vendor-applications", json={"email": "chef@gapp.nthu.edu.tw"}
    )
    assert created.status_code == 201
    application_id = created.json()["id"]

    approved = client.patch(
        f"/api/admin/vendor-applications/{application_id}", json={"status": "approved"}
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    # The approved address now signs in as a vendor.
    client.post("/api/auth/dev/login", json={"email": "chef@gapp.nthu.edu.tw"})
    assert client.get("/api/auth/me").json()["role"] == ROLE_VENDOR


def test_demo_login_also_attaches_the_vendor_to_their_stall(
    client: TestClient, db: Session
) -> None:
    """The demo login must behave exactly like the Google sign-in."""
    stall = _make_stall(db)
    db.add(
        VendorApplication(email="chef@gapp.nthu.edu.tw", status="approved", stall_id=stall.id)
    )
    db.commit()

    client.post("/api/auth/dev/login", json={"email": "chef@gapp.nthu.edu.tw"})
    body = client.get("/api/auth/me").json()
    assert body["role"] == ROLE_VENDOR
    assert body["stall_ids"] == [stall.id]


def test_a_vendor_address_does_not_have_to_be_an_nthu_one(db: Session) -> None:
    """Vendors are not limited to the NTHU domain."""
    db.add(VendorApplication(email="chef@gmail.com", status="approved"))
    db.commit()

    assert resolve_role(db, "chef@gmail.com", True) == ROLE_VENDOR


def test_the_vendor_sign_in_falls_back_to_the_ordinary_client(monkeypatch) -> None:
    """Without a second client, the vendor button still works."""
    from app.core import oauth
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "google_vendor_client_id", "", raising=False)
    monkeypatch.setattr(settings, "google_vendor_client_secret", "", raising=False)

    assert oauth.client_for("vendor") == oauth.CONSUMER_CLIENT


def test_the_vendor_client_is_used_when_it_is_configured(monkeypatch) -> None:
    """With a second client, the vendor button uses it."""
    from app.core import oauth
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "google_vendor_client_id", "vendor-id", raising=False)
    monkeypatch.setattr(settings, "google_vendor_client_secret", "vendor-secret", raising=False)

    assert oauth.client_for("vendor") == oauth.VENDOR_CLIENT
    assert oauth.client_configured("vendor") is True


def test_the_student_client_keeps_the_nthu_hint() -> None:
    """The student sign-in is pre-filtered to the NTHU domain."""
    from app.core import oauth

    assert oauth.client_for("consumer") == oauth.CONSUMER_CLIENT


# --- The vendor door -------------------------------------------------------


def _fake_google(monkeypatch, profile) -> None:
    """Make the Google client hand back a profile instead of talking to Google."""
    from app.core import oauth
    from app.core.config import get_settings

    # The tests run without credentials, so the client has to be told it is
    # configured before it will start a sign-in.
    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "test-id", raising=False)
    monkeypatch.setattr(settings, "google_client_secret", "test-secret", raising=False)

    class FakeClient:
        async def authorize_access_token(self, request):
            return {"userinfo": profile}

        async def userinfo(self, token=None):
            return profile

    registry = oauth.get_oauth_registry()
    monkeypatch.setattr(registry, "google", FakeClient(), raising=False)
    monkeypatch.setattr(registry, "google_vendor", FakeClient(), raising=False)


def test_a_consumer_cannot_come_through_the_vendor_door(
    client: TestClient, db: Session, monkeypatch
) -> None:
    """The vendor door opens for vendors and administrators only."""
    _fake_google(
        monkeypatch,
        {
            "sub": "123",
            "email": "student@gapp.nthu.edu.tw",
            "email_verified": True,
            "name": "Student",
        },
    )

    response = client.get("/api/auth/google/vendor/callback", follow_redirects=False)
    assert response.status_code == 302
    assert "not_a_vendor" in response.headers["location"]
    assert "orderup_session" not in response.cookies


def test_a_vendor_can_come_through_the_vendor_door(
    client: TestClient, db: Session, monkeypatch
) -> None:
    db.add(VendorApplication(email="chef@gmail.com", status="approved"))
    db.commit()

    _fake_google(
        monkeypatch,
        {"sub": "456", "email": "chef@gmail.com", "email_verified": True, "name": "Chef"},
    )

    response = client.get("/api/auth/google/vendor/callback", follow_redirects=False)
    assert response.status_code == 302
    assert "orderup_session" in response.cookies

    body = client.get("/api/auth/me").json()
    assert body["role"] == ROLE_VENDOR


def test_an_administrator_can_come_through_the_vendor_door(
    client: TestClient, db: Session, monkeypatch
) -> None:
    _fake_google(
        monkeypatch,
        {
            "sub": "789",
            "email": "boss@test.local",
            "email_verified": True,
            "name": "Boss",
        },
    )

    response = client.get("/api/auth/google/vendor/callback", follow_redirects=False)
    assert response.status_code == 302
    assert "orderup_session" in response.cookies

    body = client.get("/api/auth/me").json()
    assert body["role"] == ROLE_ADMIN


def test_the_consumer_door_still_accepts_a_consumer(
    client: TestClient, db: Session, monkeypatch
) -> None:
    """The consumer door is the open one; the vendor door is not."""
    _fake_google(
        monkeypatch,
        {
            "sub": "123",
            "email": "student@gapp.nthu.edu.tw",
            "email_verified": True,
            "name": "Student",
        },
    )

    response = client.get("/api/auth/google/callback", follow_redirects=False)
    assert response.status_code == 302
    assert "orderup_session" in response.cookies
    assert client.get("/api/auth/me").json()["role"] == ROLE_CONSUMER


def test_an_unknown_address_is_told_it_is_not_allowed(
    client: TestClient, db: Session, monkeypatch
) -> None:
    """The refusal has to say why, in words the interface can translate."""
    _fake_google(
        monkeypatch,
        {
            "sub": "999",
            "email": "stranger@gmail.com",
            "email_verified": True,
            "name": "Stranger",
        },
    )

    response = client.get("/api/auth/google/vendor/callback", follow_redirects=False)
    assert response.status_code == 302
    assert "error=not_allowed" in response.headers["location"]
    assert "orderup_session" not in response.cookies


def test_the_vendor_door_sends_a_failure_back_to_its_own_page(
    client: TestClient, db: Session, monkeypatch
) -> None:
    """A bogus state must not land on the consumer sign-in page."""
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "google_client_id", "test-id", raising=False)
    monkeypatch.setattr(settings, "google_client_secret", "test-secret", raising=False)

    response = client.get("/api/auth/google/vendor/callback?code=x&state=y", follow_redirects=False)
    assert response.status_code == 302
    assert "/vendor/signin" in response.headers["location"]
