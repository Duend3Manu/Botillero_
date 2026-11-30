"""Gestión de cumpleaños en SQLite (!cumpleaños)."""

from datetime import datetime
from pathlib import Path
import re
from typing import List, Optional
from app.db.database import db_session, init_db

DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def handle_birthday_command(
    args: str,
    sender_id: str,
    chat_id: str,
    db_path: Optional[Path] = None,
) -> str:
    """Guarda un cumpleaños (DD/MM/AAAA) o lista los registrados."""
    init_db(db_path)
    cleaned = args.strip()

    if not cleaned:
        with db_session(db_path) as conn:
            rows = conn.execute(
                "SELECT userId, day, month, year FROM birthdays ORDER BY month, day LIMIT 20"
            ).fetchall()
        if not rows:
            return "🎂 No hay cumpleaños registrados. Usa `!cumpleaños DD/MM/AAAA`."
        lines = ["🎂 *CUMPLEAÑOS REGISTRADOS*\n"]
        for r in rows:
            tag = r["userId"].split("@")[0]
            lines.append(f"• {r['day']:02d}/{r['month']:02d}/{r['year']} — @{tag}")
        return "\n".join(lines)

    match = DATE_RE.match(cleaned)
    if not match:
        return "Formato inválido. Usa `!cumpleaños DD/MM/AAAA` (ej: `!cumpleaños 15/08/1995`)."

    day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
    try:
        datetime(year=year, month=month, day=day)
    except ValueError:
        return "❌ Esa fecha no es válida."

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO birthdays (userId, day, month, year, groupId)
            VALUES (?, ?, ?, ?, ?)
            """,
            (sender_id, day, month, year, chat_id),
        )
    return f"🎉 ¡Cumpleaños guardado para el *{day:02d}/{month:02d}/{year}*!"


def get_todays_birthdays(db_path: Optional[Path] = None) -> List[dict]:
    """Devuelve los cumpleaños del día actual."""
    init_db(db_path)
    now = datetime.now()
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT userId, day, month, year, groupId FROM birthdays WHERE day = ? AND month = ?",
            (now.day, now.month),
        ).fetchall()
    return [dict(r) for r in rows]


async def send_birthday_greetings(db_path: Optional[Path] = None) -> int:
    """Envía un saludo a quienes cumplen años hoy, etiquetándolos."""
    from app.config import settings
    import httpx

    rows = get_todays_birthdays(db_path)
    sent = 0
    async with httpx.AsyncClient(timeout=8.0) as client:
        for row in rows:
            chat_id = row.get("groupId") or settings.notification_group_id
            if not chat_id:
                continue
            user_id = row["userId"]
            tag = user_id.split("@")[0]
            text = f"🎂 ¡Feliz cumpleaños @{tag}! 🎉🥳\n\nQue tengas un gran día. 🎈"
            try:
                resp = await client.post(
                    f"{settings.bridge_url}/send",
                    headers={"X-Botillero-Token": settings.internal_token},
                    json={"chat_id": chat_id, "text": text, "mentions": [user_id]},
                )
                if resp.status_code == 200:
                    sent += 1
            except Exception:
                continue
    return sent
