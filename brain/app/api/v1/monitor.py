"""Endpoints de monitoreo y salud del sistema."""

import sqlite3

import httpx
from fastapi import APIRouter, Depends
from app.config import settings
from app.core.schemas import ApiResponse
from app.core.security import verify_internal_token
from app.services import status_service

router = APIRouter(prefix="/monitor", tags=["monitor"])


def _check_sqlite() -> dict:
    """Verifica conectividad básica de solo lectura con SQLite."""
    if not settings.db_path.exists():
        return {"connected": False, "path": str(settings.db_path)}
    conn = sqlite3.connect(f"file:{settings.db_path}?mode=ro", uri=True)
    try:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        return {"connected": True, "journal_mode": mode}
    finally:
        conn.close()


@router.get(
    "/health",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
def monitor_health() -> ApiResponse:
    """Devuelve estado detallado del cerebro central y SQLite."""
    return ApiResponse(
        ok=True,
        data={
            "service": settings.bot_name,
            "version": settings.api_version,
            "sqlite": _check_sqlite(),
        },
    )


@router.get(
    "/system",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
def monitor_system() -> ApiResponse:
    """Devuelve RAM, CPU y disco del contenedor/host."""
    return ApiResponse(ok=True, data=status_service.get_system_stats())


@router.get(
    "/stack",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def stack_health() -> ApiResponse:
    """Estado agregado de la pila: cerebro, puente WhatsApp y n8n."""
    sqlite_status = _check_sqlite()
    result = {"brain": {"ok": sqlite_status.get("connected", False), "sqlite": sqlite_status}}

    async with httpx.AsyncClient(timeout=3.0) as client:
        try:
            bridge = await client.get(f"{settings.bridge_url}/health")
            result["bridge"] = {
                "ok": bridge.status_code == 200,
                "detail": bridge.json() if bridge.status_code == 200 else None,
            }
        except Exception:
            result["bridge"] = {"ok": False, "detail": None}

        try:
            n8n = await client.get(f"{settings.n8n_url}/healthz")
            result["n8n"] = {"ok": n8n.status_code == 200}
        except Exception:
            result["n8n"] = {"ok": False}

    ok = all(item.get("ok") for item in result.values())
    return ApiResponse(ok=ok, data=result)


@router.get(
    "/scripts",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def scripts_health() -> ApiResponse:
    """Ejecuta los scripts de scraping y reporta cuáles responden OK."""
    from app.services import scripts_health_service

    data = await scripts_health_service.check_scripts()
    return ApiResponse(ok=data["failed"] == 0, data=data)
