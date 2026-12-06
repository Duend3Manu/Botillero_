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
    mock_time_resp = MagicMock()
    mock_time_resp.json.return_value = [{"FECHA": "30/11/2026 23:32"}]
    mock_time_resp.raise_for_status.return_value = None

    mock_data_resp = MagicMock()
    mock_data_resp.json.return_value = [{"NOMBRE_REGION": "Metropolitana", "CLIENTES_AFECTADOS": 1200}]
    mock_data_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.post.side_effect = [mock_time_resp, mock_data_resp]

    with patch("httpx.AsyncClient", return_value=mock_client):
        res = await utility_service.get_sec()

    assert mock_client.__aenter__.return_value.post.call_count == 2
    assert mock_client.__aenter__.return_value.post.call_args_list[1].args[0].endswith("GetPorFecha")
    assert mock_client.__aenter__.return_value.post.call_args_list[1].kwargs["json"] == {
        "anho": 2026,
        "mes": 11,
        "dia": 30,
        "hora": 23,
    }
    assert "Metropolitana" in res
    assert "1.200" in res
    assert "🚨 *Metropolitana:* 1.200 clientes afectados" in res


@pytest.mark.anyio
async def test_get_sec_rm_filters_by_region() -> None:
    mock_time_resp = MagicMock()
    mock_time_resp.json.return_value = [{"FECHA": "30/11/2026 23:32"}]
    mock_time_resp.raise_for_status.return_value = None

    mock_data_resp = MagicMock()
    mock_data_resp.json.return_value = [
        {"NOMBRE_REGION": "Metropolitana", "NOMBRE_COMUNA": "Santiago", "CLIENTES_AFECTADOS": 1200},
        {"NOMBRE_REGION": "Valparaíso", "NOMBRE_COMUNA": "Viña del Mar", "CLIENTES_AFECTADOS": 300},
    ]
    mock_data_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.post.side_effect = [mock_time_resp, mock_data_resp]

    with patch("httpx.AsyncClient", return_value=mock_client):
        res = await utility_service.get_sec("Metropolitana")

    assert "METROPOLITANA" in res
    assert "🚨 *Santiago:* 1.200 clientes afectados" in res
    assert "Viña del Mar" not in res
