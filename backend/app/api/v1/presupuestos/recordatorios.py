"""Recordatorio de presupuestos sin respuesta (lo dispara scripts/recordar_presupuestos.py)."""
import logging
from datetime import datetime, timedelta, timezone

import anyio
from sqlalchemy import select, update

from app.api.v1.ordenes.service import orden_service
from app.api.v1.telegram.recordatorios import taller_operativo
from app.api.v1.telegram.service import avisar_orden
from app.core import telegram
from app.core.funciones import FUNCION_PRESUPUESTO_PARTES, taller_tiene
from app.core.suscripcion import ZONA_ARGENTINA
from app.db.session import SessionLocal
from app.models import Presupuesto, Taller

logger = logging.getLogger(__name__)

HORA_DESDE, HORA_HASTA = 10, 20
ESPERA = timedelta(days=1)
# Más viejo que esto no se recuerda: el taller ya lo habrá hablado por otro lado.
TOPE = timedelta(days=7)
TIPO = "recordatorio_presupuesto"


def en_horario(ahora: datetime | None = None) -> bool:
    ahora = (ahora or datetime.now(timezone.utc)).astimezone(ZONA_ARGENTINA)
    return HORA_DESDE <= ahora.hour < HORA_HASTA


def _reservar(presupuesto_id: int) -> tuple[int, str | None] | None:
    """Lo marca antes de mandar: dos corridas a la vez no avisan dos veces."""
    with SessionLocal() as db:
        presupuesto = db.get(Presupuesto, presupuesto_id)
        taller = db.get(Taller, presupuesto.taller_id)
        if not taller_operativo(taller) or not taller_tiene(db, taller, FUNCION_PRESUPUESTO_PARTES):
            return None
        datos = presupuesto.orden_id, presupuesto.orden.cliente.email
        reservado = db.execute(
            update(Presupuesto)
            .where(
                Presupuesto.id == presupuesto_id, Presupuesto.estado == "enviado",
                Presupuesto.recordado_en.is_(None),
            )
            .values(recordado_en=datetime.now(timezone.utc))
            .execution_options(synchronize_session=False)
        ).rowcount
        db.commit()
        return datos if reservado == 1 else None


async def _correo(orden_id: int) -> None:
    # El servicio espera correr en un hilo, como las tareas de fondo de la API.
    await anyio.to_thread.run_sync(orden_service.enviar_y_registrar_aviso, orden_id, "", None, TIPO)


def recordar() -> int:
    """Recorre todos los talleres. Con una duda sin contestar no insiste: le toca al taller."""
    ahora = datetime.now(timezone.utc)
    recordados = 0
    with SessionLocal() as db:
        ids = db.scalars(
            select(Presupuesto.id)
            .where(
                Presupuesto.estado == "enviado", Presupuesto.recordado_en.is_(None),
                Presupuesto.consultado_en.is_(None),
                Presupuesto.enviado_en <= ahora - ESPERA, Presupuesto.enviado_en >= ahora - TOPE,
            )
            .order_by(Presupuesto.id)
        ).all()
    for presupuesto_id in ids:
        try:
            datos = _reservar(presupuesto_id)
            if datos is None:
                continue
            orden_id, email = datos
            if telegram.configurado():
                avisar_orden(orden_id, "", TIPO)
            if email:
                anyio.run(_correo, orden_id)
            recordados += 1
        except Exception:
            logger.exception("Falló el recordatorio del presupuesto %s", presupuesto_id)
    return recordados
