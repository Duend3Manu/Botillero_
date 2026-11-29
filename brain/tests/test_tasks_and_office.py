"""Pruebas de tareas programadas, incidentes anti-spam y Oficina Virtual 3D."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from app.config import settings
from app.db.database import init_db
from app.main import app
from app.services import scheduler_service
from app.services.monitor_service import register_incident_and_check_alert, run_sqlite_backup
from app.services.script_runner import ScriptResult

client = TestClient(app)
HEADERS = {"X-Botillero-Token": settings.internal_token}


def test_incident_anti_spam_suppresses_repeated_alerts(tmp_path: Path) -> None:
    db_file = tmp_path / "incidents.db"
    first = register_incident_and_check_alert("scheduler", "task:metro_check", "Timeout", db_path=db_file)
    second = register_incident_and_check_alert("scheduler", "task:metro_check", "Timeout", db_path=db_file)
    assert first is True
    assert second is False


def test_sqlite_backup_and_pruning(tmp_path: Path) -> None:
    db_file = tmp_path / "source.db"
    backups_dir = tmp_path / "backups"
    init_db(db_file)

    created = run_sqlite_backup(db_path=db_file, backups_dir=backups_dir, max_backups=2)
    assert created.exists()


def test_office_state_and_incident_resolution(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "office.db"
    monkeypatch.setattr(settings, "db_path", db_file)
    init_db(db_file)

    register_incident_and_check_alert("script_runner", "script:test.py", "Fallo X", db_path=db_file)

    resp = client.get("/api/v1/office/state", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["summary"]["total_agents"] == 6
    assert data["summary"]["open_incidents"] == 1

    resolve_resp = client.post("/api/v1/office/incidents/1/resolve", headers=HEADERS)
    assert resolve_resp.status_code == 200
    assert resolve_resp.json()["data"]["status"] == "resolved"

    after_resp = client.get("/api/v1/office/state", headers=HEADERS)
    assert after_resp.json()["data"]["summary"]["open_incidents"] == 0


def test_office_3d_static_frontend_is_served() -> None:
    resp = client.get("/office/")
    assert resp.status_code == 200
    assert "BoTillero 2.0" in resp.text
    assert "office3d.js" in resp.text


@pytest.mark.anyio
async def test_stack_health_aggregates_services(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "db_path", tmp_path / "stack.db")
    init_db(tmp_path / "stack.db")

    bridge_resp = MagicMock()
    bridge_resp.status_code = 200
    bridge_resp.json.return_value = {"ok": True, "connected": True}

    n8n_resp = MagicMock()
    n8n_resp.status_code = 200

    mock_get = AsyncMock()
    mock_get.side_effect = [bridge_resp, n8n_resp]
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get = mock_get

    with patch("httpx.AsyncClient", return_value=mock_client):
        resp = client.get("/api/v1/monitor/stack", headers=HEADERS)

    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["brain"]["ok"] is True
    assert data["bridge"]["ok"] is True
    assert data["n8n"]["ok"] is True


@pytest.mark.anyio
async def test_scheduler_execute_task_metro_ok() -> None:
    fake = ScriptResult(code=0, stdout="Metro operativo", stderr="", duration_ms=5)
    with patch("app.services.script_runner.run_script", new=AsyncMock(return_value=fake)):
        result = await scheduler_service.execute_task("metro_check")

    assert result["status"] == "ok"
    assert result["summary"] == "Metro operativo"


@pytest.mark.anyio
async def test_scheduler_execute_task_unknown() -> None:
    result = await scheduler_service.execute_task("noexiste")

    assert result["status"] == "error"
    assert "desconocida" in result["error"]


def test_scripts_health_summary() -> None:
    import asyncio

    from app.services import scripts_health_service

    async def fake_run(script_name, args=None, timeout_seconds=20):
        if script_name == "table.py":
            return ScriptResult(code=0, stdout="Tabla OK", stderr="", duration_ms=5)
        return ScriptResult(code=1, stdout="", stderr="error", duration_ms=5)

    async def scenario():
        with patch("app.services.script_runner.run_script", new=fake_run):
            return await scripts_health_service.check_scripts()

    result = asyncio.run(scenario())

    assert result["results"]["tabla"]["ok"] is True
    assert result["results"]["metro"]["ok"] is False
    assert result["failed"] >= 1
