"""Pruebas del endpoint de eventos de WhatsApp."""

from pathlib import Path
from fastapi.testclient import TestClient
from app.config import settings
from app.main import app

client = TestClient(app)
HEADERS = {"X-Botillero-Token": settings.internal_token}


def test_whatsapp_event_requires_token() -> None:
    response = client.post(
        "/api/v1/whatsapp/events",
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "456@s.whatsapp.net",
            "text": "!ping",
        },
    )
    assert response.status_code == 401


def test_whatsapp_event_ping_replies(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "wa_test.db")
    response = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "456@s.whatsapp.net",
            "text": "!ping",
            "is_group": True,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert "BoTillero 2.0" in body["data"]["reply_text"]


def test_whatsapp_event_normal_message_returns_null_reply() -> None:
    response = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "456@s.whatsapp.net",
            "text": "hola grupo",
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["reply_text"] is None
