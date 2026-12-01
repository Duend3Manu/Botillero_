"""Pruebas del despachador de comandos y alias en Python."""

from unittest.mock import AsyncMock, patch
import pytest
from app.services import command_router
from app.services.command_router import (
    BOT_MENTION_RESPONSES,
    ONCE_MENTION_RESPONSE,
    build_menu,
    command_help,
    parse_command,
    route_command,
    route_command_full,
)
from app.services.script_runner import ScriptResult


def test_parse_command_handles_aliases_and_phrases() -> None:
    assert parse_command("!ligatabla") == ("tabla", "")
    assert parse_command("/whois google.cl") == ("whois", "google.cl")
    assert parse_command("oe revisa el !metro ahora")[0] == "metro"
    assert parse_command("hola sin comando") is None
    assert parse_command("!selecciontabla") == ("tclasi", "")
    assert parse_command("!seleccionpartidos") == ("clasi", "")
    assert parse_command("!grupos") == ("cliga", "")
    assert parse_command("!año nuevo") == ("añonuevo", "nuevo")
    assert parse_command("!anio") == ("añonuevo", "")


@pytest.mark.anyio
async def test_route_command_validates_missing_args() -> None:
    reply = await route_command("!horoscopo")
    assert "escribe un signo" in reply.lower()

    whois_reply = await route_command("!whois")
    assert "indica un dominio" in whois_reply.lower()


@pytest.mark.anyio
async def test_route_command_executes_mapped_script() -> None:
    fake_result = ScriptResult(code=0, stdout="🚇 Metro operativo", stderr="", duration_ms=50)
    with patch("app.services.script_runner.run_script", new=AsyncMock(return_value=fake_result)) as mock_run:
        reply = await route_command("!metro")
        assert reply == "🚇 Metro operativo"
        mock_run.assert_awaited_once_with("metro.py", [], timeout_seconds=30)


@pytest.mark.anyio
async def test_route_command_dispatches_football_scripts() -> None:
    mapping = {
        "!tclasi": ("tclasi.py", "🏆 *Clasificatorias Sudamericanas*"),
        "!clasi": ("clasi.py", "🇨🇱 *Próximos Partidos*"),
        "!cliga": ("cliga.py", "🏆 *Grupos Copa de la Liga*"),
        "!liga": ("liga.py", "🏆 *Copa de la Liga*"),
    }
    for text, (script_name, sample) in mapping.items():
        fake_result = ScriptResult(code=0, stdout=sample, stderr="", duration_ms=50)
        with patch(
            "app.services.script_runner.run_script", new=AsyncMock(return_value=fake_result)
        ) as mock_run:
            reply = await route_command(text)
            assert reply == sample
            mock_run.assert_awaited_once_with(script_name, [], timeout_seconds=30)


def test_menu_lists_all_categories() -> None:
    menu = build_menu()
    for section in ["SERVICIOS", "INFORMACIÓN", "FÚTBOL", "ENTRETENIMIENTO", "GRUPO Y ESTADO"]:
        assert section in menu
    for cmd in ["!tclasi", "!liga", "!actividad", "!ayuda"]:
        assert cmd in menu


def test_command_help_returns_description() -> None:
    assert "Tabla de clasificatorias" in command_help("tclasi")
    assert command_help("comando-inexistente") is None


@pytest.mark.anyio
async def test_route_command_menu_and_ayuda() -> None:
    menu = await route_command("!menu")
    assert "COMANDOS ACTIVOS" in menu
    assert "!actividad" in menu

    help_reply = await route_command("!ayuda tclasi")
    assert "Tabla de clasificatorias" in help_reply

    unknown = await route_command("!ayuda noexiste")
    assert "No encontré" in unknown


@pytest.mark.anyio
async def test_route_command_actividad_requires_group() -> None:
    reply = await route_command("!actividad Manu")
    assert "solo funciona en grupos" in reply


@pytest.mark.anyio
async def test_route_command_actividad_uses_mention(tmp_path, monkeypatch) -> None:
    from app.config import settings
    from app.services import state_service

    db_file = tmp_path / "act.db"
    monkeypatch.setattr(settings, "db_path", db_file)
    state_service.record_group_message(
        "123@g.us", "56911111111@s.whatsapp.net", "Manu", db_path=db_file
    )

    reply = await route_command(
        "!actividad", chat_id="123@g.us", mentioned_ids=["56911111111@s.whatsapp.net"]
    )
    assert "Manu" in reply


@pytest.mark.anyio
async def test_precio_and_oferta_removed() -> None:
    assert await route_command("!precio") is None
    assert await route_command("!oferta") is None
    assert await route_command("!desc") is None
    assert await route_command("!producto") is None


@pytest.mark.anyio
async def test_horoscope_returns_image_media() -> None:
    fake_result = ScriptResult(code=0, stdout="*Aries* ♈️\n\nTexto", stderr="", duration_ms=10)
    with patch("app.services.script_runner.run_script", new=AsyncMock(return_value=fake_result)):
        res = await route_command_full("!horoscopo aries")

    assert res is not None
    assert res.media_type == "image"
    assert res.media_path is not None and "aries.jpg" in res.media_path


@pytest.mark.anyio
async def test_audio_command_returns_audio_media() -> None:
    with patch(
        "app.services.command_router.audio_service.find_audio_paths",
        return_value=["/app/mp3/caballo.mp3"],
    ), patch(
        "app.services.command_router.audio_service.get_audio_reaction",
        return_value="🏳️‍🌈",
    ):
        result = await route_command_full("/caballo")

    assert result is not None
    assert result.media_type == "audio"
    assert result.media_path == "/app/mp3/caballo.mp3"
    assert result.media_paths == ["/app/mp3/caballo.mp3"]
    assert result.reaction == "🏳️‍🌈"


@pytest.mark.anyio
async def test_bot_mention_returns_a_personality_reply() -> None:
    result = await route_command_full("oye bot, ¿estás ahí?")

    assert result is not None
    assert result.reply_text in BOT_MENTION_RESPONSES
    assert result.reaction == "🤡"


@pytest.mark.anyio
async def test_bot_mention_does_not_repeat_until_all_phrases_have_been_used(monkeypatch) -> None:
    monkeypatch.setattr(command_router, "_bot_mention_responses_remaining", [])
    monkeypatch.setattr(command_router, "_last_bot_mention_response", None)
    monkeypatch.setattr(command_router.random, "shuffle", lambda responses: None)

    replies = []
    for _ in range(len(set(BOT_MENTION_RESPONSES)) + 1):
        result = await route_command_full("oye bot", chat_id="test-group")
        assert result is not None
        replies.append(result.reply_text)

    assert len(set(replies[:-1])) == len(set(BOT_MENTION_RESPONSES))
    assert replies[-1] != replies[-2]


@pytest.mark.anyio
async def test_once_mention_returns_the_legacy_style_reaction() -> None:
    result = await route_command_full("once")

    assert result is not None
    assert result.reply_text == ONCE_MENTION_RESPONSE
    assert result.reaction == "😂"


@pytest.mark.anyio
async def test_whois_normalizes_url() -> None:
    fake_result = ScriptResult(code=0, stdout="Análisis OK", stderr="", duration_ms=10)
    with patch(
        "app.services.script_runner.run_script", new=AsyncMock(return_value=fake_result)
    ) as mock_run:
        reply = await route_command("!whois https://www.google.cl/search?q=1")

    assert reply == "Análisis OK"
    mock_run.assert_awaited_once_with("net_analyzer.py", ["google.cl"], timeout_seconds=45)


@pytest.mark.anyio
@pytest.mark.parametrize("command", ["!ping", "/ping"])
async def test_ping_aliases_include_whatsapp_connection(command: str) -> None:
    with patch(
        "app.services.command_router.status_service.get_ping_status",
        return_value="Estado detallado",
    ) as mock_status:
        result = await route_command_full(
            command,
            whatsapp_connected=True,
            bridge_uptime_seconds=3600,
        )

    assert result is not None
    assert result.reply_text == "Estado detallado"
    mock_status.assert_called_once_with(True, bridge_uptime_seconds=3600)
