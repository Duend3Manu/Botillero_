"""Fixtures globales de pytest.

Aísla la base de datos SQLite de cada prueba en un directorio temporal para que
la suite nunca escriba en el ``messages.db`` real del proyecto.
"""

import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def _isolate_db(tmp_path, monkeypatch):
    """Redirige ``settings.db_path`` a un archivo temporal durante cada prueba."""
    db_file = tmp_path / "test_messages.db"
    monkeypatch.setattr(settings, "db_path", db_file)
    monkeypatch.setattr(settings, "groq_commands", False)
    monkeypatch.setattr(settings, "legacy_json_sync", False)
    yield db_file
