"""Persistencia (SQLite) y resumen de conversaciones (!recap) con Gemini."""

import time
from pathlib import Path
from typing import Optional

from app.db.database import db_session, init_db
from app.services import ai_service

MAX_MESSAGES = 100


def add_message(
    chat_id: str,
    sender_name: str,
    text: str,
    db_path: Optional[Path] = None,
) -> None:
    """Guarda un mensaje de grupo (persistente) para poder resumirlo luego."""
    cleaned = text.strip()
    if not cleaned or cleaned.startswith(("!", "/")):
        return
    init_db(db_path)
    with db_session(db_path) as conn:
        conn.execute(
            "INSERT INTO recap_messages (chat_id, sender_name, text, created_at) VALUES (?, ?, ?, ?)",
            (chat_id, sender_name or "Usuario", cleaned, int(time.time() * 1000)),
        )
        # Mantiene solo los últimos MAX_MESSAGES por chat.
        conn.execute(
            """
            DELETE FROM recap_messages
            WHERE chat_id = ? AND id NOT IN (
                SELECT id FROM recap_messages WHERE chat_id = ? ORDER BY id DESC LIMIT ?
            )
            """,
            (chat_id, chat_id, MAX_MESSAGES),
        )


async def summarize_chat(chat_id: str, db_path: Optional[Path] = None) -> str:
    """Genera un resumen de los últimos mensajes del grupo."""
    init_db(db_path)
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT sender_name, text FROM recap_messages WHERE chat_id = ? ORDER BY id DESC LIMIT ?",
            (chat_id, MAX_MESSAGES),
        ).fetchall()

    if not rows:
        return "📝 Aún no hay suficientes mensajes recientes para hacer un resumen."

    history = [f"{r['sender_name']}: {r['text']}" for r in reversed(rows)]
    transcript = "\n".join(history)
    prompt = (
        "Resume esta conversación de WhatsApp en español. "
        "Incluye acuerdos, temas principales y pendientes; no inventes información.\n\n"
        f"{transcript}"
    )
    return await ai_service.ask_gemini(prompt)
