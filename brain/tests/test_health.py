"""Pruebas iniciales de salud y autenticación interna del cerebro FastAPI."""

from fastapi.testclient import TestClient
from app.config import settings
from app.main import app

client = TestClient(app)


def test_liveness_public() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["status"] == "up"


def test_monitor_health_requires_token() -> None:
    response = client.get("/api/v1/monitor/health")
    assert response.status_code == 401
    assert response.json()["ok"] is False


def test_monitor_health_rejects_invalid_token() -> None:
    response = client.get(
        "/api/v1/monitor/health",
        headers={"X-Botillero-Token": "token-incorrecto"},
    )
    assert response.status_code == 401


def test_monitor_health_succeeds_with_valid_token() -> None:
    response = client.get(
        "/api/v1/monitor/health",
        headers={"X-Botillero-Token": settings.internal_token},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["service"] == settings.bot_name
    assert "sqlite" in body["data"]
