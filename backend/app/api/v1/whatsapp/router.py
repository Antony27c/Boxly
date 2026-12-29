import secrets
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse

from app.api.v1.whatsapp import service
from app.core import whatsapp
from app.core.config import get_settings
from app.core.dependencies import DbSession
from app.schemas.usuario import MessageResponse

router = APIRouter(prefix="/whatsapp", tags=["Bot de WhatsApp"])


async def _cuerpo(request: Request) -> bytes:
    # La firma se calcula sobre los bytes tal como llegaron.
    return await request.body()


@router.get("/webhook", response_class=PlainTextResponse, summary="Alta del webhook en Meta")
def verificar(
    modo: Annotated[str, Query(alias="hub.mode")] = "",
    palabra: Annotated[str, Query(alias="hub.verify_token")] = "",
    desafio: Annotated[str, Query(alias="hub.challenge", max_length=200)] = "",
) -> str:
    # Sin configurar, la palabra vacía sería válida: se rechaza todo.
    if (
        whatsapp.numero_boxly() is None
        or modo != "subscribe"
        or not secrets.compare_digest(
            palabra.encode(), get_settings().whatsapp_verificacion.encode()
        )
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="No autorizado")
    return desafio


@router.post("/webhook", response_model=MessageResponse, summary="Mensajes que recibe el bot")
def webhook(
    db: DbSession,
    tareas: BackgroundTasks,
    cuerpo: Annotated[bytes, Depends(_cuerpo)],
    firma: Annotated[str | None, Header(alias="X-Hub-Signature-256")] = None,
) -> MessageResponse:
    if whatsapp.numero_boxly() is None or not whatsapp.firma_valida(cuerpo, firma):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="No autorizado")
    for respuesta in service.procesar(db, cuerpo):
        tareas.add_task(whatsapp.enviar, *respuesta)
    return MessageResponse(detail="ok")
