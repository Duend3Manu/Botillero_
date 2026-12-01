# -*- coding: utf-8 -*-
"""Partidos de la Copa de la Liga (campeonatochileno.cl), con reintentos y TZ Chile."""
import io
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ZONA_CHILE = ZoneInfo("America/Santiago")
URL = "https://www.campeonatochileno.cl/ligas/copa-de-la-liga/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def _html(url, intentos=2):
    """GET con un reintento; devuelve el HTML o None."""
    for intento in range(intentos):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            return resp.text
        except Exception:
            if intento == intentos - 1:
                return None
    return None


def _parse_iso(valor):
    """Convierte 'YYYY-MM-DDTHH:MM:SS' a datetime con zona Chile."""
    try:
        dt = datetime.strptime(valor[:19], "%Y-%m-%dT%H:%M:%S")
        return dt.replace(tzinfo=ZONA_CHILE)
    except (ValueError, TypeError):
        return None


def main():
    html = _html(URL)
    if not html:
        print("⚠️ No pude conectar con campeonatochileno.cl. Intenta más tarde.")
        return

    soup = BeautifulSoup(html, "html.parser")
    slides = soup.find_all("div", class_="anwp-fl-matchweek-slides__swiper-slide")
    if not slides:
        print("⚠️ No se encontraron las fechas del torneo en el sitio.")
        return

    ahora = datetime.now(ZONA_CHILE)
    slide_activo = None

    # Fecha actual: la primera cuyo último partido aún no ha terminado.
    for slide in slides:
        partidos_slide = slide.find_all("div", class_="anwp-fl-game")
        if not partidos_slide:
            continue
        ultimo = _parse_iso(partidos_slide[-1].get("data-fl-game-datetime", ""))
        if ultimo and ultimo >= ahora:
            slide_activo = slide
            break

    # Si ya pasó todo el torneo, mostramos la última fecha registrada.
    if slide_activo is None:
        slide_activo = slides[-1]

    titulo_el = slide_activo.find("div", class_="competition__stage-title")
    titulo = titulo_el.text.strip() if titulo_el else "Fecha actual"
    partidos = slide_activo.find_all("div", class_="anwp-fl-game")

    if not partidos:
        print(f"🏆 *Copa de la Liga — {titulo}* 🏆\n\nℹ️ No hay partidos programados para esta fecha.")
        return

    print(f"🏆 *Copa de la Liga — {titulo}* 🏆\n")

    filas = []
    for partido in partidos:
        local_el = partido.find("div", class_="match-slim__team-home-title")
        visita_el = partido.find("div", class_="match-slim__team-away-title")
        gl_el = partido.find("span", class_="match-slim__scores-home")
        gv_el = partido.find("span", class_="match-slim__scores-away")

        local = local_el.text.strip() if local_el else "?"
        visita = visita_el.text.strip() if visita_el else "?"
        gl = gl_el.text.strip() if gl_el else "–"
        gv = gv_el.text.strip() if gv_el else "–"

        if gl in ("–", "-", "") or gv in ("–", "-", ""):
            icono, marcador = "⏳", "Por jugar"
        else:
            icono, marcador = "✅", f"*{gl} - {gv}*"

        fecha_dt = _parse_iso(partido.get("data-fl-game-datetime", ""))
        fecha_str = fecha_dt.astimezone(ZONA_CHILE).strftime("%d/%m a las %H:%M") if fecha_dt else "Por definir"

        filas.append((fecha_dt or datetime.max.replace(tzinfo=ZONA_CHILE), f"📅 {fecha_str}\n{icono} {local} {marcador} {visita}"))

    filas.sort(key=lambda item: item[0])
    print("\n\n".join(texto for _, texto in filas))


if __name__ == "__main__":
    main()
