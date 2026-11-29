# -*- coding: utf-8 -*-
"""Partidos de la Copa de la Liga (campeonatochileno.cl)."""
import sys
from datetime import datetime

import requests
from bs4 import BeautifulSoup

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

URL = "https://www.campeonatochileno.cl/ligas/copa-de-la-liga/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def main():
    try:
        respuesta = requests.get(URL, headers=HEADERS, timeout=20)
        respuesta.raise_for_status()
    except Exception as e:
        print(f"⚠️ Error al obtener la Copa de la Liga: {e}")
        return

    soup = BeautifulSoup(respuesta.text, "html.parser")

    # Buscar las fechas (contenedores de los slides del calendario)
    slides = soup.find_all("div", class_="anwp-fl-matchweek-slides__swiper-slide")
    if not slides:
        print("⚠️ No se encontraron las fechas del torneo.")
        return

    ahora = datetime.now()
    slide_activo = None

    # Encontrar la fecha actual basada en el tiempo real
    for slide in slides:
        partidos_slide = slide.find_all("div", class_="anwp-fl-game")
        if not partidos_slide:
            continue
        ultimo_iso = partidos_slide[-1].get("data-fl-game-datetime", "")
        if ultimo_iso:
            try:
                ultimo_dt = datetime.strptime(ultimo_iso[:19], "%Y-%m-%dT%H:%M:%S")
                if ultimo_dt >= ahora:
                    slide_activo = slide
                    break
            except ValueError:
                continue

    # Si ya pasó todo el torneo, mostramos la última fecha registrada
    if not slide_activo:
        slide_activo = slides[-1]

    titulo_el = slide_activo.find("div", class_="competition__stage-title")
    titulo = titulo_el.text.strip() if titulo_el else "Fecha actual"
    partidos = slide_activo.find_all("div", class_="anwp-fl-game")

    print(f"🏆 *Copa de la Liga — {titulo}* 🏆\n")

    if not partidos:
        print("ℹ️ No hay partidos programados para esta fecha.")
        return

    for partido in partidos:
        try:
            local_el = partido.find("div", class_="match-slim__team-home-title")
            visita_el = partido.find("div", class_="match-slim__team-away-title")
            goles_local_el = partido.find("span", class_="match-slim__scores-home")
            goles_visita_el = partido.find("span", class_="match-slim__scores-away")

            local = local_el.text.strip() if local_el else "?"
            visita = visita_el.text.strip() if visita_el else "?"

            goles_local = goles_local_el.text.strip() if goles_local_el else "–"
            goles_visita = goles_visita_el.text.strip() if goles_visita_el else "–"

            if goles_local in ("–", "-", "") or goles_visita in ("–", "-", ""):
                icono, marcador = "⏳", "Por jugar"
            else:
                icono, marcador = "✅", f"*{goles_local} - {goles_visita}*"

            fecha_iso = partido.get("data-fl-game-datetime", "")
            if fecha_iso:
                try:
                    fecha_dt = datetime.strptime(fecha_iso[:19], "%Y-%m-%dT%H:%M:%S")
                    fecha_str = fecha_dt.strftime("%d/%m a las %H:%M")
                except ValueError:
                    fecha_str = "Por definir"
            else:
                fecha_str = "Por definir"

            print(f"📅 {fecha_str}")
            print(f"{icono} {local} {marcador} {visita}\n")
        except AttributeError:
            continue


if __name__ == "__main__":
    main()
