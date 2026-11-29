"""Endpoints de monitoreo y salud del sistema."""

import sqlite3
from fastapi import APIRouter, Depends
from app.config import settings
from app.core.schemas import ApiResponse
from app.core.security import verify_internal_token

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
