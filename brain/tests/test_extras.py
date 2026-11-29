"""Pruebas de comandos extra (!chiste, !18, !id, !pat)."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from app.services import extras_service
from app.services.command_router import route_command, route_command_full


def test_random_joke_and_countdowns(tmp_path: Path) -> None:
    (tmp_path / "chiste1.mp3").write_bytes(b"mp3")
    assert extras_service.get_random_joke_audio(chistes_dir=tmp_path) is not None
    assert "18 de Septiembre" in extras_service.get_countdown("18")
    assert "Navidad" in extras_service.get_countdown("navidad")


@pytest.mark.anyio
async def test_id_and_pat_commands() -> None:
    id_reply = await route_command("!id", chat_id="12345@g.us")
    assert "12345@g.us" in id_reply

    mock_resp = MagicMock()
    mock_resp.json.return_value = {"marca": "SUZUKI", "modelo": "SWIFT"}
    mock_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get.return_value = mock_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        res = await route_command_full("!pat ABCD12")
        assert res is not None
        assert "SUZUKI" in res.reply_text


@pytest.mark.anyio
async def test_nic_validation_and_deals() -> None:
    bad_nic = await route_command("!nic google.com")
    assert ".cl" in bad_nic

    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "results": [
            {
                "product_entries": [
                    {
                        "product": {"name": "SSD NVMe 1TB"},
                        "metadata": {"prices_per_currency": [{"offer_price": 59990}]},
                    }
                ]
            }
        ]
    }
    mock_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get.return_value = mock_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        deals = await route_command("!oferta ssd")
        assert "SSD NVMe 1TB" in deals
        assert "59.990" in deals
