"""Avisos de un turno al cliente: por Telegram si lo activó y por correo si tiene uno cargado."""
import logging
from datetime import datetime

from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.telegram import service as telegram_service
from app.core.email import enviar_aviso_turno
from app.core.marca import con_marca
from app.core.suscripcion import ZONA_ARGENTINA
from app.models import ConfiguracionTaller, Turno

logger = logging.getLogger(__name__)


def datos_correo(db: Session, turno: Turno, evento: str) -> dict:
    """Argumentos de ``enviar_aviso_turno``."""
    return {
        "email": turno.cliente.email,
        "nombre": turno.cliente.nombre,
        "taller": telegram_service.nombre_taller(db, turno.taller_id),
        "evento": evento,
        "cuando": telegram_service.cuando(turno.fecha_hora),
        "auto": telegram_service.auto(turno.vehiculo) if turno.vehiculo else None,
        "telefono": db.scalar(
            select(ConfiguracionTaller.telefono).where(
                ConfiguracionTaller.taller_id == turno.taller_id
            )
        ),
        **con_marca(db, turno.taller_id),
    }


def programar(db: Session, tareas: BackgroundTasks | None, turno: Turno, evento: str) -> None:
    """``evento``: nuevo, movido, confirmado o cancelado. Los turnos pasados no avisan.

    Los textos se arman ahora y no en segundo plano: al borrar un turno ya no estaría.
    """
    # La hora del turno es la de pared del taller, sin zona.
    ahora = datetime.now(ZONA_ARGENTINA).replace(tzinfo=None)
    if tareas is None or turno.fecha_hora.replace(tzinfo=None) < ahora:
        return
    telegram_service.programar_aviso_turno(db, tareas, turno, evento)
    try:
        if turno.cliente.email:
            tareas.add_task(enviar_aviso_turno, **datos_correo(db, turno, evento))
    except Exception:
        # El turno ya está guardado: un problema con el aviso no lo puede romper.
        logger.exception("No se pudo preparar el correo del turno %s", turno.id)
