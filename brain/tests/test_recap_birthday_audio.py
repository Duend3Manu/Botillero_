"""Pruebas de recap, cumpleaños y resolución de audios mp3."""

from pathlib import Path
from unittest.mock import AsyncMock, patch
import pytest
from app.services import audio_service, birthday_service, recap_service
from app.services.command_router import route_command_full


def test_birthday_save_and_list(tmp_path: Path) -> None:
    db_file = tmp_path / "bday.db"
    res = birthday_service.handle_birthday_command(
        "15/08/1995", "111@s.whatsapp.net", "999@g.us", db_path=db_file
    )
    assert "15/08/1995" in res

    listed = birthday_service.handle_birthday_command(
        "", "111@s.whatsapp.net", "999@g.us", db_path=db_file
    )
    assert "15/08/1995" in listed


def test_audio_catalog_and_lookup(tmp_path: Path) -> None:
    (tmp_path / "lunes.mp3").write_bytes(b"fake-mp3")
    listing = audio_service.list_audios(mp3_dir=tmp_path)
    assert "!lunes" in listing
    assert audio_service.find_audio_path("LUNES", mp3_dir=tmp_path) is not None
    assert audio_service.find_audio_path("inexistente", mp3_dir=tmp_path) is None


@pytest.mark.anyio
async def test_recap_summarizes_buffered_messages() -> None:
    chat_id = "grupo-recap@g.us"
    recap_service.add_message(chat_id, "Manu", "Acordamos juntarnos el viernes")
    recap_service.add_message(chat_id, "Bot", "!ping")  # ignorado

    with patch("app.services.ai_service.ask_gemini", new=AsyncMock(return_value="Resumen: junta el viernes")) as mock_ai:
        res = await route_command_full("!recap", chat_id=chat_id)
        assert res is not None
        assert "junta el viernes" in res.reply_text
        mock_ai.assert_awaited_once()
