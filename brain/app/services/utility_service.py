"""Servicios de utilidades públicas (clima, sismos, farmacias) usando httpx."""

from datetime import datetime
import unicodedata
import httpx
from app.config import settings

HTTP_TIMEOUT = 10.0
SEC_ALERT_THRESHOLD = 1000


def _normalize(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn"
    )


async def get_sismos() -> str:
    """Consulta los últimos sismos reportados en Chile."""
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            resp = await client.get("https://api.gael.cloud/general/public/sismos")
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return "⚠️ No pude consultar los sismos en este momento."

    if not data:
        return "No hay sismos recientes reportados."

    lines = ["🌋 *ÚLTIMOS SISMOS EN CHILE*\n"]
    for item in data[:5]:
        lines.append(
            f"• *{item.get('Magnitud', '?')}* — {item.get('RefGeografica', 'Sin referencia')} "
            f"({item.get('Fecha', '')})"
        )
    return "\n".join(lines)


async def get_farmacias(comuna: str) -> str:
    """Busca farmacias de turno por comuna en la API del Minsal."""
    if not comuna.strip():
        return "Por favor, indica una comuna. Ej: `!far providencia`"

    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            resp = await client.get("https://midas.minsal.cl/farmacia_v2/WS/getLocalesTurnos.php")
            resp.raise_for_status()
            locales = resp.json()
    except Exception:
        return "❌ No pude obtener información de farmacias en este momento."

    target = _normalize(comuna.strip())
    matches = [
        loc for loc in locales
        if target in _normalize(str(loc.get("comuna_nombre", "")))
    ]

    if not matches:
        return f'❌ No encontré farmacias de turno para "{comuna}".'

    lines = [f"💊 *FARMACIAS DE TURNO — {comuna.upper()}*\n"]
    for loc in matches[:6]:
        lines.append(
            f"• *{loc.get('local_nombre', 'Farmacia')}*\n"
            f"  📍 {loc.get('local_direccion', '')} ({loc.get('funcionamiento_hora_apertura', '')} - {loc.get('funcionamiento_hora_cierre', '')})"
        )
    return "\n".join(lines)


async def get_clima(ciudad: str) -> str:
    """Consulta el pronóstico del tiempo usando WeatherAPI."""
    city = ciudad.strip() or "Santiago"
    if not settings.weather_api_key:
        return "⚠️ `WEATHER_API_KEY` no está configurada en `.env`."

    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            resp = await client.get(
                "http://api.weatherapi.com/v1/forecast.json",
                params={"key": settings.weather_api_key, "q": city, "days": 1, "lang": "es"},
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return f"⚠️ No pude obtener el clima para *{city}*."

    loc = data.get("location", {})
    curr = data.get("current", {})
    cond = curr.get("condition", {}).get("text", "")
    return (
        f"🌤️ *Clima en {loc.get('name', city)}, {loc.get('country', '')}*\n"
        f"• Condición: {cond}\n"
        f"• Temperatura: *{curr.get('temp_c', '?')}°C* (Sensación: {curr.get('feelslike_c', '?')}°C)\n"
        f"• Humedad: {curr.get('humidity', '?')}% | Viento: {curr.get('wind_kph', '?')} km/h"
    )


async def get_sec(region_filter: str | None = None) -> str:
    """Consulta cortes de suministro eléctrico reportados por la SEC."""
    try:
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            time_resp = await client.post(
                "https://apps.sec.cl/INTONLINEv1/ClientesAfectados/GetHoraServer",
                json={},
            )
            time_resp.raise_for_status()
            time_data = time_resp.json()
            if not isinstance(time_data, list) or not time_data or not time_data[0].get("FECHA"):
                return "⚠️ La SEC no entregó la hora necesaria para consultar los cortes."

            server_time = datetime.strptime(time_data[0]["FECHA"], "%d/%m/%Y %H:%M")
            data_resp = await client.post(
                "https://apps.sec.cl/INTONLINEv1/ClientesAfectados/GetPorFecha",
                json={
                    "anho": server_time.year,
                    "mes": server_time.month,
                    "dia": server_time.day,
                    "hora": server_time.hour,
                },
            )
            data_resp.raise_for_status()
            data = data_resp.json()
    except ValueError:
        return "⚠️ La SEC entregó una hora con un formato no reconocido."
    except Exception:
        return "⚠️ No pude consultar los cortes de la SEC en este momento."

    if not isinstance(data, list) or not data:
        return "⚡ Sin datos de cortes disponibles en la SEC."

    def matches_region(region: str) -> bool:
        if not region_filter:
            return True
        target = _normalize(region_filter)
        value = _normalize(region)
        return target == value or target in value or value in target

    regional: dict[str, dict[str, int]] = {}
    national_total = 0
    for item in data:
        region = str(item.get("NOMBRE_REGION") or item.get("region") or "Región")
        comuna = str(item.get("NOMBRE_COMUNA") or item.get("comuna") or "Sin comuna")
        try:
            afectados = int(item.get("CLIENTES_AFECTADOS") or item.get("afectados") or 0)
        except (TypeError, ValueError):
            afectados = 0
        national_total += afectados
        if matches_region(region):
            bucket = regional.setdefault(region, {})
            bucket[comuna] = bucket.get(comuna, 0) + afectados

    if region_filter:
        if not regional:
            return f"ℹ️ No se encontraron cortes reportados para la región *{region_filter}*."
        region_name = next(iter(regional))
        regional_total = sum(regional[region_name].values())
        total_icon = "🚨" if regional_total > SEC_ALERT_THRESHOLD else "👥"
        lines = [
            f"⚡ *CORTES DE ENERGÍA — {region_name.upper()}*",
            f"{total_icon} Total regional: *{regional_total:,}* clientes afectados".replace(",", "."),
            "",
            "🏘️ *Detalle por comuna:*",
        ]
        for comuna, afectados in sorted(regional[region_name].items(), key=lambda pair: pair[1], reverse=True):
            icon = "🚨" if afectados > SEC_ALERT_THRESHOLD else "⚡"
            lines.append(f"{icon} *{comuna}:* {afectados:,} clientes afectados".replace(",", "."))
        return "\n".join(lines)

    region_totals: dict[str, int] = {}
    for item in data:
        region = str(item.get("NOMBRE_REGION") or item.get("region") or "Región")
        try:
            afectados = int(item.get("CLIENTES_AFECTADOS") or item.get("afectados") or 0)
        except (TypeError, ValueError):
            afectados = 0
        region_totals[region] = region_totals.get(region, 0) + afectados

    lines = [
        "⚡🇨🇱 *CORTES DE ENERGÍA — REPORTE NACIONAL*",
        f"👥 Clientes afectados: *{national_total:,}*".replace(",", "."),
        "",
        "📍 *Detalle por región:*",
    ]
    for region, afectados in sorted(region_totals.items(), key=lambda pair: pair[1], reverse=True):
        icon = "🚨" if afectados > SEC_ALERT_THRESHOLD else "⚡"
        lines.append(f"{icon} *{region}:* {afectados:,} clientes afectados".replace(",", "."))
    return "\n".join(lines)
