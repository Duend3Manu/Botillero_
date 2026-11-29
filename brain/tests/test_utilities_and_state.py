"""Pruebas de utilidades HTTP y persistencia de estado en SQLite."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from app.services import state_service, utility_service


def test_tickets_and_counters_lifecycle(tmp_path: Path) -> None:
    db_file = tmp_path / "state.db"

    state_service.record_group_message("123@g.us", "u1@lid", "Manu", db_path=db_file)
    state_service.record_group_message("123@g.us", "u1@lid", "Manu", db_path=db_file)
    ranking = state_service.get_group_ranking("123@g.us", db_path=db_file)
    assert "Manu" in ranking
    assert "2 msgs" in ranking

    created = state_service.handle_ticket_command("Arreglar Docker", db_path=db_file)
    assert "#1" in created
    listed = state_service.handle_ticket_command("", db_path=db_file)
    assert "Arreglar Docker" in listed
    resolved = state_service.handle_ticket_command("r 1", db_path=db_file)
    assert "resuelto" in resolved.lower()


def test_last_activity_lookup(tmp_path: Path) -> None:
    db_file = tmp_path / "state.db"
    state_service.record_group_message("123@g.us", "56911111111@lid", "Manu", db_path=db_file)

    by_name = state_service.get_last_activity("123@g.us", "Manu", db_path=db_file)
    assert "Manu" in by_name
    assert "activo" in by_name

    by_number = state_service.get_last_activity("123@g.us", "56911111111", db_path=db_file)
    assert "Manu" in by_number

    missing = state_service.get_last_activity("123@g.us", "Nadie", db_path=db_file)
    assert "No tengo registro" in missing


@pytest.mark.anyio
async def test_get_sismos_formats_response() -> None:
    mock_resp = MagicMock()
    mock_resp.json.return_value = [
        {"Magnitud": "4.5 M", "RefGeografica": "20 km al O de Santiago", "Fecha": "2026-11-28"}
    ]
    mock_resp.raise_for_status.return_value = None

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value.get.return_value = mock_resp

    with patch("httpx.AsyncClient", return_value=mock_client):
        result = await utility_service.get_sismos()

    assert "4.5 M" in result
    assert "Santiago" in result
