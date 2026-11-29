"""Endpoints de estado real para la Oficina Virtual 3D (Three.js)."""

from fastapi import APIRouter, Depends, HTTPException
from app.core.schemas import ApiResponse
from app.core.security import verify_internal_token
from app.db.database import db_session, init_db
from app.services.monitor_service import set_agent_state

router = APIRouter(prefix="/office", tags=["office"])


@router.get(
    "/state",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
def get_office_state() -> ApiResponse:
    """Devuelve el estado en vivo de agentes, tareas, incidentes y actividad."""
    init_db()
    with db_session() as conn:
        agents = [
            dict(r)
            for r in conn.execute(
                "SELECT agent_id, display_name, status, current_task, updated_at FROM agent_states"
            ).fetchall()
        ]
        events = [
            dict(r)
            for r in conn.execute(
                "SELECT id, agent_id, event_type, summary, created_at FROM office_events ORDER BY created_at DESC LIMIT 15"
            ).fetchall()
        ]
        recent_jobs = [
            dict(r)
            for r in conn.execute(
                "SELECT id, job_name, status, duration_ms, started_at FROM job_runs ORDER BY started_at DESC LIMIT 10"
            ).fetchall()
        ]
        pending_tickets = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE resolved = 0"
        ).fetchone()[0]
        completed_tickets = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE resolved = 1"
        ).fetchone()[0]
        open_incidents = conn.execute(
            "SELECT COUNT(*) FROM incidents WHERE status = 'open'"
        ).fetchone()[0]

    active_agents = sum(1 for a in agents if a["status"] == "working")
    return ApiResponse(
        ok=True,
        data={
            "agents": agents,
            "summary": {
                "active_agents": active_agents,
                "total_agents": len(agents),
                "pending_tickets": pending_tickets,
                "completed_tickets": completed_tickets,
                "open_incidents": open_incidents,
            },
            "events": events,
            "recent_jobs": recent_jobs,
        },
    )


@router.post(
    "/incidents/{incident_id}/resolve",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
def resolve_incident(incident_id: int) -> ApiResponse:
    """Permite al Director General marcar un incidente como resuelto."""
    init_db()
    with db_session() as conn:
        cur = conn.execute(
            "UPDATE incidents SET status = 'resolved' WHERE id = ?",
            (incident_id,),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Incidente no encontrado")
    set_agent_state("director", "idle", f"Incidente #{incident_id} aprobado/resuelto")
    return ApiResponse(ok=True, data={"incident_id": incident_id, "status": "resolved"})
