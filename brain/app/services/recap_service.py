"""Buffer en memoria y resumen de conversaciones (!recap) con Gemini."""

from collections import defaultdict, deque
from typing import Deque, Dict
from app.services import ai_service

_GROUP_BUFFERS: Dict[str, Deque[str]] = defaultdict(lambda: deque(maxlen=100))


def add_message(chat_id: str, sender_name: str, text: str) -> None:
    """Guarda mensajes normales de grupo para poder resumirlos luego."""
    cleaned = text.strip()
    if not cleaned or cleaned.startswith(("!", "/")):
        return
    _GROUP_BUFFERS[chat_id].append(f"{sender_name}: {cleaned}")


async def summarize_chat(chat_id: str) -> str:
    """Genera un resumen de los últimos mensajes del grupo."""
    history = list(_GROUP_BUFFERS.get(chat_id, []))
    if not history:
        return "📝 Aún no hay suficientes mensajes recientes para hacer un resumen."

    transcript = "\n".join(history)
    prompt = (
        "Resume esta conversación de WhatsApp en español. "
        "Incluye acuerdos, temas principales y pendientes; no inventes información.\n\n"
        f"{transcript}"
    )
    return await ai_service.ask_gemini(prompt)
