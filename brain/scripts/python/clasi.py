# -*- coding: utf-8 -*-
"""Próximos partidos de Clasificatorias Sudamericanas (CONMEBOL) vía ESPN."""
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

LEAGUE = "fifa.worldq.conmebol"
URL = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{LEAGUE}/scoreboard"
HEADERS = {"User-Agent": "Mozilla/5.0"}
ZONA_CL = ZoneInfo("America/Santiago")

BANDERAS = {
    "ARG": "🇦🇷",
    "BOL": "🇧🇴",
    "BRA": "🇧🇷",
    "CHI": "🇨🇱",
    "COL": "🇨🇴",
    "ECU": "🇪🇨",
    "PAR": "🇵🇾",
    "PER": "🇵🇪",
    "URU": "🇺🇾",
    "VEN": "🇻🇪",
}

NOMBRES = {
    "Brazil": "Brasil",
    "Peru": "Perú",
}

DIAS = {
    0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves",
    4: "Viernes", 5: "Sábado", 6: "Domingo",
}
MESES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
    7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}


def bandera(team):
    return BANDERAS.get((team.get("abbreviation") or "").upper(), "🏳️")


def nombre(team):
    raw = team.get("displayName") or team.get("shortDisplayName") or "?"
    return NOMBRES.get(raw, raw)


def formatear_fecha(iso):
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ZONA_CL)
        return f"{DIAS[dt.weekday()]} {dt.day} de {MESES[dt.month]} a las {dt.strftime('%H:%M')}"
    except (ValueError, AttributeError):
        return "Fecha por definir"


def main():
    try:
        r = requests.get(URL, headers=HEADERS, timeout=15)
        r.raise_for_status()
        events = r.json().get("events", [])
    except Exception as e:
        print(f"⚠️ Error al obtener partidos de clasificatorias: {e}")
        return

    proximos = [
        e for e in events
        if e.get("status", {}).get("type", {}).get("state") == "pre"
    ]
    proximos.sort(key=lambda e: e.get("date", ""))

    print("🇨🇱 *Próximos Partidos — Clasificatorias* 🇨🇱\n")

    if not proximos:
        print("ℹ️ No hay partidos de clasificatorias programados próximamente.")
        return

    for e in proximos:
        competitors = e.get("competitions", [{}])[0].get("competitors", [])
        if len(competitors) < 2:
            continue
        local = competitors[0].get("team", {})
        visita = competitors[1].get("team", {})
        print(f"📅 {formatear_fecha(e.get('date', ''))}")
        print(f"🏟️ {bandera(local)} *{nombre(local)}* vs *{nombre(visita)}* {bandera(visita)}\n")


if __name__ == "__main__":
    main()
