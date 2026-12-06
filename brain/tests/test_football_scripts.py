from importlib import import_module
import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import call, patch

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts" / "python"
sys.path.insert(0, str(SCRIPT_DIR))

partidos = import_module("partidos")
redgol_partidos = import_module("redgol_partidos")
table = import_module("table")


def _entry(rank: int) -> dict:
    return {
        "team": {"displayName": f"Equipo {rank}"},
        "stats": [
            {"name": "rank", "displayValue": str(rank)},
            {"name": "points", "displayValue": str(50 - rank)},
            {"name": "gamesPlayed", "displayValue": "30"},
            {"name": "wins", "displayValue": "10"},
            {"name": "ties", "displayValue": "5"},
            {"name": "losses", "displayValue": "15"},
            {"name": "pointDifferential", "displayValue": "+3"},
        ],
    }


def test_table_output_groups_qualification_and_relegation_zones() -> None:
    data = {
        "children": [
            {
                "name": "2026",
                "standings": {"entries": [_entry(rank) for rank in range(1, 17)]},
            }
        ]
    }

    output = table.formatear_tabla(data)

    assert "LIGA DE PRIMERA 2026" in output
    assert "Zona Copa Libertadores" in output
    assert "1. *Equipo 1*" in output
    assert "Zona Copa Sudamericana" in output
    assert "4. *Equipo 4*" in output
    assert "Resto de la tabla" in output
    assert "En la pelea por la permanencia" in output
    assert "13. *Equipo 13*" in output
    assert "Zona de descenso" in output
    assert "16. *Equipo 16*" in output
    assert "PJ 30" in output
    assert "DG +3" in output
    positions = [
        output.index(f"{rank}. *Equipo {rank}*")
        for rank in (1, 4, 8, 13, 15)
    ]
    assert positions == sorted(positions)


def _redgol_match(day, mode, home="Local", away="Visita"):
    return {
        "date": f"{day.isoformat()}T18:00:00-03:00",
        "hour": "18:00",
        "mode": mode,
        "minute": 65,
        "total_scores_home": 2,
        "total_scores_away": 1,
        "home_team": {"name": home},
        "away_team": {"name": away},
    }


def test_redgol_format_marks_live_and_finished_matches() -> None:
    day = datetime.now().date()
    output = redgol_partidos.formatear_jornada(
        [
            _redgol_match(day, "LIVE"),
            _redgol_match(day, "FINAL", home="Otro local", away="Otro visitante"),
        ],
        "Fecha 30",
    )

    assert "LIGA DE PRIMERA — FECHA 30" in output
    assert "🔴 *2 - 1* _65_" in output
    assert "✅ *2 - 1* _FINAL_" in output
    assert output.count("📅") == 1


def test_prox_skips_multiple_completed_rounds(capsys) -> None:
    today = datetime.now().date()
    completed_28 = ([_redgol_match(today - timedelta(days=14), "FINAL")], "Fecha 28")
    completed_29 = ([_redgol_match(today - timedelta(days=7), "FINAL")], "Fecha 29")
    upcoming_30 = ([_redgol_match(today + timedelta(days=1), "HOUR")], "Fecha 30")

    with patch.object(
        redgol_partidos,
        "fetch_and_parse",
        side_effect=[completed_28, completed_29, upcoming_30],
    ) as fetch, patch.object(redgol_partidos, "save_week") as save:
        redgol_partidos.procesar_partidos(28)

    assert fetch.call_args_list == [call(28), call(29), call(30)]
    assert save.call_args_list == [call(29), call(30)]
    assert "FECHA 30" in capsys.readouterr().out


def _espn_event(state, home, away, detail):
    return {
        "date": datetime.now().astimezone().isoformat(),
        "competitions": [
            {
                "competitors": [
                    {"team": {"displayName": home}, "score": "2"},
                    {"team": {"displayName": away}, "score": "1"},
                ]
            }
        ],
        "status": {"type": {"state": state, "shortDetail": detail}},
    }


def test_partidos_live_filter_only_includes_live_events() -> None:
    data = {
        "events": [
            _espn_event("in", "Equipo en vivo", "Rival", "65'"),
            _espn_event("pre", "Equipo próximo", "Otro rival", "18:00"),
        ]
    }

    live = partidos._parsear(data, solo_en_vivo=True)
    all_matches = partidos._parsear(data)

    assert len(live) == 1
    assert "🔴 *Equipo en vivo*" in next(iter(live.values()))[0]
    assert len(all_matches) == 1 and len(next(iter(all_matches.values()))) == 2
