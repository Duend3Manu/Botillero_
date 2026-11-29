"""Autosupervisión, estado de agentes e historial de incidentes sin spam."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import time
from typing import Optional
import httpx
from app.config import PROJECT_ROOT, settings
from app.db.database import db_session, init_db

ALERT_COOLDOWN_MS = 30 * 60 * 1000  # 30 minutos entre alertas del mismo error


def set_agent_state(
    agent_id: str,
    status: str,
    current_task: str,
    db_path: Optional[Path] = None,
) -> None:
    """Actualiza el estado real de un agente y registra el evento en la oficina."""
    init_db(db_path)
    now_ms = int(time.time() * 1000)
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE agent_states
            SET status = ?, current_task = ?, updated_at = ?
            WHERE agent_id = ?
            """,
            (status, current_task, now_ms, agent_id),
        )
        conn.execute(
            """
            INSERT INTO office_events (agent_id, event_type, summary, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (agent_id, status, current_task, now_ms),
        )


def register_incident_and_check_alert(
    component: str,
    error_key: str,
    message: str,
    db_path: Optional[Path] = None,
    cooldown_ms: int = ALERT_COOLDOWN_MS,
) -> bool:
    """Registra o incrementa un incidente y devuelve True solo si corresponde alertar."""
    init_db(db_path)
    now_ms = int(time.time() * 1000)
    should_alert = False

    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT id, last_notified_at FROM incidents WHERE error_key = ?",
            (error_key,),
        ).fetchone()

        if row is None:
            should_alert = True
            conn.execute(
                """
                INSERT INTO incidents (
                    component, error_key, message, count, first_seen, last_seen, last_notified_at, status
                ) VALUES (?, ?, ?, 1, ?, ?, ?, 'open')
                """,
                (component, error_key, message[:500], now_ms, now_ms, now_ms),
            )
        else:
            last_notified = int(row["last_notified_at"] or 0)
            should_alert = (now_ms - last_notified) >= cooldown_ms
            new_notified = now_ms if should_alert else last_notified
            conn.execute(
                """
                UPDATE incidents
                SET message = ?, count = count + 1, last_seen = ?, last_notified_at = ?, status = 'open'
                WHERE id = ?
                """,
                (message[:500], now_ms, new_notified, row["id"]),
            )

    return should_alert


async def send_whatsapp_alert(text: str) -> bool:
    """Envía una alerta al grupo de notificaciones vía bridge-wa."""
    if not settings.notification_group_id:
        return False
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                f"{settings.bridge_url}/send",
                headers={"X-Botillero-Token": settings.internal_token},
                json={"chat_id": settings.notification_group_id, "text": text},
            )
            return resp.status_code == 200
    except Exception:
        return False


def run_sqlite_backup(
    db_path: Optional[Path] = None,
    backups_dir: Optional[Path] = None,
    max_backups: int = 14,
) -> Path:
    """Crea un respaldo consistente de SQLite y poda los más antiguos."""
    source_path = Path(db_path or settings.db_path)
    target_dir = Path(backups_dir or (PROJECT_ROOT / "backups"))
    target_dir.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    dest_path = target_dir / f"messages-{stamp}.db"

    src = sqlite3.connect(str(source_path))
    dst = sqlite3.connect(str(dest_path))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    existing = sorted(target_dir.glob("messages-*.db"), reverse=True)
    for old_file in existing[max_backups:]:
        old_file.unlink(missing_ok=True)

    return dest_path
