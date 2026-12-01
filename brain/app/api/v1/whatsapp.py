"""Endpoint de recepción de eventos desde el puente WhatsApp (Baileys)."""

from typing import List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.core.schemas import ApiResponse
from app.core.security import verify_internal_token
from app.services import recap_service
from app.services.command_router import parse_command, route_command_full
from app.services import status_service
from app.services.state_service import (
    handle_message_delete,
    handle_message_edit,
    record_group_message,
    store_message,
)

router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])


class WhatsAppEvent(BaseModel):
    """Evento normalizado enviado por bridge-wa."""

    event_type: str
    chat_id: str
    sender_id: str
    sender_name: str = "Usuario"
    message_id: Optional[str] = None
    text: str = ""
    is_group: bool = False
    has_media: bool = False
    mentioned_ids: List[str] = []
    whatsapp_connected: Optional[bool] = None
    bridge_uptime_seconds: Optional[float] = None


@router.post(
    "/events",
    response_model=ApiResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def receive_whatsapp_event(event: WhatsAppEvent) -> ApiResponse:
    """Recibe eventos desde Baileys y devuelve acciones inmediatas si aplica."""
    if event.event_type == "message":
        if event.is_group and event.chat_id and event.sender_id:
            record_group_message(event.chat_id, event.sender_id, event.sender_name)
            recap_service.add_message(event.chat_id, event.sender_name, event.text)
        if event.message_id and event.text.strip() and not event.has_media:
            store_message(event.message_id, event.text.strip())
        if event.text.strip():
            status_service.record_message(
                event.sender_id,
                is_command=parse_command(event.text) is not None,
            )
            result = await route_command_full(
                event.text,
                chat_id=event.chat_id,
                sender_id=event.sender_id,
                sender_name=event.sender_name,
                mentioned_ids=event.mentioned_ids,
                whatsapp_connected=event.whatsapp_connected,
                bridge_uptime_seconds=event.bridge_uptime_seconds,
            )
            if result:
                return ApiResponse(
                    ok=True,
                    data={
                        "reply_text": result.reply_text,
                        "media_path": result.media_path,
                        "media_paths": result.media_paths,
                        "media_type": result.media_type,
                        "reaction": result.reaction,
                        "action": result.action,
                        "action_payload": result.action_payload,
                    },
                )

    if event.event_type == "message_edit" and event.message_id:
        notify = handle_message_edit(event.message_id, event.text.strip(), event.sender_name)
        return ApiResponse(ok=True, data={"reply_text": notify, "media_path": None, "media_type": None, "action": None})

    if event.event_type == "message_delete" and event.message_id:
        notify = handle_message_delete(event.message_id, event.sender_name)
        return ApiResponse(ok=True, data={"reply_text": notify, "media_path": None, "media_type": None, "action": None})

    return ApiResponse(ok=True, data={"reply_text": None, "media_path": None, "media_type": None, "action": None})
