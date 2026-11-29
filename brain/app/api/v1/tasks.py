"""Endpoints de tareas programadas (n8n) y monitoreo."""

from fastapi import APIRouter, Depends
from app.core.schemas import ApiResponse
from app.core.security import verify_internal_token
from app.db.database import db_session, init_db
from app.services import admin_service, scheduler_service

router = APIRouter(tags=["tasks-monitor"])


@router.post(
    "/tasks/run/{task_name}",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def run_scheduled_task(task_name: str) -> ApiResponse:
    """Ejecuta una tarea periódica evitando duplicados y controlando alertas."""
    result = await scheduler_service.execute_task(task_name)
    status = result.get("status")

    if status == "skipped":
        return ApiResponse(
            ok=True,
            data={"task": task_name, "status": "skipped", "reason": result.get("reason")},
        )
    if status == "error":
        return ApiResponse(
            ok=False,
            data={
                "task": task_name,
                "status": "error",
                "duration_ms": result.get("duration_ms"),
            },
            error=result.get("error"),
        )
    return ApiResponse(
        ok=True,
        data={
            "task": task_name,
            "status": "ok",
            "duration_ms": result.get("duration_ms"),
            "summary": result.get("summary"),
        },
    )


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
