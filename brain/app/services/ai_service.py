"""Servicio de IA (Gemini REST API) con enfriamiento básico."""

import time
import httpx
from app.config import settings

_LAST_CALL_TS = 0.0
_COOLDOWN_SECONDS = 5.0


async def ask_gemini(prompt: str) -> str:
    """Envía una consulta a Gemini usando httpx sin dependencias pesadas."""
    global _LAST_CALL_TS
    question = prompt.strip()
    if not question:
        return "Escribe una pregunta después de `!ia`. Ej: `!ia ¿qué es una API?`"

    if not settings.gemini_api_key:
        return "⚠️ `GEMINI_API_KEY` no está configurada en `.env`."

    now = time.monotonic()
    elapsed = now - _LAST_CALL_TS
    if elapsed < _COOLDOWN_SECONDS:
        wait = int(_COOLDOWN_SECONDS - elapsed) + 1
        return f"⏳ Espera {wait}s antes de hacer otra consulta a la IA."

    _LAST_CALL_TS = now
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Responde en español de forma clara, útil y concisa.\n\n"
                            f"{question}"
                        )
                    }
                ]
            }
        ]
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                url,
                params={"key": settings.gemini_api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        return (
            data["candidates"][0]["content"]["parts"][0]["text"].strip()
        )
    except Exception:
        return "⚠️ No pude obtener respuesta de Gemini en este momento."
