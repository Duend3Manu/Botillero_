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
    mock_resp.json.return_value = {
        "valido": True,
        "info": {
            "Respuesta": {
                "plate": "ABCD12",
                "brand": "SUZUKI",
                "model": "SWIFT",
                "year": 2020,
                "ROBO_IG": {"ok": True},
            }
        },
    }
    mock_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get.return_value = mock_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        res = await route_command_full("!pat abcd12")
        assert res is not None
        assert "*Marca:* SUZUKI" in res.reply_text
        assert "*Modelo:* SWIFT" in res.reply_text
        assert "Sin encargo por robo en redes sociales" in res.reply_text
        mock_client.__aenter__.return_value.get.assert_awaited_once_with(
            "https://infoflow.cloud/patlite.php",
            params={"pat": "ABCD12"},
            headers={"User-Agent": "BotilleroBot/1.0"},
        )


@pytest.mark.anyio
async def test_pat_retries_api_failures() -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = extras_service.httpx.HTTPError(
        "service unavailable"
    )
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get.return_value = mock_resp

    with (
        patch("httpx.AsyncClient", return_value=mock_client),
        patch(
            "app.services.extras_service.asyncio.sleep", new_callable=AsyncMock
        ) as sleep,
    ):
        reply = await extras_service.get_patente("ABCD12")

    assert "alta demanda" in reply
    assert mock_client.__aenter__.return_value.get.await_count == 5
    assert sleep.await_count == 4


@pytest.mark.anyio
async def test_nic_validation() -> None:
    bad_nic = await route_command("!nic google.com")
    assert ".cl" in bad_nic
