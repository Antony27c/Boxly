"""Recordatorio del turno de mañana (lo dispara scripts/recordar_turnos.py por cron)."""
import logging
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import select, update

from app.api.v1.telegram import service
from app.core.suscripcion import SUSPENDIDA, ZONA_ARGENTINA, estado_suscripcion, hoy
from app.db.session import SessionLocal
from app.models import ConfiguracionTaller, Taller, Turno, VinculoTelegram

logger = logging.getLogger(__name__)

HORA_DESDE, HORA_HASTA = 18, 21
ESTADOS = ("pendiente", "confirmado")


def en_horario(ahora: datetime | None = None) -> bool:
    ahora = (ahora or datetime.now(timezone.utc)).astimezone(ZONA_ARGENTINA)
    return HORA_DESDE <= ahora.hour < HORA_HASTA


def _taller_operativo(taller: Taller) -> bool:
    estado = estado_suscripcion(taller.suscripcion_vence_en, tipo_acceso=taller.tipo_acceso)
    return taller.activo and estado != SUSPENDIDA


def _texto(db, turno: Turno) -> str:
    fecha = turno.fecha_hora
    lineas = [
        service.nombre_taller(db, turno.taller_id),
        f"Te esperamos mañana, {service.cuando(fecha)}.",
    ]
    if turno.vehiculo is not None:
        lineas.append(f"Auto: {service.auto(turno.vehiculo)}")
    telefono = db.scalar(
        select(ConfiguracionTaller.telefono).where(ConfiguracionTaller.taller_id == turno.taller_id)
    )
    lineas.append(
        f"Si no podés venir, avisale al taller{f' al {telefono}' if telefono else ''}."
    )
    return "\n\n".join(lineas)


def _reservar(db, turno: Turno) -> bool:
    """Marca el turno antes de mandar: dos corridas a la vez no lo avisan dos veces.
    Vuelve a mirar hora y estado por si el taller lo cambió recién."""
    reservado = db.execute(
        update(Turno)
        .where(
            Turno.id == turno.id, Turno.recordatorio_en.is_(None),
            Turno.fecha_hora == turno.fecha_hora, Turno.estado.in_(ESTADOS),
        )
        .values(recordatorio_en=datetime.now(timezone.utc))
        .execution_options(synchronize_session=False)
    ).rowcount
    db.commit()
    return reservado == 1


def recordar_turnos_de_manana() -> tuple[int, int]:
    """Devuelve (enviados, fallidos). Recorre todos los talleres (sesión sin filtro)."""
    manana = datetime.combine(hoy() + timedelta(days=1), time.min)
    enviados = fallidos = 0
    with SessionLocal() as db:
        ids = db.scalars(
            select(Turno.id)
            .join(VinculoTelegram, VinculoTelegram.cliente_id == Turno.cliente_id)
            .where(
                VinculoTelegram.chat_id.is_not(None), Turno.recordatorio_en.is_(None),
                Turno.estado.in_(ESTADOS),
                Turno.fecha_hora >= manana, Turno.fecha_hora < manana + timedelta(days=1),
            )
            .order_by(Turno.fecha_hora, Turno.id)
        ).all()
    for turno_id in ids:
        # Una sesión por turno: un problema con uno no frena a los demás.
        try:
            with SessionLocal() as db:
                turno = db.get(Turno, turno_id)
                if turno is None or not _taller_operativo(db.get(Taller, turno.taller_id)):
                    continue
                chat_id = service.chat_del_cliente(db, turno.cliente_id, turno.taller_id)
                if chat_id is None:
                    continue
                texto = _texto(db, turno)
                if not _reservar(db, turno):
                    continue
                if service.mandar(db, chat_id, texto).resultado == "enviado":
                    enviados += 1
                    continue
                fallidos += 1
                db.execute(update(Turno).where(Turno.id == turno_id).values(recordatorio_en=None))
                db.commit()
        except Exception:
            fallidos += 1
            logger.exception("Falló el recordatorio del turno %s", turno_id)
    return enviados, fallidos
