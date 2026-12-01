# partidos.py — partidos de las ligas chilenas (ESPN), con fallback a los últimos jugados.
import io
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ZONA_CHILE = ZoneInfo("America/Santiago")
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = [
    "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]
LIGAS = [
    ("🏆 Liga Chilena", "chi.1"),
    ("🇨🇱 Copa Chile", "chi.copa_chi"),
]
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}
DIAS_BUSQUEDA = 3


def formatear_fecha(fecha):
    return f"{DIAS[fecha.weekday()]}, {fecha.day} de {MESES[fecha.month]}"


def _json(url, intentos=2):
    """GET con un reintento; devuelve JSON o None."""
    for intento in range(intentos):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=12)
            resp.raise_for_status()
            return resp.json()
        except Exception:
            if intento == intentos - 1:
                return None
            time.sleep(1.0)
    return None


def _parsear(data):
    """Convierte la respuesta de ESPN en {fecha_chile: [lineas]}."""
    por_dia = {}
    if not data:
        return por_dia
    for evento in data.get("events", []):
        try:
            equipos = evento["competitions"][0]["competitors"]
            local = equipos[0]["team"]["displayName"]
            visita = equipos[1]["team"]["displayName"]
            tipo = evento.get("status", {}).get("type", {})
            hora = datetime.fromisoformat(
                evento["date"].replace("Z", "+00:00")
            ).astimezone(ZONA_CHILE)

            if tipo.get("state") == "pre":
                linea = f"🏟️ *{local}* vs *{visita}* _({hora:%H:%M})_"
            else:
                gl = equipos[0].get("score", "0")
                gv = equipos[1].get("score", "0")
                detalle = tipo.get("shortDetail", "")
                linea = f"⚽ *{local}* {gl} - {gv} *{visita}* _({detalle})_"

            por_dia.setdefault(hora.date(), []).append(linea)
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return por_dia


def obtener_partidos(codigo, desde, hasta):
    """Partidos entre dos fechas (ESPN no acepta rango; se consulta día a día)."""
    por_dia = {}
    dia = desde
    while dia <= hasta:
        data = _json(
            f"https://site.api.espn.com/apis/site/v2/sports/soccer/{codigo}/scoreboard"
            f"?dates={dia:%Y%m%d}"
        )
        for fecha, lineas in _parsear(data).items():
            por_dia.setdefault(fecha, []).extend(lineas)
        dia += timedelta(days=1)
        time.sleep(0.3)
    return por_dia


def obtener_ultimos(codigo):
    """Última fecha jugada (scoreboard sin fecha). Devuelve (fecha, [lineas]) o None."""
    time.sleep(0.3)
    data = _json(
        f"https://site.api.espn.com/apis/site/v2/sports/soccer/{codigo}/scoreboard"
    )
    por_dia = _parsear(data)
    if not por_dia:
        return None
    ultimo = max(por_dia)
    return ultimo, por_dia[ultimo]


def main():
    hoy = datetime.now(ZONA_CHILE).date()
    hasta = hoy + timedelta(days=DIAS_BUSQUEDA - 1)
    salida = []

    for nombre, codigo in LIGAS:
        por_dia = obtener_partidos(codigo, hoy, hasta)
        if por_dia:
            salida.append(f"\n*{nombre}*")
            dias = sorted(por_dia)
            if hoy in por_dia:
                salida.append(f"📅 *Hoy*, {formatear_fecha(hoy)}:")
                salida.extend(por_dia[hoy])
                proximos = [d for d in dias if d > hoy]
                if proximos:
                    salida.append(f"\n📅 *Próxima fecha*, {formatear_fecha(proximos[0])}:")
                    salida.extend(por_dia[proximos[0]])
            else:
                salida.append(f"📅 *Próxima fecha*, {formatear_fecha(dias[0])}:")
                salida.extend(por_dia[dias[0]])
            continue

        ultimos = obtener_ultimos(codigo)
        if ultimos:
            fecha, lineas = ultimos
            salida.append(f"\n*{nombre}*")
            salida.append(f"🕘 *Últimos partidos*, {formatear_fecha(fecha)}:")
            salida.extend(lineas)

    if not salida:
        print(f"🚫 No se encontraron partidos en los próximos {DIAS_BUSQUEDA} días.")
        return

    print("\n".join(salida).strip())


if __name__ == "__main__":
    main()
