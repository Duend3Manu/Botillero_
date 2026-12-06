import sys
import json
import re
import os
import requests
from datetime import datetime

# Forzar UTF-8 para emojis y acentos
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

CONFIG_PATH = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'config', 'liga_week.json')
BASE_URL = 'https://redgol.cl/resultados/futbol/competencias/liga-de-primera/c8b5e107-50d8-445c-99b0-57c3b5989ec1/calendario?stage_id=af2d629a-8fa1-465d-8430-c946e715e373&week={}'

def fix_encoding(text):
    if not text:
        return ""
    # The API returns unicode replacement char for accents
    return (
        text.replace("\ufffdn", "ón")
        .replace("\ufffdublense", "Ñublense")
        .replace("\ufffdo", "ío")
        .replace("Uni\ufffdn", "Unión")
        .replace("Concepci\ufffdn", "Concepción")
        .replace("\ufffd", "")
        .replace("Universidad Concepción", "Universidad de Concepción")
    )

def load_week():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                return json.load(f).get('current_week', 16)
        except:
            pass
    return 16

def save_week(week):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump({'current_week': week}, f, indent=2)

def fetch_and_parse(week):
    url = BASE_URL.format(week)
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    r = requests.get(url, headers=headers, timeout=15)
    r.raise_for_status()
    
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.+?)</script>', r.text)
    if not m:
        raise ValueError("No se pudo encontrar el JSON de Redgol")
        
    data = json.loads(m.group(1))
    props = data.get('props', {}).get('pageProps', {})
    
    schedule = props.get('schedule', {})
    if not schedule:
        raise ValueError("Estructura inesperada (sin schedule)")
        
    matchday = schedule.get('matchday', {})
    if not matchday or not matchday.get('groups'):
        return [], ""
        
    matches = []
    for g in matchday.get('groups', []):
        matches.extend(g.get('matches', []))
        
    title = matchday.get('title', f"Fecha {week}")
    return matches, title

DIAS_SEMANA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MODOS_EN_VIVO = {"LIVE", "MIN", "HT", "1H", "2H", "BREAK"}
MODOS_FINALIZADOS = {
    "FT",
    "PEN",
    "AET",
    "FINISHED",
    "FINAL",
    "POST",
    "POSTPONED",
    "CANC",
    "CANCELLED",
    "INFO",
}


def _match_date(match):
    date_text = match.get("date", "")
    try:
        return datetime.fromisoformat(date_text.replace("Z", "+00:00")).date()
    except (TypeError, ValueError):
        try:
            return datetime.strptime(date_text[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return None


def _format_match(match):
    home_team = match.get("home_team") or {}
    away_team = match.get("away_team") or {}
    home = fix_encoding(home_team.get("name") or "Por definir")
    away = fix_encoding(away_team.get("name") or "Por definir")
    mode = str(match.get("mode") or "").upper()
    score_home = match.get("total_scores_home", 0)
    score_away = match.get("total_scores_away", 0)

    if mode in MODOS_EN_VIVO:
        detail = match.get("minute") or mode
        score = f"🔴 *{score_home} - {score_away}*"
        status = f"{score} _{detail}_"
    elif mode in {"HOUR", "", "SCHEDULED"}:
        status = f"🕒 _{match.get('hour') or 'Hora por confirmar'}_"
    elif mode in {"FT", "PEN", "AET", "FINISHED", "FINAL"}:
        status = f"✅ *{score_home} - {score_away}* _FINAL_"
    elif mode in {"POST", "POSTPONED"}:
        status = "⏸️ _Postergado_"
    elif mode in {"CANC", "CANCELLED"}:
        status = "🚫 _Cancelado_"
    elif mode == "INFO":
        status = "ℹ️ _Información pendiente_"
    else:
        status = f"*{score_home} - {score_away}* _{mode}_"
    return f"⚽ *{home}* {status} *{away}*"


def formatear_jornada(matches, title):
    matches_by_date = {}
    for match in matches:
        match_date = _match_date(match)
        if match_date is None:
            date_label = "Fecha por confirmar"
            sort_key = datetime.max.date()
        else:
            date_label = (
                f"{DIAS_SEMANA[match_date.weekday()]} "
                f"{match_date.strftime('%d/%m')}"
            )
            sort_key = match_date
        matches_by_date.setdefault((sort_key, date_label), []).append(match)

    lines = [f"🏆 *LIGA DE PRIMERA — {title.upper()}* 🇨🇱"]
    for (_, date_label), date_matches in sorted(matches_by_date.items()):
        lines.extend(["", f"📅 *{date_label}*"])
        lines.extend(_format_match(match) for match in date_matches)
    return "\n".join(lines)


def _round_finished_and_expired(matches, today):
    if not matches or any(
        str(match.get("mode") or "").upper() not in MODOS_FINALIZADOS
        for match in matches
    ):
        return False
    dates = [_match_date(match) for match in matches]
    return all(dates) and max(dates) <= today


def procesar_partidos(week, check_auto_advance=True):
    current_week = week
    today = datetime.now().date()
    pending_round = None

    for _ in range(8):
        if pending_round is None:
            matches, title = fetch_and_parse(current_week)
        else:
            matches, title = pending_round
            pending_round = None

        if not matches:
            print(f"🚫 No hay partidos publicados para la fecha {current_week}.")
            return

        if check_auto_advance and _round_finished_and_expired(matches, today):
            next_week = current_week + 1
            next_round = fetch_and_parse(next_week)
            if not next_round[0]:
                print(
                    f"🏁 *{title}* ya terminó. "
                    "No hay otra fecha publicada todavía."
                )
                return
            current_week = next_week
            save_week(current_week)
            pending_round = next_round
            continue

        print(formatear_jornada(matches, title))
        return

    print("⚠️ No encontré una fecha vigente después de revisar varias jornadas.")

if __name__ == "__main__":
    try:
        current_week = load_week()
        procesar_partidos(current_week)
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        print(f"⚠️ Error al obtener partidos desde Redgol: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
