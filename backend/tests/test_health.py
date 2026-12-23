"""Smoke tests for the API meta endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_reports_ok(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "OrderUp"


def test_public_config_exposes_app_name(client: TestClient) -> None:
    response = client.get("/api/config")
    assert response.status_code == 200
    body = response.json()
    assert body["app_name"] == "OrderUp"
    assert "en" in body["supported_langs"]
    assert "zh_TW" in body["supported_langs"]


def test_i18n_bundles_are_served_for_both_languages(client: TestClient) -> None:
    english = client.get("/api/i18n/en").json()
    chinese = client.get("/api/i18n/zh_TW").json()

    assert english["app.name"] == "OrderUp"
    assert english["nav.cart"] == "Cart"
    assert chinese["nav.cart"] == "購物車"
    assert chinese["order.status.ready"] == "可取餐"


def test_unknown_api_route_returns_json_not_the_spa(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_session_middleware_is_installed() -> None:
    """Authlib needs the Starlette session to keep the OAuth state."""
    from app.main import app

    installed = [middleware.cls.__name__ for middleware in app.user_middleware]
    assert "SessionMiddleware" in installed


def test_google_login_reports_missing_configuration(client: TestClient) -> None:
    """Without credentials the endpoint must explain itself, not crash."""
    response = client.get("/api/auth/google/login")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"


def test_google_callback_reports_missing_configuration(client: TestClient) -> None:
    """The callback must not raise a 500 when OAuth is not set up."""
    response = client.get("/api/auth/google/callback?code=fake&state=fake")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"
