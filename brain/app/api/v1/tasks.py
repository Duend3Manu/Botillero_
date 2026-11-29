"""Endpoints de tareas programadas (n8n) y monitoreo."""

import json
import time
from typing import Set
from fastapi import APIRouter, Depends
from app.core.schemas import ApiResponse
from app.core.security import verify_internal_token
from app.db.database import db_session, init_db
from app.services import admin_service, monitor_service, script_runner

router = APIRouter(tags=["tasks-monitor"])
_RUNNING_TASKS: Set[str] = set()


@router.post(
    "/tasks/run/{task_name}",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def run_scheduled_task(task_name: str) -> ApiResponse:
    """Ejecuta una tarea periódica evitando duplicados y controlando alertas."""
    if task_name in _RUNNING_TASKS:
        return ApiResponse(
            ok=True,
            data={"task": task_name, "status": "skipped", "reason": "already_running"},
        )

    _RUNNING_TASKS.add(task_name)
    started_at = int(time.time() * 1000)
    monitor_service.set_agent_state("automation", "working", f"Ejecutando {task_name}")

    try:
        summary = ""
        alert_text = None

        if task_name == "daily_backup":
            backup_file = monitor_service.run_sqlite_backup()
            summary = f"Respaldo creado: {backup_file.name}"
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
        else:
            return ApiResponse(ok=False, error=f"Tarea desconocida: {task_name}")

        if alert_text and monitor_service.register_incident_and_check_alert(
            "task_alert", f"alert:{task_name}", alert_text
        ):
            await monitor_service.send_whatsapp_alert(alert_text)

        duration_ms = int(time.time() * 1000) - started_at
        monitor_service.set_agent_state("automation", "idle", f"Última tarea OK: {task_name}")
        return ApiResponse(
            ok=True,
            data={"task": task_name, "status": "ok", "duration_ms": duration_ms, "summary": summary},
        )
    except Exception as exc:
        duration_ms = int(time.time() * 1000) - started_at
        msg = str(exc)
        monitor_service.set_agent_state("monitor", "error", f"Fallo en {task_name}: {msg[:80]}")
        if monitor_service.register_incident_and_check_alert(
            "scheduler", f"task:{task_name}", msg
        ):
            await monitor_service.send_whatsapp_alert(
                f"⚠️ *BoTillero 2.0 — Error en tarea `{task_name}`*\n{msg[:300]}"
            )
        return ApiResponse(
            ok=False,
            data={"task": task_name, "status": "error", "duration_ms": duration_ms},
            error=msg,
        )
    finally:
        _RUNNING_TASKS.discard(task_name)


@router.get(
    "/monitor/incidents",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
def list_incidents() -> ApiResponse:
    """Lista los incidentes registrados ordenados por última ocurrencia."""
    init_db()
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, component, error_key, message, count, first_seen, last_seen, status
            FROM incidents
            ORDER BY last_seen DESC
            LIMIT 30
            """
        ).fetchall()
    return ApiResponse(ok=True, data=[dict(r) for r in rows])


@router.get(
    "/tasks/due",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
def get_due_tasks() -> ApiResponse:
    """Devuelve tareas programadas vencidas (ej: desbaneos)."""
    return ApiResponse(ok=True, data=admin_service.get_due_tasks())


@router.post(
    "/tasks/{task_id}/complete",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
def complete_due_task(task_id: int) -> ApiResponse:
    """Marca como completada una tarea programada."""
    ok = admin_service.complete_task(task_id)
    return ApiResponse(ok=ok, data={"task_id": task_id, "completed": ok})
