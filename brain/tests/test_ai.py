"""Pruebas de IA (Groq) y retiro del comando !ia."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services.command_router import route_command

client = TestClient(app)
HEADERS = {"X-Botillero-Token": settings.internal_token}


def test_groq_endpoint_returns_text() -> None:
    with patch("app.services.groq_service.ask_groq", new=AsyncMock(return_value="Hola")):
        resp = client.post("/api/v1/ai/groq", headers=HEADERS, json={"prompt": "saluda"})
    assert resp.status_code == 200
    assert resp.json()["data"]["text"] == "Hola"


def test_groq_endpoint_reports_unavailable() -> None:
    with patch("app.services.groq_service.ask_groq", new=AsyncMock(return_value=None)):
        resp = client.post("/api/v1/ai/groq", headers=HEADERS, json={"prompt": "saluda"})
    assert resp.status_code == 200
    assert resp.json()["ok"] is False


@pytest.mark.anyio
async def test_ia_command_removed() -> None:
    assert await route_command("!ia hola") is None
