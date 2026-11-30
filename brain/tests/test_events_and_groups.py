"""Pruebas de historial de ediciones/eliminaciones y comando !todos."""

from pathlib import Path
from fastapi.testclient import TestClient
from app.config import settings
from app.main import app

client = TestClient(app)
HEADERS = {"X-Botillero-Token": settings.internal_token}


def test_message_edit_and_delete_detection(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "events.db")

    # 1. Llega mensaje original
    r1 = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "user1@s.whatsapp.net",
            "sender_name": "Manu",
            "message_id": "MSG_001",
            "text": "Nos vemos a las 8",
            "is_group": True,
        },
    )
    assert r1.status_code == 200

    # 2. El usuario edita el mensaje
    r2 = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message_edit",
            "chat_id": "123@g.us",
            "sender_id": "user1@s.whatsapp.net",
            "sender_name": "Manu",
            "message_id": "MSG_001",
            "text": "Nos vemos a las 9",
            "is_group": True,
        },
    )
    assert r2.status_code == 200
    assert "Nos vemos a las 8" in r2.json()["data"]["reply_text"]
    assert "Nos vemos a las 9" in r2.json()["data"]["reply_text"]

    # 3. El usuario elimina el mensaje
    r3 = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message_delete",
            "chat_id": "123@g.us",
            "sender_id": "user1@s.whatsapp.net",
            "sender_name": "Manu",
            "message_id": "MSG_001",
            "is_group": True,
        },
    )
    assert r3.status_code == 200
    assert "Nos vemos a las 9" in r3.json()["data"]["reply_text"]


def test_tag_all_command_returns_action() -> None:
    resp = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "user1@s.whatsapp.net",
            "text": "!todos Reunión ahora",
            "is_group": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["action"] == "tag_all"
    assert data["reply_text"] == "Reunión ahora"


def test_delete_notification_includes_text(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "del_text.db")
    client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "u@s.whatsapp.net",
            "sender_name": "Manu",
            "message_id": "TXT_1",
            "text": "ajhjsha",
            "is_group": True,
        },
    )
    resp = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message_delete",
            "chat_id": "123@g.us",
            "sender_id": "u@s.whatsapp.net",
            "sender_name": "u",
            "message_id": "TXT_1",
            "is_group": True,
        },
    )
    reply = resp.json()["data"]["reply_text"]
    assert reply is not None
    assert "eliminó un mensaje" in reply
    assert "ajhjsha" in reply


def test_delete_notification_ignores_media(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "del_media.db")
    client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "u@s.whatsapp.net",
            "sender_name": "Manu",
            "message_id": "MEDIA_1",
            "text": "foto con caption",
            "is_group": True,
            "has_media": True,
        },
    )
    resp = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message_delete",
            "chat_id": "123@g.us",
            "sender_id": "u@s.whatsapp.net",
            "sender_name": "u",
            "message_id": "MEDIA_1",
            "is_group": True,
        },
    )
    assert resp.json()["data"]["reply_text"] is None
