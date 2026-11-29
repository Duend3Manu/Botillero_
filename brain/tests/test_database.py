"""Pruebas de inicialización SQLite y migración idempotente de JSONs."""

import json
from pathlib import Path
from app.db.database import get_connection, init_db
from app.db.migrate_legacy import migrate_legacy_json


def test_init_db_creates_tables_and_agents(tmp_path: Path) -> None:
    db_file = tmp_path / "test_messages.db"
    init_db(db_file)

    conn = get_connection(db_file)
    try:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        expected = {
            "messages",
            "api_usage",
            "birthdays",
            "scheduled_tasks",
            "message_counters",
            "tickets",
            "casos",
            "job_runs",
            "incidents",
            "agent_states",
            "office_events",
        }
        assert expected.issubset(tables)

        agents_count = conn.execute("SELECT COUNT(*) FROM agent_states").fetchone()[0]
        assert agents_count == 6
    finally:
        conn.close()


def test_migrate_legacy_json_is_idempotent(tmp_path: Path) -> None:
    db_file = tmp_path / "test_migrate.db"
    fake_root = tmp_path / "repo"
    (fake_root / "src" / "data").mkdir(parents=True)

    (fake_root / "ticket.json").write_text(
        json.dumps([{"text": "Probar v2", "resolved": False, "createdAt": "2026-01-01T00:00:00Z"}]),
        encoding="utf-8",
    )
    (fake_root / "casos.json").write_text(
        json.dumps([{"descripcion": "Caso 1", "enlace": "https://example.com/1"}]),
        encoding="utf-8",
    )
    (fake_root / "src" / "data" / "message_counters.json").write_text(
        json.dumps({"123@g.us": {"456@lid": {"name": "Manu", "count": 10, "lastSeen": 1000}}}),
        encoding="utf-8",
    )

    first = migrate_legacy_json(db_path=db_file, root_dir=fake_root)
    assert first == {"tickets": 1, "casos": 1, "counters": 1}

    second = migrate_legacy_json(db_path=db_file, root_dir=fake_root)
    assert second == {"tickets": 0, "casos": 0, "counters": 0}
