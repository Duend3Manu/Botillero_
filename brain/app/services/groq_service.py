"""Cliente de Groq (API compatible con OpenAI) para resumir/complementar comandos."""

from typing import Optional
import httpx
from app.config import settings

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


async def ask_groq(
    prompt: str,
    system: str = "",
    timeout: float = 25.0,
    max_tokens: int = 500,
) -> Optional[str]:
    """Consulta a Groq. Devuelve el texto o ``None`` si falla o no hay API key."""
    if not settings.groq_api_key:
        return None

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                GROQ_URL,
                headers={
                    "Authorization": f"Bearer {settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.groq_model,
                    "messages": messages,
                    "temperature": 0.3,
                    "max_tokens": max_tokens,
                },
            )
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


async def summarize(text: str, instruction: str = "") -> Optional[str]:
    """Resume un texto largo en 1-2 líneas para WhatsApp."""
    body = (text or "").strip()
    if not body:
        return None
    system = (
        "Eres BoTillero, un asistente chileno. Resume en español, en 1 o 2 líneas "
        "breves, sin inventar datos y sin agregar introducciones."
    )
    prompt = instruction or (
        "Resume el siguiente contenido en 1 o 2 líneas para WhatsApp:\n\n"
        f"{body[:4000]}"
    )
    return await ask_groq(prompt, system=system, max_tokens=200)
