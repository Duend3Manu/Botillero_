"""Esquemas de respuesta estándar para la API v1."""

from typing import Any, Optional
from pydantic import BaseModel


class ApiResponse(BaseModel):
    """Formato uniforme para todas las respuestas de BoTillero 2.0."""

    ok: bool = True
    data: Optional[Any] = None
    error: Optional[str] = None
