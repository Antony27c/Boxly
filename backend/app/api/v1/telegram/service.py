"""Avisos automáticos por Telegram: vínculo del cliente con el bot y envío.

Requiere la función ``telegram_automatico`` en el plan del taller y que el cliente
haya abierto el enlace de su portal. Nada de acá frena la operación del taller: si
Telegram falla, la orden o el turno ya quedaron guardados.
"""
import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.pagos.service import cobra_online, puede_pagar
from app.core import telegram
from app.core.config import get_settings
from app.core.email import pesos
from app.core.funciones import FUNCION_TELEGRAM_AUTOMATICO, taller_tiene
from app.core.suscripcion import ZONA_ARGENTINA
from app.db.session import SessionLocal, fijar_taller
from app.models import (
    Cliente,
    ConfiguracionTaller,
    Notificacion,
    Orden,
    Taller,
    Turno,
    Usuario,
    VinculoTelegram,
)
from app.schemas.orden import ESTADOS_ORDEN
from app.schemas.telegram import EnlaceTelegramResponse, MiTelegramResponse

logger = logging.getLogger(__name__)

VIDA_ENLACE = timedelta(minutes=30)
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

AYUDA = (
    "Este bot solo manda los avisos de tu taller; no lee respuestas. "
    "Si necesitás algo, comunicate con el taller.\n\nPara dejar de recibirlos, mandá /baja."
)
SIN_CODIGO = (
    "¡Hola! Para recibir los avisos de tu auto, entrá a tu portal de Boxly y tocá "
    "«Recibir avisos por Telegram»."
)
ENLACE_VENCIDO = "Ese enlace ya se usó o venció. Pedí uno nuevo desde tu portal de Boxly."


# --- Vínculo desde el portal ------------------------------------------------------


def _habilitado(db: Session, taller_id: int | None) -> bool:
    if not telegram.configurado() or taller_id is None:
        return False
    taller = db.get(Taller, taller_id)
    return taller is not None and taller_tiene(db, taller, FUNCION_TELEGRAM_AUTOMATICO)


def _cliente_id(usuario: Usuario) -> int:
    if usuario.cliente_id is None:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="Tu usuario no está vinculado a un cliente"
        )
    return usuario.cliente_id


def _vinculo(db: Session, cliente_id: int) -> VinculoTelegram | None:
    return db.scalar(select(VinculoTelegram).where(VinculoTelegram.cliente_id == cliente_id))


def _hash(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()


def estado(db: Session, usuario: Usuario) -> MiTelegramResponse:
    vinculo = _vinculo(db, _cliente_id(usuario))
    return MiTelegramResponse(
        disponible=_habilitado(db, usuario.taller_id),
        vinculado=vinculo is not None and vinculo.chat_id is not None,
    )


def crear_enlace(db: Session, usuario: Usuario) -> EnlaceTelegramResponse:
    """Enlace de un solo uso. Pedir otro anula el anterior, no el chat ya vinculado."""
    cliente_id = _cliente_id(usuario)
    if not _habilitado(db, usuario.taller_id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Tu taller no tiene los avisos por Telegram."
        )
    vinculo = _vinculo(db, cliente_id)
    if vinculo is None:
        vinculo = VinculoTelegram(cliente_id=cliente_id, taller_id=usuario.taller_id)
        db.add(vinculo)
    codigo = secrets.token_urlsafe(24)
    vinculo.codigo_hash = _hash(codigo)
    vinculo.codigo_vence_en = datetime.now(timezone.utc) + VIDA_ENLACE
    db.commit()
    bot = get_settings().telegram_bot_username.lstrip("@")
    return EnlaceTelegramResponse(
        url=f"https://t.me/{bot}?start={codigo}", vence_en=vinculo.codigo_vence_en
    )


def desvincular(db: Session, usuario: Usuario) -> None:
    vinculo = _vinculo(db, _cliente_id(usuario))
    if vinculo is not None:
        db.delete(vinculo)
        db.commit()


# --- Mensajes que recibe el bot ---------------------------------------------------


def nombre_taller(db: Session, taller_id: int) -> str:
    config = db.scalar(
        select(ConfiguracionTaller).where(ConfiguracionTaller.taller_id == taller_id)
    )
    if config is not None and config.nombre and config.nombre != "Mi taller":
        return config.nombre
    return db.get(Taller, taller_id).nombre


def _vincular_chat(db: Session, chat_id: int, codigo: str) -> str:
    vinculo = db.scalar(select(VinculoTelegram).where(VinculoTelegram.codigo_hash == _hash(codigo)))
    ahora = datetime.now(timezone.utc)
    if vinculo is None or vinculo.codigo_vence_en is None or vinculo.codigo_vence_en < ahora:
        return ENLACE_VENCIDO
    if not _habilitado(db, vinculo.taller_id):
        return "Tu taller ya no tiene los avisos por Telegram."
    vinculo.chat_id = chat_id
    vinculo.vinculado_en = ahora
    vinculo.codigo_hash = None
    vinculo.codigo_vence_en = None
    db.commit()
    return (
        f"¡Listo! Vas a recibir acá los avisos de {nombre_taller(db, vinculo.taller_id)}: "
        "cambios de tu auto, turnos y cobros.\n\nPara dejar de recibirlos, mandá /baja."
    )


def _dar_de_baja(db: Session, chat_id: int) -> str:
    vinculos = db.scalars(select(VinculoTelegram).where(VinculoTelegram.chat_id == chat_id)).all()
    for vinculo in vinculos:
        db.delete(vinculo)
    db.commit()
    return (
        "Listo, no te mandamos más avisos. Podés volver a activarlos desde tu portal."
        if vinculos
        else "No tenías avisos activados en este chat."
    )


def procesar_mensaje(db: Session, update: dict) -> tuple[int, str] | None:
    """Atiende un mensaje al bot y devuelve ``(chat, respuesta)``. Ignora los grupos."""
    mensaje = update.get("message")
    chat = mensaje.get("chat") if isinstance(mensaje, dict) else None
    if not isinstance(chat, dict) or chat.get("type") != "private" or not isinstance(chat.get("id"), int):
        return None
    partes = str(mensaje.get("text") or "").split()
    comando = partes[0].lower() if partes else ""
    if comando == "/start":
        texto = _vincular_chat(db, chat["id"], partes[1]) if len(partes) > 1 else SIN_CODIGO
    elif comando in ("/baja", "/stop"):
        texto = _dar_de_baja(db, chat["id"])
    else:
        texto = AYUDA
    return chat["id"], texto


# --- Avisos al cliente ------------------------------------------------------------


def chat_del_cliente(db: Session, cliente_id: int, taller_id: int) -> int | None:
    vinculo = _vinculo(db, cliente_id)
    if vinculo is None or vinculo.chat_id is None or not _habilitado(db, taller_id):
        return None
    return vinculo.chat_id


def mandar(db: Session, chat_id: int, texto: str) -> telegram.ResultadoTelegram:
    envio = telegram.enviar(chat_id, texto)
    if envio.chat_perdido:
        _dar_de_baja(db, chat_id)
    return envio


def cuando(fecha: datetime) -> str:
    return f"{DIAS[fecha.weekday()]} {fecha:%d/%m} a las {fecha:%H:%M}"


def auto(vehiculo) -> str:
    return f"{vehiculo.marca} {vehiculo.modelo} ({vehiculo.patente})" if vehiculo else "auto"


def _texto_orden(db: Session, orden: Orden, comentario: str, tipo: str) -> str:
    lineas = [nombre_taller(db, orden.taller_id)]
    vehiculo = auto(orden.vehiculo)
    if tipo == "cobro":
        lineas.append(f"El total de tu {vehiculo} es {pesos(orden.costo_final)}.")
    else:
        lineas.append(f"Tu {vehiculo} cambió de estado: {ESTADOS_ORDEN[orden.estado][0]}.")
        if comentario:
            lineas.append(f"«{comentario}»")
        if puede_pagar(orden):
            lineas.append(f"Total a pagar: {pesos(orden.costo_final)}.")
    if puede_pagar(orden) and not cobra_online(orden.taller_id):
        lineas.append("Pagás en el taller.")
    lineas.append(
        f"Seguimiento: {get_settings().frontend_url.rstrip('/')}/portal/orden/{orden.id}"
    )
    return "\n\n".join(lineas)


def avisar_orden(orden_id: int, comentario: str, tipo: str = "cambio_estado") -> None:
    """Segundo plano, con sesión propia. Deja el comprobante junto a los del correo."""
    try:
        with SessionLocal() as db:
            orden = db.get(Orden, orden_id)
            if orden is None:
                return
            fijar_taller(db, orden.taller_id)
            chat_id = chat_del_cliente(db, orden.cliente_id, orden.taller_id)
            if chat_id is None:
                return
            estado_orden = orden.estado
            asunto = (
                f"Cobro de la orden {orden.codigo}"
                if tipo == "cobro"
                else f"Orden {orden.codigo}: {ESTADOS_ORDEN[estado_orden][0]}"
            )
            envio = mandar(db, chat_id, _texto_orden(db, orden, comentario, tipo))
            db.add(
                Notificacion(
                    orden_id=orden_id, tipo=tipo, canal="telegram", estado_orden=estado_orden,
                    destinatario="Telegram", asunto=asunto, resultado=envio.resultado,
                    error=envio.error,
                )
            )
            db.commit()
    except Exception:
        logger.exception("Falló el aviso de Telegram de la orden %s", orden_id)


def programar_aviso_orden(
    tareas: BackgroundTasks | None, orden_id: int, comentario: str = "", tipo: str = "cambio_estado"
) -> None:
    if tareas is not None and telegram.configurado():
        tareas.add_task(avisar_orden, orden_id, comentario, tipo)


def _mandar_turno(chat_id: int, texto: str) -> None:
    try:
        with SessionLocal() as db:
            mandar(db, chat_id, texto)
    except Exception:
        logger.exception("Falló el aviso de Telegram de un turno")


_TEXTO_TURNO = {
    "nuevo": "Tenés un turno el {cuando}.",
    "movido": "Tu turno cambió: ahora es el {cuando}.",
    "confirmado": "Tu turno del {cuando} está confirmado.",
    "cancelado": "Se canceló tu turno del {cuando}.",
}


def programar_aviso_turno(
    db: Session, tareas: BackgroundTasks | None, turno: Turno, evento: str
) -> None:
    """``evento``: nuevo, movido, confirmado o cancelado. Los turnos pasados no avisan.

    El texto se arma ahora y no en segundo plano: al borrar un turno ya no estaría.
    """
    if tareas is None or not telegram.configurado():
        return
    # La hora del turno es la de pared del taller, sin zona.
    ahora = datetime.now(ZONA_ARGENTINA).replace(tzinfo=None)
    fecha = turno.fecha_hora.replace(tzinfo=None)
    if fecha < ahora:
        return
    try:
        chat_id = chat_del_cliente(db, turno.cliente_id, turno.taller_id)
        if chat_id is None:
            return
        lineas = [
            nombre_taller(db, turno.taller_id), _TEXTO_TURNO[evento].format(cuando=cuando(fecha))
        ]
        if turno.vehiculo is not None:
            lineas.append(f"Auto: {auto(turno.vehiculo)}")
        tareas.add_task(_mandar_turno, chat_id, "\n\n".join(lineas))
    except Exception:
        logger.exception("Falló el aviso de Telegram de un turno")


def borrar_vinculo_de_cliente(db: Session, cliente: Cliente) -> None:
    """Para borrar la ficha del cliente; el commit lo hace quien llama."""
    vinculo = _vinculo(db, cliente.id)
    if vinculo is not None:
        db.delete(vinculo)
