"""Lógica de administración de grupos y baneos temporales en SQLite."""

import json
from pathlib import Path
import re
import time
from typing import Optional
from app.db.database import db_session, init_db


def schedule_unban(
    chat_id: str,
    participant_id: str,
    minutes: int,
    db_path: Optional[Path] = None,
) -> int:
    """Guarda una tarea de desbaneo en scheduled_tasks."""
    init_db(db_path)
    now_ms = int(time.time() * 1000)
    run_at = now_ms + (minutes * 60 * 1000)
    payload = json.dumps({"chatId": chat_id, "participantId": participant_id})
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO scheduled_tasks (type, payload, run_at, created_at)
            VALUES ('unban', ?, ?, ?)
            """,
            (payload, run_at, now_ms),
        )
        return int(cur.lastrowid)


def normalize_phone_jid(raw_phone: str) -> Optional[str]:
    """Limpia un número telefónico y lo convierte a JID de WhatsApp."""
    digits = re.sub(r"\D", "", raw_phone or "")
    if len(digits) < 8:
        return None
    return f"{digits}@s.whatsapp.net"


def get_due_tasks(limit: int = 20, db_path: Optional[Path] = None) -> list[dict]:
    """Devuelve tareas vencidas listas para ejecutar."""
    init_db(db_path)
    now_ms = int(time.time() * 1000)
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT id, type, payload, run_at, created_at FROM scheduled_tasks WHERE run_at <= ? ORDER BY run_at ASC LIMIT ?",
            (now_ms, limit),
        ).fetchall()
    result = []
    for r in rows:
        item = dict(r)
        item["payload"] = json.loads(item["payload"])
        result.append(item)
    return result


def complete_task(task_id: int, db_path: Optional[Path] = None) -> bool:
    """Elimina una tarea programada tras completarse."""
    init_db(db_path)
    with db_session(db_path) as conn:
        cur = conn.execute("DELETE FROM scheduled_tasks WHERE id = ?", (task_id,))
        return cur.rowcount > 0
