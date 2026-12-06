import sys

import requests

LIBERTADORES_PLACES = 3
SUDAMERICANA_PLACES = 4
RELEGATION_PLACES = 2
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}


def _stat(entry, name, fallback="—"):
    for stat in entry.get("stats", []):
        if stat.get("name") == name:
            value = stat.get("displayValue")
            if value is not None and value != "":
                return value
            value = stat.get("value")
            return fallback if value is None else value
    return fallback


def _rank(entry, fallback):
    try:
        return int(_stat(entry, "rank", fallback))
    except (TypeError, ValueError):
        return fallback


def _goal_difference(entry):
    difference = _stat(entry, "pointDifferential", None)
    if difference is not None:
        return difference
    try:
        scored = int(_stat(entry, "pointsFor", 0))
        conceded = int(_stat(entry, "pointsAgainst", 0))
        return f"{scored - conceded:+d}"
    except (TypeError, ValueError):
        return "—"


def _format_entry(entry, rank):
    team = entry.get("team", {})
    name = team.get("displayName") or team.get("shortDisplayName") or "Equipo"
    name = name.replace("Concepcion", "Concepción")
    points = _stat(entry, "points", "0")
    played = _stat(entry, "gamesPlayed")
    wins = _stat(entry, "wins")
    draws = _stat(entry, "ties")
    losses = _stat(entry, "losses")
    goal_difference = _goal_difference(entry)
    return (
        f"{rank}. *{name}* — *{points} pts* | PJ {played} | "
        f"✅ {wins}  🤝 {draws}  ❌ {losses} | DG {goal_difference}"
    )


def formatear_tabla(data):
    groups = data.get("children") or []
    if not groups:
        raise ValueError("La respuesta de ESPN no contiene una tabla.")

    entries = groups[0].get("standings", {}).get("entries", [])
    if not entries:
        raise ValueError("ESPN no devolvió equipos para la tabla.")

    ranked = sorted(
        (
            (_rank(entry, fallback), entry)
            for fallback, entry in enumerate(entries, start=1)
        ),
        key=lambda item: item[0],
    )
    total = len(ranked)
    season = data.get("season")
    season = season.get("year") if isinstance(season, dict) else season
    title = groups[0].get("name") or season or ""

    sections = [
        ("🌎 *Zona Copa Libertadores*", lambda rank: rank <= LIBERTADORES_PLACES),
        (
            "🌐 *Zona Copa Sudamericana*",
            lambda rank: LIBERTADORES_PLACES
            < rank
            <= LIBERTADORES_PLACES + SUDAMERICANA_PLACES,
        ),
        (
            "⚽ *Resto de la tabla*",
            lambda rank: LIBERTADORES_PLACES + SUDAMERICANA_PLACES
            < rank
            < total - RELEGATION_PLACES - 1,
        ),
        (
            "⚠️ *En la pelea por la permanencia*",
            lambda rank: total - RELEGATION_PLACES - 1
            <= rank
            < total - RELEGATION_PLACES + 1,
        ),
        (
            "🔻 *Zona de descenso*",
            lambda rank: rank > total - RELEGATION_PLACES,
        ),
    ]

    lines = [f"🏆 *LIGA DE PRIMERA {title}* 🇨🇱"]
    assigned = set()
    for heading, predicate in sections:
        section_entries = [
            (entry, rank)
            for rank, entry in ranked
            if predicate(rank)
        ]
        if not section_entries:
            continue
        lines.extend(["", heading])
        lines.extend(_format_entry(entry, rank) for entry, rank in section_entries)
        assigned.update(rank for _, rank in section_entries)

    other_entries = [
        (entry, rank)
        for rank, entry in ranked
        if rank not in assigned
    ]
    if other_entries:
        lines.extend(["", "⚽ *Resto de la tabla*"])
        lines.extend(_format_entry(entry, rank) for entry, rank in other_entries)

    lines.extend(
        [
            "",
            "_Zonas referenciales según la posición actual; los cupos pueden variar "
            "por el reglamento y los resultados de copa. El descenso aún puede "
            "cambiar mientras queden partidos._",
        ]
    )
    return "\n".join(lines)


def obtener_tabla():
    url = "https://site.web.api.espn.com/apis/v2/sports/soccer/chi.1/standings"
    response = requests.get(url, headers=HEADERS, timeout=10)
    response.raise_for_status()
    return formatear_tabla(response.json())


if __name__ == "__main__":
    if sys.stdout.encoding != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(obtener_tabla())
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        print(f"⚠️ Error al obtener la tabla de posiciones: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
