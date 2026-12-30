import secrets
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Header, HTTPException, status

from app.api.v1.telegram import service
from app.core import telegram
from app.core.dependencies import ClienteUser, DbSession
from app.schemas.telegram import EnlaceTelegramResponse, MiTelegramResponse
from app.schemas.usuario import MessageResponse

router = APIRouter(tags=["Avisos por Telegram"])


@router.get("/mi-telegram", response_model=MiTelegramResponse, summary="¿Recibo avisos por Telegram?")
def mi_telegram(db: DbSession, usuario: ClienteUser) -> MiTelegramResponse:
    return service.estado(db, usuario)


@router.post(
    "/mi-telegram/enlace",
    response_model=EnlaceTelegramResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Enlace de un solo uso para activar los avisos",
)
def crear_enlace(db: DbSession, usuario: ClienteUser) -> EnlaceTelegramResponse:
    return service.crear_enlace(db, usuario)


@router.delete("/mi-telegram", response_model=MessageResponse, summary="Dejar de recibir avisos")
def desvincular(db: DbSession, usuario: ClienteUser) -> MessageResponse:
    service.desvincular(db, usuario)
    return MessageResponse(detail="Avisos por Telegram desactivados")


@router.post("/telegram/webhook", response_model=MessageResponse, summary="Mensajes que recibe el bot")
def webhook(
    db: DbSession,
    tareas: BackgroundTasks,
    datos: Annotated[dict | None, Body()] = None,
    secreto: Annotated[str | None, Header(alias="X-Telegram-Bot-Api-Secret-Token")] = None,
) -> MessageResponse:
    # Sin bot configurado el secreto sería público: se rechaza todo.
    if not telegram.configurado() or not secrets.compare_digest(
        (secreto or "").encode(), telegram.secreto_webhook().encode()
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="No autorizado")
    respuesta = service.procesar_mensaje(db, datos or {})
    if respuesta is not None:
        tareas.add_task(service.contestar, *respuesta)
    return MessageResponse(detail="ok")
