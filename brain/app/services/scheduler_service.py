"""Scheduler interno opcional (respaldo de n8n) para tareas periódicas."""

import asyncio
import json
import time
from datetime import datetime
from typing import Dict

from app.services import monitor_service, script_runner

# Reglas: intervalo en segundos o ejecución diaria a cierta hora local.
SCHEDULES: Dict[str, dict] = {
    "metro_check": {"every": 300},
    "transbank_check": {"every": 600},
    "scripts_check": {"every": 1800},
    "daily_backup": {"daily_at_hour": 3},
    "birthday_check": {"daily_at_hour": 10},
}

# Agente responsable + acción visible en la oficina 3D.
AGENT_FOR_TASK: Dict[str, tuple] = {
    "metro_check": ("monitor", "Chequeando el metro…"),
    "transbank_check": ("monitor", "Chequeando Transbank…"),
    "scripts_check": ("dev", "Chequeando scrapers…"),
    "daily_backup": ("automation", "Respaldando SQLite…"),
    "birthday_check": ("automation", "Enviando saludos de cumpleaños…"),
}

_RUNNING: set = set()
_LAST_RUN: Dict[str, float] = {}
_LAST_DAILY: Dict[str, str] = {}
_STARTED = False


async def execute_task(task_name: str) -> dict:
    """Ejecuta una tarea periódica y devuelve un resumen serializable."""
    if task_name not in SCHEDULES:
        return {"status": "error", "error": f"Tarea desconocida: {task_name}"}
    if task_name in _RUNNING:
        return {"status": "skipped", "reason": "already_running"}

    _RUNNING.add(task_name)
    started_at = int(time.time() * 1000)
    agent_id, agent_action = AGENT_FOR_TASK.get(
        task_name, ("automation", f"Ejecutando {task_name}")
    )
    monitor_service.set_agent_state(agent_id, "working", agent_action)

    try:
        summary = ""
        alert_text = None

        if task_name == "daily_backup":
            backup_file = monitor_service.run_sqlite_backup()
            summary = f"Respaldo creado: {backup_file.name}"
        elif task_name == "birthday_check":
            from app.services import birthday_service

            count = await birthday_service.send_birthday_greetings()
            summary = f"Saludos de cumpleaños enviados: {count}"
        elif task_name == "metro_check":
            res = await script_runner.run_script("metro.py")
            if res.code != 0:
                raise RuntimeError(res.stderr or "Fallo en metro.py")
            summary = res.stdout[:200]
            lower = res.stdout.lower()
            if any(w in lower for w in ("cerrada", "cierre total", "suspendido")):
                alert_text = f"🚨 *ALERTA DE METRO*\n\n{res.stdout}"
        elif task_name == "transbank_check":
            res = await script_runner.run_script("transbank.py", ["--json"])
            if res.code != 0:
                raise RuntimeError(res.stderr or "Fallo en transbank.py")
            data = json.loads(res.stdout) if res.stdout else {}
            outages = [k for k, v in data.items() if v == "Major Outage"]
            summary = f"Servicios con caída: {len(outages)}"
            if outages:
                alert_text = "🚨 *ALERTA TRANSBANK*\n\nCaída masiva en:\n- " + "\n- ".join(outages)
        elif task_name == "scripts_check":
            from app.services import scripts_health_service

            result = await scripts_health_service.check_scripts()
            summary = f"Scrapers OK: {result['ok']}/{result['total']}"
            if result["failed"]:
                failed = [name for name, item in result["results"].items() if not item.get("ok")]
                alert_text = "🚨 *Scrapers con fallos*\n\n- " + "\n- ".join(failed)

        if alert_text and monitor_service.register_incident_and_check_alert(
            "task_alert", f"alert:{task_name}", alert_text
        ):
            await monitor_service.send_whatsapp_alert(alert_text)

        duration_ms = int(time.time() * 1000) - started_at
        monitor_service.set_agent_state(agent_id, "idle", f"Última tarea OK: {task_name}")
        return {"status": "ok", "summary": summary, "duration_ms": duration_ms}
    except Exception as exc:
        duration_ms = int(time.time() * 1000) - started_at
        msg = str(exc)
        monitor_service.set_agent_state(agent_id, "error", f"Fallo en {task_name}: {msg[:80]}")
        if monitor_service.register_incident_and_check_alert("scheduler", f"task:{task_name}", msg):
            await monitor_service.send_whatsapp_alert(
                f"⚠️ *BoTillero 2.0 — Error en tarea `{task_name}`*\n{msg[:300]}"
            )
        return {"status": "error", "error": msg, "duration_ms": duration_ms}
    finally:
        _RUNNING.discard(task_name)


def _is_due(task_name: str, rule: dict, now_ts: float, now_dt: datetime) -> bool:
    """Evalúa si una tarea debe ejecutarse según su regla."""
    if "every" in rule:
        if now_ts - _LAST_RUN.get(task_name, 0) >= rule["every"]:
            _LAST_RUN[task_name] = now_ts
            return True
        return False
    if "daily_at_hour" in rule:
        today = now_dt.date().isoformat()
        if now_dt.hour >= rule["daily_at_hour"] and _LAST_DAILY.get(task_name) != today:
            _LAST_DAILY[task_name] = today
            return True
        return False
    return False


async def _scheduler_loop(interval_seconds: int = 30) -> None:
    """Bucle que ejecuta las tareas vencidas cada ``interval_seconds``."""
    while True:
        await asyncio.sleep(interval_seconds)
        now_ts = time.time()
        now_dt = datetime.now()
        for task_name, rule in SCHEDULES.items():
            if _is_due(task_name, rule, now_ts, now_dt):
                await execute_task(task_name)


def start(interval_seconds: int = 30) -> None:
    """Lanza el bucle del scheduler interno (idempotente)."""
    global _STARTED
    if _STARTED:
        return
    _STARTED = True
    asyncio.create_task(_scheduler_loop(interval_seconds))
