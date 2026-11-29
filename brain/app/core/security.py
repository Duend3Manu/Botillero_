"""Autenticación interna entre Node.js, FastAPI, n8n y Oficina 3D."""

import secrets
from fastapi import Header, HTTPException, status
from app.config import settings


def verify_internal_token(
    x_botillero_token: str | None = Header(default=None, alias="X-Botillero-Token"),
) -> str:
    """Valida el token interno usando comparación en tiempo constante."""
    if not x_botillero_token or not secrets.compare_digest(
        x_botillero_token, settings.internal_token
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token interno inválido o ausente",
        )
    return x_botillero_token
