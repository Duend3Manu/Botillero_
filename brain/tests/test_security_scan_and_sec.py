"""Pruebas de !analiza (VirusTotal) y !sec (cortes de energía)."""

from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from app.config import settings
from app.services import security_scan_service, utility_service


@pytest.mark.anyio
async def test_analyze_url_formats_stats(monkeypatch) -> None:
    monkeypatch.setattr(settings, "virustotal_api_key", "fake-vt-key")
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "data": {"attributes": {"last_analysis_stats": {"malicious": 0, "suspicious": 1, "harmless": 70}}}
    }
    mock_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get.return_value = mock_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        res = await security_scan_service.analyze_url("ejemplo.cl")

    assert "Maliciosos: *0*" in res
    assert "Sospechosos: *1*" in res


@pytest.mark.anyio
async def test_get_sec_formats_regions() -> None:
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{"NOMBRE_REGION": "Metropolitana", "CLIENTES_AFECTADOS": 1200}]
    mock_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.post.return_value = mock_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        res = await utility_service.get_sec()

    assert "Metropolitana" in res
    assert "1.200" in res


@pytest.mark.anyio
async def test_get_sec_rm_filters_by_region() -> None:
    mock_resp = MagicMock()
    mock_resp.json.return_value = [
        {"NOMBRE_REGION": "Metropolitana", "NOMBRE_COMUNA": "Santiago", "CLIENTES_AFECTADOS": 1200},
        {"NOMBRE_REGION": "Valparaíso", "NOMBRE_COMUNA": "Viña del Mar", "CLIENTES_AFECTADOS": 300},
    ]
    mock_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.post.return_value = mock_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        res = await utility_service.get_sec("Metropolitana")

    assert "METROPOLITANA" in res
    assert "Santiago" in res
    assert "Viña del Mar" not in res
