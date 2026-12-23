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
