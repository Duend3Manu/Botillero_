"""Pruebas de recap, cumpleaños y resolución de audios mp3."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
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


def test_birthday_is_scoped_to_group(tmp_path: Path) -> None:
    db_file = tmp_path / "bday_scope.db"
    birthday_service.handle_birthday_command(
        "15/08/1995", "111@s.whatsapp.net", "grupoA@g.us", db_path=db_file
    )
    listed_a = birthday_service.handle_birthday_command(
        "", "111@s.whatsapp.net", "grupoA@g.us", db_path=db_file
    )
    listed_b = birthday_service.handle_birthday_command(
        "", "111@s.whatsapp.net", "grupoB@g.us", db_path=db_file
    )
    assert "15/08/1995" in listed_a
    assert "15/08/1995" not in listed_b


def test_birthday_stores_nick(tmp_path: Path) -> None:
    db_file = tmp_path / "bday_nick.db"
    res = birthday_service.handle_birthday_command(
        "7/7/2000", "222@s.whatsapp.net", "g@g.us", sender_name="Manu", db_path=db_file
    )
    assert "Manu" in res
    listed = birthday_service.handle_birthday_command(
        "", "222@s.whatsapp.net", "g@g.us", db_path=db_file
    )
    assert "Manu" in listed


def test_birthday_accepts_text_format(tmp_path: Path) -> None:
    db_file = tmp_path / "bday_text.db"
    res = birthday_service.handle_birthday_command(
        "7 de agosto de 2000", "333@s.whatsapp.net", "g@g.us", db_path=db_file
    )
    assert "07/08/2000" in res


def test_audio_catalog_and_lookup(tmp_path: Path) -> None:
    (tmp_path / "lunes.mp3").write_bytes(b"fake-mp3")
    (tmp_path / "donde.mp3").write_bytes(b"fake-mp3")
    listing = audio_service.list_audios(mp3_dir=tmp_path)
    assert listing.splitlines()[2:] == [
        "• `!aonde`",
        "• `!donde`",
        "• `!lunes`",
    ]
    assert "!lunes" in listing
    assert "!aonde" in listing
    assert audio_service.find_audio_path("LUNES", mp3_dir=tmp_path) is not None
    assert audio_service.find_audio_path("aonde", mp3_dir=tmp_path) is not None
    assert audio_service.get_audio_reaction("caballo") == "🏳️‍🌈"
    assert audio_service.find_audio_path("inexistente", mp3_dir=tmp_path) is None


def test_audio_variants_keep_both_legacy_tuesday_files(tmp_path: Path) -> None:
    (tmp_path / "martes.mp3").write_bytes(b"first")
    (tmp_path / "martes1.mp3").write_bytes(b"second")

    assert audio_service.find_audio_paths("martes", mp3_dir=tmp_path) == [
        str(tmp_path / "martes.mp3"),
        str(tmp_path / "martes1.mp3"),
    ]


@pytest.mark.anyio
async def test_send_birthday_greetings(tmp_path: Path, monkeypatch) -> None:
    from datetime import datetime

    from app.config import settings

    db_file = tmp_path / "bday_send.db"
    monkeypatch.setattr(settings, "db_path", db_file)
    now = datetime.now()
    birthday_service.handle_birthday_command(
        f"{now.day:02d}/{now.month:02d}/2000", "u@s.whatsapp.net", "g@g.us", db_path=db_file
    )

    resp = MagicMock()
    resp.status_code = 200
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.post.return_value = resp
    with patch("httpx.AsyncClient", return_value=mock_client):
        sent = await birthday_service.send_birthday_greetings(db_path=db_file)

    assert sent == 1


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
