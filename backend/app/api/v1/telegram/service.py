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
from app.api.v1.presupuestos import repository as presupuestos_repository
from app.api.v1.whatsapp import demo
from app.core import telegram
from app.core.config import get_settings
from app.core.email import pesos
from app.core.funciones import FUNCION_TELEGRAM_AUTOMATICO, taller_tiene
from app.core.suscripcion import ZONA_ARGENTINA
from app.core.whatsapp import Mensaje, Opcion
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

# {web} es la dirección de Boxly. El bot manda texto plano: los enlaces van a la vista.
AYUDA = (
    "🔔 Los avisos de tu auto están activados: te escribo cuando cambie algo.\n\n"
    "🚗 Para ver cómo va, entrá a tu portal:\n{web}/portal\n\n"
    "💬 Tu taller no lee este chat. Si necesitás algo, comunicate directamente con ellos.\n\n"
    "Para no recibir más avisos, mandá /baja."
)
SIN_CODIGO = (
    "👋 ¡Hola! Soy el bot de Boxly. Te aviso por acá cómo va tu auto en el taller.\n\n"
    "Para activar los avisos:\n"
    "1️⃣ Entrá a tu portal: {web}/portal\n"
    "2️⃣ Tocá «Recibir avisos por Telegram»\n\n"
    "🔧 ¿Tenés un taller? Tocá «Ver ejemplos» y mirá cómo serían los avisos para tus clientes."
)
ENLACE_VENCIDO = (
    "⌛ Ese enlace ya se usó o venció.\n\nPedí uno nuevo desde tu portal: {web}/portal"
)

# Qué significa cada estado para el dueño del auto.
_ESTADO_PARA_EL_CLIENTE = {
    "pendiente": ("📝", "Te esperamos: el auto todavía no entró al taller."),
    "ingresado": ("📥", "Ya está en el taller. Ahora lo revisa un mecánico."),
    "en_diagnostico": ("🔍", "Lo estamos revisando para encontrar la falla."),
    "esperando_repuestos": ("📦", "Estamos esperando los repuestos para seguir."),
    "listo": ("🎉", "¡Ya podés pasar a buscarlo!"),
    "entregado": ("🤝", "¡Gracias por confiar en nosotros!"),
    "cancelado": ("❌", "La orden se canceló. Si tenés dudas, hablá con el taller."),
}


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


def titulo(db: Session, taller_id: int) -> str:
    """Primera línea de cada aviso; ``telegram.enviar`` la pone en negrita."""
    return telegram.TITULO + nombre_taller(db, taller_id)


def _web() -> str:
    return get_settings().frontend_url.rstrip("/")


def _vincular_chat(db: Session, chat_id: int, codigo: str) -> str:
    vinculo = db.scalar(select(VinculoTelegram).where(VinculoTelegram.codigo_hash == _hash(codigo)))
    ahora = datetime.now(timezone.utc)
    if vinculo is None or vinculo.codigo_vence_en is None or vinculo.codigo_vence_en < ahora:
        return ENLACE_VENCIDO.format(web=_web())
    if not _habilitado(db, vinculo.taller_id):
        return "Tu taller ya no tiene los avisos por Telegram. Consultalo con ellos."
    vinculo.chat_id = chat_id
    vinculo.vinculado_en = ahora
    vinculo.codigo_hash = None
    vinculo.codigo_vence_en = None
    db.commit()
    return (
        f"{titulo(db, vinculo.taller_id)}\n\n✅ ¡Listo! Desde ahora te avisamos por acá:\n\n"
        "🚗 Cómo va tu auto\n📅 Tus turnos\n💵 Cuánto tenés que pagar\n\n"
        "Para no recibir más avisos, mandá /baja."
    )


def _dar_de_baja(db: Session, chat_id: int) -> str:
    vinculos = db.scalars(select(VinculoTelegram).where(VinculoTelegram.chat_id == chat_id)).all()
    for vinculo in vinculos:
        db.delete(vinculo)
    db.commit()
    return (
        "🔕 Listo, no te mandamos más avisos.\n\n"
        f"Si cambiás de idea, los activás de nuevo desde tu portal: {_web()}/portal"
        if vinculos
        else "No tenías avisos activados en este chat."
    )


# La landing abre el bot con t.me/<bot>?start=demo.
INICIO_DEMO = "demo"
# Las opciones de la demo llegan como texto: el título del botón que tocó.
_OPCIONES_DEMO = {
    opcion.titulo: opcion.id
    for opcion in (
        *demo.OPCIONES_MENU, demo.MENU,
        *(Opcion(clave, titulo) for clave, titulo, _, _ in demo.PREGUNTAS),
    )
}


def procesar_mensaje(db: Session, update: dict) -> tuple[int, str | Mensaje] | None:
    """Atiende un mensaje al bot y devuelve ``(chat, respuesta)``. Ignora los grupos."""
    mensaje = update.get("message")
    chat = mensaje.get("chat") if isinstance(mensaje, dict) else None
    if not isinstance(chat, dict) or chat.get("type") != "private" or not isinstance(chat.get("id"), int):
        return None
    escrito = str(mensaje.get("text") or "").strip()
    partes = escrito.split()
    comando = partes[0].lower() if partes else ""
    if escrito in _OPCIONES_DEMO:
        return chat["id"], demo.responder(db, opcion=_OPCIONES_DEMO[escrito])
    if comando == "/start" and partes[1:] == [INICIO_DEMO]:
        return chat["id"], demo.responder(db)
    if comando == "/start" and len(partes) > 1:
        texto = _vincular_chat(db, chat["id"], partes[1])
    elif comando in ("/baja", "/stop", "baja"):
        texto = _dar_de_baja(db, chat["id"])
    else:
        vinculado = db.scalar(
            select(VinculoTelegram.id).where(VinculoTelegram.chat_id == chat["id"]).limit(1)
        )
        if not vinculado:
            return chat["id"], Mensaje(SIN_CODIGO.format(web=_web()), (demo.MENU,))
        texto = AYUDA.format(web=_web())
    return chat["id"], texto


def contestar(chat_id: int, respuesta: str | Mensaje) -> telegram.ResultadoTelegram:
    if isinstance(respuesta, Mensaje):
        return telegram.enviar_mensaje(chat_id, respuesta)
    return telegram.enviar(chat_id, respuesta)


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


def precio(valor) -> str:
    return pesos(valor).replace("$ ", "$").removesuffix(",00")


def _texto_orden(db: Session, orden: Orden, comentario: str, tipo: str) -> str:
    lineas = [titulo(db, orden.taller_id)]
    vehiculo = auto(orden.vehiculo)
    if tipo == "cobro":
        lineas.append(f"💵 El total de tu {vehiculo} es {precio(orden.costo_final)}.")
    elif tipo in ("presupuesto", "recordatorio_presupuesto"):
        items = presupuestos_repository.listar(db, orden.id)[0].items
        lineas.append(
            f"📋 Ya está el presupuesto de tu {vehiculo}."
            if tipo == "presupuesto"
            else f"📋 El presupuesto de tu {vehiculo} está esperando tu respuesta."
        )
        lineas.append("\n".join(f"• {i.descripcion}: {precio(i.subtotal)}" for i in items[:10]))
        lineas.append(
            f"💵 Total: {precio(sum(i.subtotal for i in items))}\n"
            "Entrá a tu portal para aceptarlo, rechazarlo o preguntar."
        )
    else:
        icono, frase = _ESTADO_PARA_EL_CLIENTE[orden.estado]
        lineas.append(f"{icono} Tu {vehiculo}: {ESTADOS_ORDEN[orden.estado][0]}\n{frase}")
        if comentario:
            lineas.append(f"💬 «{comentario}»")
        if puede_pagar(orden):
            lineas.append(f"💵 Total a pagar: {precio(orden.costo_final)}")
    if puede_pagar(orden) and not cobra_online(orden.taller_id):
        lineas.append("Pagás en el taller.")
    lineas.append(f"👉 Mirá el detalle: {_web()}/portal/orden/{orden.id}")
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
            asunto = {
                "cobro": f"Cobro de la orden {orden.codigo}",
                "presupuesto": f"Presupuesto de la orden {orden.codigo}",
                "recordatorio_presupuesto": f"Recordatorio del presupuesto de la orden {orden.codigo}",
            }.get(tipo, f"Orden {orden.codigo}: {ESTADOS_ORDEN[estado_orden][0]}")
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
    "nuevo": "📅 Tenés un turno el {cuando}.",
    "movido": "🔄 Tu turno cambió: ahora es el {cuando}.",
    "confirmado": "✅ Tu turno del {cuando} está confirmado. ¡Te esperamos!",
    "cancelado": "❌ Se canceló tu turno del {cuando}.\nPara pedir otro, comunicate con el taller.",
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
            titulo(db, turno.taller_id), _TEXTO_TURNO[evento].format(cuando=cuando(fecha))
        ]
        if turno.vehiculo is not None:
            lineas.append(f"🚗 {auto(turno.vehiculo)}")
        tareas.add_task(_mandar_turno, chat_id, "\n\n".join(lineas))
    except Exception:
        logger.exception("Falló el aviso de Telegram de un turno")


def borrar_vinculo_de_cliente(db: Session, cliente: Cliente) -> None:
    """Para borrar la ficha del cliente; el commit lo hace quien llama."""
    vinculo = _vinculo(db, cliente.id)
    if vinculo is not None:
        db.delete(vinculo)
