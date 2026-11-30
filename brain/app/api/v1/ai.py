"""Endpoint de IA (Groq) para el cerebro y para n8n."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.schemas import ApiResponse
from app.core.security import verify_internal_token
from app.services import groq_service

router = APIRouter(prefix="/ai", tags=["ai"])


class GroqRequest(BaseModel):
    prompt: str
    system: str = ""


@router.post(
    "/groq",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def groq_completion(req: GroqRequest) -> ApiResponse:
    """Consulta a Groq y devuelve el texto generado."""
    text = await groq_service.ask_groq(req.prompt, req.system)
    if text is None:
        return ApiResponse(ok=False, error="Groq no disponible (revisa GROQ_API_KEY).")
    return ApiResponse(ok=True, data={"text": text})
