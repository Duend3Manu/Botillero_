"""Gestión de cumpleaños en SQLite (!cumpleaños), acotada por grupo."""

from datetime import datetime
from pathlib import Path
import re
from typing import List, Optional
from app.db.database import db_session, init_db

DATE_RE = re.compile(r"^(\d{1,2})[\/\-.](\d{1,2})[\/\-.](\d{4})$")
DATE_TEXT_RE = re.compile(r"^(\d{1,2})\s+de\s+([a-záéíóúñ]+)\s+de\s+(\d{4})$", re.IGNORECASE)

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}


def _clean_nick(nick: str, sender_id: str) -> str:
    value = (nick or "").strip()
    if value:
        return value[:40]
    return sender_id.split("@")[0]


def handle_birthday_command(
    args: str,
    sender_id: str,
    chat_id: str,
    sender_name: str = "",
    db_path: Optional[Path] = None,
) -> str:
    """Guarda un cumpleaños (DD/MM/AAAA) o lista los del chat actual."""
    init_db(db_path)
    cleaned = args.strip()
    group_id = chat_id or ""

    if not cleaned:
        with db_session(db_path) as conn:
            rows = conn.execute(
                "SELECT userId, nick, day, month, year FROM birthdays "
                "WHERE groupId = ? ORDER BY month, day LIMIT 50",
                (group_id,),
            ).fetchall()
        if not rows:
            return "🎂 No hay cumpleaños registrados en este chat. Usa `!cumpleaños DD/MM/AAAA`."
        lines = ["🎂 *CUMPLEAÑOS DE ESTE CHAT*\n"]
        for r in rows:
            tag = r["userId"].split("@")[0]
            nick = r["nick"] or tag
            lines.append(f"• {r['day']:02d}/{r['month']:02d}/{r['year']} — {nick} (@{tag})")
        return "\n".join(lines)

    match = DATE_RE.match(cleaned)
    if match:
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
    else:
        text_match = DATE_TEXT_RE.match(cleaned)
        if not text_match:
            return (
                "Formato inválido. Usa `!cumpleaños DD/MM/AAAA` o "
                "`!cumpleaños 7 de agosto de 2000`."
            )
        day = int(text_match.group(1))
        month = MESES.get(text_match.group(2).lower(), 0)
        year = int(text_match.group(3))
        if not month:
            return "❌ Ese mes no es válido."

    try:
        datetime(year=year, month=month, day=day)
    except ValueError:
        return "❌ Esa fecha no es válida."

    nick = _clean_nick(sender_name, sender_id)
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO birthdays (userId, groupId, nick, day, month, year)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (sender_id, group_id, nick, day, month, year),
        )
    return f"🎉 ¡Cumpleaños guardado para *{nick}* el *{day:02d}/{month:02d}/{year}*!"


def get_todays_birthdays(db_path: Optional[Path] = None) -> List[dict]:
    """Devuelve los cumpleaños del día actual (con grupo y nick)."""
    init_db(db_path)
    now = datetime.now()
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT userId, groupId, nick, day, month, year FROM birthdays "
            "WHERE day = ? AND month = ?",
            (now.day, now.month),
        ).fetchall()
    return [dict(r) for r in rows]


async def send_birthday_greetings(db_path: Optional[Path] = None) -> int:
    """Envía un saludo al grupo donde se registró, etiquetando al usuario."""
    from app.config import settings
    import httpx

    rows = get_todays_birthdays(db_path)
    sent = 0
    async with httpx.AsyncClient(timeout=8.0) as client:
        for row in rows:
            chat_id = row.get("groupId") or ""
            if not chat_id:
                continue
            user_id = row["userId"]
            tag = user_id.split("@")[0]
            nick = row.get("nick") or tag
            text = (
                f"🎂 ¡Feliz cumpleaños *{nick}* (@{tag})! 🎉🥳\n\n"
                "Que tengas un gran día. 🎈"
            )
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
