"""Punto de entrada de FastAPI para BoTillero 2.0."""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from app.api.v1.ai import router as ai_router
from app.api.v1.monitor import router as monitor_router
from app.api.v1.office import router as office_router
from app.api.v1.tasks import router as tasks_router
from app.api.v1.whatsapp import router as whatsapp_router
from app.config import PROJECT_ROOT, settings
from app.core.schemas import ApiResponse
from app.services import offivo_service, scheduler_service


async def _offivo_loop() -> None:
    """Escribe agents.json y data.json para la oficina offivo."""
    while True:
        try:
            offivo_service.write_agents_file()
            offivo_service.write_data_file()
        except Exception:
            pass
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicia el scheduler interno (opcional) y el puente de offivo."""
    if settings.internal_scheduler:
        scheduler_service.start()
    if settings.offivo_enabled:
        asyncio.create_task(_offivo_loop())
    yield


app = FastAPI(
    title="BoTillero 2.0 Brain API",
    version=settings.api_version,
    lifespan=lifespan,
)


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    """Garantiza respuestas de error consistentes con ApiResponse."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ApiResponse(ok=False, data=None, error=str(exc.detail)).model_dump(),
    )


@app.get("/health", response_model=ApiResponse)
def liveness() -> ApiResponse:
    """Sonda simple de disponibilidad local."""
    return ApiResponse(ok=True, data={"status": "up", "version": settings.api_version})


app.include_router(monitor_router, prefix="/api/v1")
app.include_router(whatsapp_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(office_router, prefix="/api/v1")
app.include_router(ai_router, prefix="/api/v1")

office_dir = PROJECT_ROOT / "office-3d"
if office_dir.exists():
    app.mount("/office", StaticFiles(directory=str(office_dir), html=True), name="office")
