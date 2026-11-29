"""Chequeo de salud de los scripts de scraping (!tabla, !prox, fútbol, etc.)."""

import asyncio
from typing import Dict, Tuple

from app.services import script_runner

# (nombre_comando, script, args)
SCRAPING_CHECKS: list[Tuple[str, str, list[str]]] = [
    ("tabla", "table.py", []),
    ("partidos", "partidos.py", []),
    ("prox", "redgol_partidos.py", []),
    ("tclasi", "tclasi.py", []),
    ("clasi", "clasi.py", []),
    ("cliga", "cliga.py", []),
    ("liga", "liga.py", []),
    ("metro", "metro.py", []),
    ("valores", "valores.py", []),
    ("transbank", "transbank.py", []),
]


async def _check_one(
    name: str, script: str, args: list[str], timeout: int
) -> Tuple[str, Dict]:
    try:
        res = await script_runner.run_script(script, args, timeout_seconds=timeout)
        ok = res.code == 0 and bool((res.stdout or "").strip())
        return name, {"ok": ok, "code": res.code, "sample": (res.stdout or "")[:100]}
    except Exception as exc:  # noqa: BLE001 - se reporta como fallo del script
        return name, {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:160]}


async def check_scripts(timeout: int = 20) -> dict:
    """Ejecuta los scripts de scraping y devuelve un resumen ok/fallidos."""
    pairs = await asyncio.gather(
        *[_check_one(name, script, args, timeout) for name, script, args in SCRAPING_CHECKS]
    )
    results = dict(pairs)
    ok = sum(1 for item in results.values() if item.get("ok"))
    return {
        "total": len(results),
        "ok": ok,
        "failed": len(results) - ok,
        "results": results,
    }
