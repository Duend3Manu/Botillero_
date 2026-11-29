"""Análisis de URLs con VirusTotal (!analiza)."""

import base64
import httpx
from app.config import settings


async def analyze_url(raw_url: str) -> str:
    """Envía una URL a VirusTotal v3 y resume el resultado."""
    target = raw_url.strip()
    if not target:
        return "Indica una URL para analizar. Ej: `!analiza https://ejemplo.com`"

    if not target.startswith(("http://", "https://")):
        target = f"https://{target}"

    if not settings.virustotal_api_key:
        return "⚠️ `VIRUSTOTAL_API_KEY` no está configurada en `.env`."

    headers = {"x-apikey": settings.virustotal_api_key}
    url_id = base64.urlsafe_b64encode(target.encode()).decode().rstrip("=")

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"https://www.virustotal.com/api/v3/urls/{url_id}",
                headers=headers,
            )
            if resp.status_code == 404:
                await client.post(
                    "https://www.virustotal.com/api/v3/urls",
                    headers=headers,
                    data={"url": target},
                )
                return f"🔍 URL enviada a VirusTotal para análisis inicial: `{target}`. Reintenta en unos segundos."
            resp.raise_for_status()
            stats = resp.json()["data"]["attributes"]["last_analysis_stats"]
    except Exception:
        return f"⚠️ No pude analizar `{target}` en VirusTotal."

    malicious = int(stats.get("malicious", 0))
    suspicious = int(stats.get("suspicious", 0))
    harmless = int(stats.get("harmless", 0))
    status_icon = "🚨" if malicious > 0 else ("⚠️" if suspicious > 0 else "✅")

    return (
        f"{status_icon} *Análisis VirusTotal:* `{target}`\n"
        f"• Maliciosos: *{malicious}* | Sospechosos: *{suspicious}* | Limpios: *{harmless}*"
    )
