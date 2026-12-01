"""Servicios de estado persistente en SQLite: tickets, casos y contadores."""

from datetime import datetime, timezone
from pathlib import Path
import random
import time
from typing import Optional
from app.db.database import db_session, init_db


def record_group_message(
    group_id: str,
    user_id: str,
    name: str,
    db_path: Optional[Path] = None,
) -> None:
    """Incrementa el contador de mensajes de un usuario en un grupo."""
    init_db(db_path)
    now_ms = int(time.time() * 1000)
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO message_counters (group_id, user_id, name, count, last_seen)
            VALUES (?, ?, ?, 1, ?)
            ON CONFLICT(group_id, user_id) DO UPDATE SET
                name = excluded.name,
                count = message_counters.count + 1,
                last_seen = excluded.last_seen
            """,
            (group_id, user_id, name or "Usuario", now_ms),
        )


def get_group_ranking(group_id: str, limit: int = 10, db_path: Optional[Path] = None) -> str:
    """Devuelve el ranking de mensajes del grupo."""
    init_db(db_path)
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT name, count
            FROM message_counters
            WHERE group_id = ?
            ORDER BY count DESC
            LIMIT ?
            """,
            (group_id, limit),
        ).fetchall()

    if not rows:
        return "📊 Aún no hay mensajes registrados en este grupo."

    lines = ["📊 *CONTADOR DE MENSAJES*\n"]
    for idx, row in enumerate(rows, start=1):
        lines.append(f"{idx}. *{row['name']}*: {row['count']} msgs")
    return "\n".join(lines)


def get_last_activity(group_id: str, target: str, db_path: Optional[Path] = None) -> str:
    """Devuelve la última actividad de un usuario del grupo (por nombre o número)."""
    init_db(db_path)
    query = (target or "").strip()
    if not query:
        return "ℹ️ Indica un usuario. Ej: `!actividad nombre` o `!actividad 56912345678`"

    digits = "".join(ch for ch in query if ch.isdigit())
    with db_session(db_path) as conn:
        rows = []
        if digits:
            rows = conn.execute(
                "SELECT name, last_seen FROM message_counters WHERE group_id = ? AND user_id LIKE ? ORDER BY last_seen DESC LIMIT 1",
                (group_id, f"%{digits}%"),
            ).fetchall()
        if not rows:
            rows = conn.execute(
                "SELECT name, last_seen FROM message_counters WHERE group_id = ? AND name LIKE ? ORDER BY last_seen DESC LIMIT 1",
                (group_id, f"%{query}%"),
            ).fetchall()

    if not rows:
        return f"👀 No tengo registro de *{query}* en este grupo."

    row = rows[0]
    elapsed_ms = max(0, int(time.time() * 1000) - int(row["last_seen"]))
    seconds = elapsed_ms // 1000
    if seconds < 60:
        return f"👀 *{row['name']}* estuvo activo hace {seconds} seg."
    minutes = seconds // 60
    if minutes < 60:
        return f"👀 *{row['name']}* estuvo activo hace {minutes} min."
    hours = minutes // 60
    if hours < 24:
        return f"👀 *{row['name']}* estuvo activo hace {hours} h {minutes % 60} min."
    days = hours // 24
    return f"👀 *{row['name']}* estuvo activo hace {days} días 👻"


def sync_legacy_json(db_path: Optional[Path] = None) -> None:
    """Importa ticket.json / casos.json (v1) a SQLite de forma idempotente."""
    import json
    from app.config import PROJECT_ROOT, settings

    if not settings.legacy_json_sync:
        return

    def _load(path: Path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    casos = _load(PROJECT_ROOT / "casos.json")
    tickets = _load(PROJECT_ROOT / "ticket.json")
    if not casos and not tickets:
        return
    with db_session(db_path) as conn:
        for item in casos:
            desc = (item.get("descripcion") or "").strip()
            link = (item.get("enlace") or "").strip()
            if desc and link:
                conn.execute(
                    "INSERT OR IGNORE INTO casos (descripcion, enlace) VALUES (?, ?)",
                    (desc, link),
                )
        for item in tickets:
            text = (item.get("text") or "").strip()
            if not text:
                continue
            created = item.get("createdAt") or item.get("created_at") or ""
            conn.execute(
                "INSERT OR IGNORE INTO tickets (text, resolved, created_at) VALUES (?, ?, ?)",
                (text, 1 if item.get("resolved") else 0, created),
            )


def handle_ticket_command(args: str, db_path: Optional[Path] = None) -> str:
    """Gestiona !ticket (listar, agregar o resolver)."""
    init_db(db_path)
    sync_legacy_json(db_path)
    parts = args.strip().split(maxsplit=1)
    action = parts[0].lower() if parts else ""

    with db_session(db_path) as conn:
        if not action:
            rows = conn.execute(
                "SELECT id, text, resolved FROM tickets ORDER BY id DESC LIMIT 15"
            ).fetchall()
            if not rows:
                return "📝 No hay tickets registrados. Usa `!ticket <texto>` para crear uno."
            lines = ["📝 *TICKETS*\n"]
            for r in rows:
                mark = "✅" if r["resolved"] else "⏳"
                lines.append(f"{mark} `#{r['id']}` {r['text']}")
            return "\n".join(lines)

        if action in {"r", "resolver"} and len(parts) == 2 and parts[1].isdigit():
            ticket_id = int(parts[1])
            cur = conn.execute("UPDATE tickets SET resolved = 1 WHERE id = ?", (ticket_id,))
            return (
                f"✅ Ticket `#{ticket_id}` marcado como resuelto."
                if cur.rowcount
                else f"❌ No encontré el ticket `#{ticket_id}`."
            )

        created_at = datetime.now(timezone.utc).isoformat()
        cur = conn.execute(
            "INSERT INTO tickets (text, resolved, created_at) VALUES (?, 0, ?)",
            (args.strip(), created_at),
        )
        return f"🎫 Ticket `#{cur.lastrowid}` guardado."


def handle_caso_command(args: str, db_path: Optional[Path] = None) -> str:
    """Devuelve un caso aleatorio o busca por texto en SQLite."""
    init_db(db_path)
    sync_legacy_json(db_path)
    query = args.strip()
    with db_session(db_path) as conn:
        if query:
            rows = conn.execute(
                "SELECT descripcion, enlace FROM casos WHERE descripcion LIKE ? LIMIT 3",
                (f"%{query}%",),
            ).fetchall()
        else:
            rows = conn.execute("SELECT descripcion, enlace FROM casos").fetchall()

    if not rows:
        return "❌ No encontré casos registrados con ese criterio."

    chosen = random.choice(rows) if not query else rows[0]
    return f"📁 *{chosen['descripcion']}*\n🔗 {chosen['enlace']}"


def store_message(
    message_id: str,
    body: str,
    db_path: Optional[Path] = None,
) -> None:
    """Guarda temporalmente un mensaje (5 min) para detectar ediciones o eliminaciones."""
    if not message_id or not body:
        return
    init_db(db_path)
    now_ms = int(time.time() * 1000)
    cutoff_ms = now_ms - (5 * 60 * 1000)
    with db_session(db_path) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO messages (id, body, timestamp) VALUES (?, ?, ?)",
            (message_id, body, now_ms),
        )
        conn.execute("DELETE FROM messages WHERE timestamp < ?", (cutoff_ms,))


def handle_message_edit(
    message_id: str,
    new_body: str,
    sender_name: str,
    db_path: Optional[Path] = None,
) -> Optional[str]:
    """Compara un mensaje editado contra el original guardado en SQLite."""
    if not message_id or not new_body:
        return None
    init_db(db_path)
    with db_session(db_path) as conn:
        row = conn.execute("SELECT body FROM messages WHERE id = ?", (message_id,)).fetchone()
        if not row or row["body"] == new_body:
            return None
        original = row["body"]
        conn.execute(
            "INSERT OR REPLACE INTO messages (id, body, timestamp) VALUES (?, ?, ?)",
            (message_id, new_body, int(time.time() * 1000)),
        )
    return (
        f"✏️ *{sender_name}* editó un mensaje.\n\n"
        f"*Original:* \"{original}\"\n"
        f"*Editado:* \"{new_body}\""
    )


def handle_message_delete(
    message_id: str,
    sender_name: str,
    db_path: Optional[Path] = None,
) -> Optional[str]:
    """Recupera el contenido de un mensaje eliminado si estaba en caché SQLite."""
    if not message_id:
        return None
    init_db(db_path)
    with db_session(db_path) as conn:
        row = conn.execute("SELECT body FROM messages WHERE id = ?", (message_id,)).fetchone()
    if not row:
        return None
    return f"🗑️ El usuario @{sender_name} eliminó un mensaje: {row['body']}"
