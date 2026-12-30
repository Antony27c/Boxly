"""Envío de los recordatorios de service (lo dispara scripts/recordar_services.py por cron)."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.api.v1.recordatorios_service.service import canal_de_contacto
from app.api.v1.telegram import service as telegram_service
from app.api.v1.telegram.recordatorios import taller_operativo
from app.core.email import enviar_recordatorio_service
from app.core.funciones import FUNCION_RECORDATORIOS_SERVICE, taller_tiene
from app.core.marca import con_marca
from app.core.suscripcion import ZONA_ARGENTINA, hoy
from app.db.session import SessionLocal
from app.models import ConfiguracionTaller, Orden, RecordatorioService, Taller, Turno

logger = logging.getLogger(__name__)

HORA_DESDE, HORA_HASTA = 10, 13
ANTICIPACION = timedelta(days=7)
# Si no se pudo avisar (sin correo, falla del servicio) se insiste hasta acá.
TOLERANCIA = timedelta(days=7)
VISITA_RECIENTE = timedelta(days=30)


def en_horario(ahora: datetime | None = None) -> bool:
    ahora = (ahora or datetime.now(timezone.utc)).astimezone(ZONA_ARGENTINA)
    return HORA_DESDE <= ahora.hour < HORA_HASTA


def _ya_viene_al_taller(db, fila: RecordatorioService) -> bool:
    """Con un turno por delante, o si el auto ya pasó hace poco, el aviso sobra."""
    ahora = datetime.now(timezone.utc)
    turno = select(Turno.id).where(
        Turno.vehiculo_id == fila.vehiculo_id,
        Turno.estado.in_(("pendiente", "confirmado")),
        Turno.fecha_hora >= ahora.astimezone(ZONA_ARGENTINA).replace(tzinfo=None),
    )
    orden = select(Orden.id).where(
        Orden.vehiculo_id == fila.vehiculo_id, Orden.estado != "cancelado",
        Orden.fecha_ingreso > max(fila.creado_en, ahora - VISITA_RECIENTE),
    )
    return db.scalar(turno.limit(1)) is not None or db.scalar(orden.limit(1)) is not None


def _mandar(db, fila: RecordatorioService, canal: str) -> bool:
    vehiculo = fila.vehiculo
    cliente = vehiculo.cliente
    taller = telegram_service.nombre_taller(db, fila.taller_id)
    telefono = db.scalar(
        select(ConfiguracionTaller.telefono).where(ConfiguracionTaller.taller_id == fila.taller_id)
    )
    auto = telegram_service.auto(vehiculo)
    cuando = f"{fila.fecha:%d/%m/%Y}"
    if fila.km:
        cuando += f" o a los {fila.km:,} km, lo que pase primero".replace(",", ".")
    if canal == "telegram":
        contacto = f" al {telefono}" if telefono else ""
        texto = "\n\n".join([
            telegram_service.titulo(db, fila.taller_id), f"🛢️ A tu {auto} le toca: {fila.trabajo}.",
            f"📅 Fecha sugerida: {cuando}.",
            f"Para pedir turno, comunicate con el taller{contacto}.",
        ])
        chat_id = telegram_service.chat_del_cliente(db, cliente.id, fila.taller_id)
        return telegram_service.mandar(db, chat_id, texto).resultado == "enviado"
    envio = asyncio.run(
        enviar_recordatorio_service(
            cliente.email, cliente.nombre, taller, auto, fila.trabajo, cuando, telefono,
            **con_marca(db, fila.taller_id),
        )
    )
    return envio.resultado == "enviado"


def _reservar(db, recordatorio_id: int, canal: str) -> bool:
    """Marca antes de mandar: dos corridas a la vez no avisan dos veces."""
    reservado = db.execute(
        update(RecordatorioService)
        .where(RecordatorioService.id == recordatorio_id, RecordatorioService.avisado_en.is_(None))
        .values(avisado_en=datetime.now(timezone.utc), canal=canal)
        .execution_options(synchronize_session=False)
    ).rowcount
    db.commit()
    return reservado == 1


def enviar_pendientes() -> tuple[int, int]:
    """Devuelve (enviados, fallidos). Recorre todos los talleres (sesión sin filtro)."""
    dia = hoy()
    enviados = fallidos = 0
    with SessionLocal() as db:
        ids = db.scalars(
            select(RecordatorioService.id)
            .where(
                RecordatorioService.avisado_en.is_(None),
                RecordatorioService.fecha <= dia + ANTICIPACION,
                RecordatorioService.fecha >= dia - TOLERANCIA,
            )
            .order_by(RecordatorioService.fecha, RecordatorioService.id)
        ).all()
    for recordatorio_id in ids:
        # Una sesión por recordatorio: un problema con uno no frena a los demás.
        try:
            with SessionLocal() as db:
                fila = db.get(RecordatorioService, recordatorio_id)
                if fila is None:
                    continue
                taller = db.get(Taller, fila.taller_id)
                if not taller_operativo(taller) or not taller_tiene(
                    db, taller, FUNCION_RECORDATORIOS_SERVICE
                ):
                    continue
                canal = canal_de_contacto(db, fila.vehiculo)
                if canal is None or _ya_viene_al_taller(db, fila):
                    continue
                if not _reservar(db, recordatorio_id, canal):
                    continue
                if _mandar(db, fila, canal):
                    enviados += 1
                    continue
                fallidos += 1
                db.execute(
                    update(RecordatorioService)
                    .where(RecordatorioService.id == recordatorio_id)
                    .values(avisado_en=None, canal=None)
                )
                db.commit()
        except Exception:
            fallidos += 1
            logger.exception("Falló el recordatorio de service %s", recordatorio_id)
    return enviados, fallidos
