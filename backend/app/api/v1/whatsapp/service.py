"""Mensajes que llegan por WhatsApp: a qué número le escribieron y qué contesta."""
import json
import logging
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.api.v1.whatsapp import demo
from app.core import whatsapp
from app.core.rate_limit import Intentos
from app.core.whatsapp import Mensaje, NumeroWhatsApp

logger = logging.getLogger(__name__)

# Meta reintenta durante días lo que no pudo entregar: contestar tarde confunde. La ventana
# es más corta que la de ``_ya_atendidos``, así un reintento viejo tampoco se contesta dos veces.
VIGENCIA = timedelta(minutes=10)

_ya_atendidos = Intentos("whatsapp_mensaje", 1)
# Cada respuesta puede costar: un mismo teléfono no puede hacer que el bot hable sin parar.
_por_persona = Intentos("whatsapp_persona", 30)

Respuesta = tuple[NumeroWhatsApp, str, Mensaje]


def _cambios(aviso: dict) -> Iterator[dict]:
    for entrada in aviso.get("entry") or []:
        for cambio in entrada.get("changes") or []:
            if cambio.get("field") == "messages":
                yield cambio["value"]


def _elegido(mensaje: dict) -> str:
    """El id del botón o de la fila de la lista que tocó."""
    interactivo = mensaje.get("interactive") or {}
    return str((interactivo.get(interactivo.get("type")) or {}).get("id") or "")


def _atender(db: Session, numero: NumeroWhatsApp, mensaje: dict) -> Respuesta | None:
    tipo, persona = mensaje["type"], str(mensaje["from"])
    if tipo in ("reaction", "system", "unsupported"):
        return None
    enviado = datetime.fromtimestamp(int(mensaje["timestamp"]), timezone.utc)
    if datetime.now(timezone.utc) - enviado > VIGENCIA:
        return None
    if not _ya_atendidos.permitir(str(mensaje["id"])) or not _por_persona.permitir(persona):
        return None
    texto = str((mensaje.get("text") or {}).get("body") or "")
    return numero, persona, demo.responder(db, texto, _elegido(mensaje))


def procesar(db: Session, cuerpo: bytes) -> list[Respuesta]:
    """Lo que hay que contestar a un aviso de Meta, ya verificado. Un mensaje que no se
    entiende se saltea: devolver un error haría que Meta lo mande de nuevo."""
    boxly = whatsapp.numero_boxly()
    respuestas: list[Respuesta] = []
    try:
        for valor in _cambios(json.loads(cuerpo)):
            for estado in valor.get("statuses") or []:
                for error in estado.get("errors") or []:
                    logger.error("WhatsApp no entregó un mensaje: código %s", error.get("code"))
            # Por ahora solo atiende el número de Boxly; acá se suma el de cada taller.
            if boxly is None or str(valor["metadata"]["phone_number_id"]) != boxly.id:
                continue
            for mensaje in valor.get("messages") or []:
                respuesta = _atender(db, boxly, mensaje)
                if respuesta is not None:
                    respuestas.append(respuesta)
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, OSError) as problema:
        logger.warning("Aviso de WhatsApp con un formato inesperado (%s)", type(problema).__name__)
    return respuestas
