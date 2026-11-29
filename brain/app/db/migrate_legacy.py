"""Migración idempotente de datos desde archivos JSON antiguos hacia SQLite."""

import json
from pathlib import Path
from typing import Dict, Optional
from app.config import PROJECT_ROOT
from app.db.database import db_session, init_db


def migrate_legacy_json(
    db_path: Optional[Path] = None,
    root_dir: Optional[Path] = None,
) -> Dict[str, int]:
    """Importa ticket.json, casos.json y message_counters.json sin duplicar registros."""
    base = Path(root_dir or PROJECT_ROOT)
    init_db(db_path)
    stats = {"tickets": 0, "casos": 0, "counters": 0}

    with db_session(db_path) as conn:
        tickets_file = base / "ticket.json"
        if tickets_file.exists():
            tickets = json.loads(tickets_file.read_text(encoding="utf-8"))
            for item in tickets:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO tickets (text, resolved, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (
                        item.get("text", ""),
                        1 if item.get("resolved") else 0,
                        item.get("createdAt", ""),
                    ),
                )
                stats["tickets"] += cur.rowcount

        casos_file = base / "casos.json"
        if casos_file.exists():
            casos = json.loads(casos_file.read_text(encoding="utf-8"))
            for item in casos:
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO casos (descripcion, enlace)
                    VALUES (?, ?)
                    """,
                    (item.get("descripcion", ""), item.get("enlace", "")),
                )
                stats["casos"] += cur.rowcount

        counters_file = base / "src" / "data" / "message_counters.json"
        if counters_file.exists():
            counters = json.loads(counters_file.read_text(encoding="utf-8"))
            for group_id, users in counters.items():
                if not isinstance(users, dict):
                    continue
                for user_id, info in users.items():
                    if not isinstance(info, dict):
                        continue
                    cur = conn.execute(
                        """
                        INSERT INTO message_counters (group_id, user_id, name, count, last_seen)
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(group_id, user_id) DO NOTHING
                        """,
                        (
                            group_id,
                            user_id,
                            info.get("name", "Usuario"),
                            int(info.get("count", 0)),
                            int(info.get("lastSeen", 0)),
                        ),
                    )
                    stats["counters"] += cur.rowcount

    return stats


if __name__ == "__main__":
    result = migrate_legacy_json()
    print(f"Migración completada: {result}")
