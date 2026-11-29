# -*- coding: utf-8 -*-
"""Tabla de Clasificatorias Sudamericanas (CONMEBOL) vía ESPN."""
import sys

import requests

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

LEAGUE = "fifa.worldq.conmebol"
URL = f"https://site.web.api.espn.com/apis/v2/sports/soccer/{LEAGUE}/standings"
HEADERS = {"User-Agent": "Mozilla/5.0"}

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


def bandera(team):
    return BANDERAS.get((team.get("abbreviation") or "").upper(), "🏳️")


def main():
    try:
        r = requests.get(URL, headers=HEADERS, timeout=15)
        r.raise_for_status()
        data = r.json()
        entries = data["children"][0]["standings"]["entries"]
    except Exception as e:
        print(f"⚠️ Error al obtener la tabla de clasificatorias: {e}")
        return

    print("🏆 *Clasificatorias Sudamericanas* 🇨🇱\n")

    for i, entry in enumerate(entries, start=1):
        team = entry.get("team", {})
        nombre = team.get("displayName") or team.get("shortDisplayName") or "?"
        nombre = NOMBRES.get(nombre, nombre)

        puntos = "0"
        for stat in entry.get("stats", []):
            if stat.get("name") == "points":
                puntos = stat.get("displayValue", "0")
                break

        print(f"{bandera(team)} {i}. *{nombre}* — {puntos} pts")

        if i == 6:
            print("─────────── (Zona de repechaje)")
        elif i == 7:
            print("─────────── (Eliminados)")


if __name__ == "__main__":
    main()
