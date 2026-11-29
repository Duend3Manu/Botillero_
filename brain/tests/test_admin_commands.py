"""Pruebas de comandos administrativos y tareas programadas due."""

from pathlib import Path
from fastapi.testclient import TestClient
from app.config import settings
from app.main import app
from app.services import admin_service

client = TestClient(app)
HEADERS = {"X-Botillero-Token": settings.internal_token}


def test_admin_commands_parse_actions() -> None:
    r_add = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "admin@s.whatsapp.net",
            "text": "!agregar +56 9 1234 5678",
            "is_group": True,
        },
    )
    assert r_add.status_code == 200
    assert r_add.json()["data"]["action"] == "add_participant"
    assert r_add.json()["data"]["action_payload"]["participant"] == "56912345678@s.whatsapp.net"

    r_ban = client.post(
        "/api/v1/whatsapp/events",
        headers=HEADERS,
        json={
            "event_type": "message",
            "chat_id": "123@g.us",
            "sender_id": "admin@s.whatsapp.net",
            "text": "!ban 15",
            "is_group": True,
        },
    )
    assert r_ban.status_code == 200
    assert r_ban.json()["data"]["action"] == "ban_temp"
    assert r_ban.json()["data"]["action_payload"]["minutes"] == 15


def test_due_tasks_lifecycle(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "tasks.db"
    monkeypatch.setattr(settings, "db_path", db_file)

    task_id = admin_service.schedule_unban("123@g.us", "555@s.whatsapp.net", minutes=0, db_path=db_file)
    due = client.get("/api/v1/tasks/due", headers=HEADERS)
    assert due.status_code == 200
    assert len(due.json()["data"]) == 1
    assert due.json()["data"][0]["id"] == task_id

    done = client.post(f"/api/v1/tasks/{task_id}/complete", headers=HEADERS)
    assert done.status_code == 200
    assert done.json()["data"]["completed"] is True

    due_after = client.get("/api/v1/tasks/due", headers=HEADERS)
    assert due_after.json()["data"] == []
