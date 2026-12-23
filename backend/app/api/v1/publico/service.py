"""Lógica de la API pública de la landing (docs/Landing.md, L5)."""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import BackgroundTasks, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.email import enviar_aviso_solicitud
from app.core.ip import ip_cliente
from app.models import Plan, SolicitudContacto
from app.schemas.publico import ContactoCreate

logger = logging.getLogger(__name__)

LIMITE_POR_IP = 5
VENTANA_LIMITE = timedelta(hours=1)
MENSAJE_LIMITE = "Recibimos varias solicitudes, probá más tarde"


def planes_activos(db: Session) -> list[Plan]:
    return list(
        db.scalars(
            select(Plan).where(Plan.activo.is_(True)).order_by(Plan.precio_mensual, Plan.codigo)
        )
    )


async def avisar_solicitud(data: ContactoCreate) -> None:
    """Corre después de responder: si el correo falla, la solicitud ya está guardada."""
    try:
        envio = await enviar_aviso_solicitud(
            data.nombre, data.taller, str(data.email), data.telefono, data.ciudad, data.mensaje
        )
    except Exception:
        logger.exception("Solicitud guardada, pero falló el aviso por correo")
        return
    if envio.resultado != "enviado":
        logger.error(
            "Solicitud guardada, pero el aviso no salió (%s): %s", envio.resultado, envio.error
        )


def registrar_contacto(
    db: Session, data: ContactoCreate, request: Request, tareas: BackgroundTasks
) -> None:
    """Guarda la solicitud y avisa por correo. Con el campo trampa lleno no hace nada."""
    if data.sitio_web:
        return

    # IP de la conexión (app.core.ip): un X-Forwarded-For falso no saltea el límite.
    ip = ip_cliente(request)

    ahora = datetime.now(timezone.utc)
    if ip:
        recientes = db.scalar(
            select(func.count(SolicitudContacto.id)).where(
                SolicitudContacto.ip == ip,
                SolicitudContacto.creado_en >= ahora - VENTANA_LIMITE,
            )
        ) or 0
        if recientes >= LIMITE_POR_IP:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=MENSAJE_LIMITE)

    db.add(
        SolicitudContacto(
            nombre=data.nombre,
            taller=data.taller,
            email=str(data.email),
            telefono=data.telefono,
            ciudad=data.ciudad,
            mensaje=data.mensaje,
            ip=ip,
            # Explícito (no server_default) para que el conteo compare igual en SQLite.
            creado_en=ahora,
        )
    )
    db.commit()
    tareas.add_task(avisar_solicitud, data)
