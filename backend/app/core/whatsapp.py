"""Envío y recepción de mensajes con la API de WhatsApp de Meta (Cloud API)."""
import hashlib
import hmac
import logging
from dataclasses import dataclass, field

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

URL_API = "https://graph.facebook.com/v25.0"
MAX_TEXTO = 1024  # el de los mensajes con opciones, que es el más corto
MAX_BOTONES = 3
FUERA_DE_LISTA = 131030  # número de prueba: el destinatario no está autorizado en Meta


@dataclass(frozen=True)
class NumeroWhatsApp:
    """El número que atiende. Cada uno tiene su identificador y su clave de Meta."""

    id: str
    token: str = field(repr=False)


@dataclass(frozen=True)
class Opcion:
    id: str
    titulo: str  # hasta 20 caracteres
    detalle: str = ""  # hasta 72; solo se ve en las listas


@dataclass(frozen=True)
class Mensaje:
    """Hasta tres opciones salen como botones; con más, como lista desplegable.

    ``imagen`` es una dirección pública (JPG o PNG). WhatsApp solo la acepta con botones."""

    texto: str
    opciones: tuple[Opcion, ...] = ()
    imagen: str = ""


@dataclass(frozen=True)
class ResultadoWhatsApp:
    resultado: str  # "enviado" | "fallido"
    error: str | None = None


def numero_boxly() -> NumeroWhatsApp | None:
    """El número propio de Boxly, o None si falta algún dato de la conexión."""
    s = get_settings()
    if not all(
        (s.whatsapp_token, s.whatsapp_numero_id, s.whatsapp_app_secret, s.whatsapp_verificacion)
    ):
        return None
    return NumeroWhatsApp(s.whatsapp_numero_id, s.whatsapp_token)


def firma_valida(cuerpo: bytes, firma: str | None) -> bool:
    """Meta firma cada aviso con la clave secreta de la app (X-Hub-Signature-256)."""
    secreto = get_settings().whatsapp_app_secret
    if not secreto:
        return False
    esperada = "sha256=" + hmac.new(secreto.encode(), cuerpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada.encode(), (firma or "").encode())


def _contenido(mensaje: Mensaje) -> dict:
    texto = mensaje.texto[:MAX_TEXTO]
    if not mensaje.opciones:
        return {"type": "text", "text": {"body": texto, "preview_url": False}}
    if len(mensaje.opciones) <= MAX_BOTONES:
        tipo = "button"
        accion = {
            "buttons": [
                {"type": "reply", "reply": {"id": o.id, "title": o.titulo}}
                for o in mensaje.opciones
            ]
        }
    else:
        tipo = "list"
        filas = [
            {"id": o.id, "title": o.titulo, **({"description": o.detalle} if o.detalle else {})}
            for o in mensaje.opciones
        ]
        accion = {"button": "Ver opciones", "sections": [{"rows": filas}]}
    interactivo = {"type": tipo, "body": {"text": texto}, "action": accion}
    if mensaje.imagen and tipo == "button":
        interactivo["header"] = {"type": "image", "image": {"link": mensaje.imagen}}
    return {"type": "interactive", "interactive": interactivo}


def _llamar(numero: NumeroWhatsApp, destino: str, mensaje: Mensaje) -> tuple[int, dict]:
    respuesta = httpx.post(
        f"{URL_API}/{numero.id}/messages",
        headers={"Authorization": f"Bearer {numero.token}"},
        json={
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": destino,
            **_contenido(mensaje),
        },
        timeout=10,
    )
    cuerpo = respuesta.json()
    error = cuerpo.get("error") if isinstance(cuerpo, dict) else None
    return respuesta.status_code, error if isinstance(error, dict) else {}


def enviar(numero: NumeroWhatsApp, destino: str, mensaje: Mensaje) -> ResultadoWhatsApp:
    """Manda un mensaje. Nunca lanza, ni deja teléfonos o claves en el log."""
    try:
        estado, error = _llamar(numero, destino, mensaje)
        # Los celulares argentinos escriben como 549…, pero la lista de autorizados del
        # número de prueba de Meta los guarda sin el 9.
        if error.get("code") == FUERA_DE_LISTA and destino.startswith("549"):
            estado, error = _llamar(numero, "54" + destino[3:], mensaje)
    except (httpx.HTTPError, ValueError) as problema:
        detalle = f"WhatsApp no respondió bien ({type(problema).__name__})"
        logger.error("Mensaje de WhatsApp sin enviar: %s", detalle)
        return ResultadoWhatsApp("fallido", detalle)
    if estado == 200 and not error:
        return ResultadoWhatsApp("enviado")
    detalle = f"código {error.get('code', '?')} (HTTP {estado})"
    logger.error("WhatsApp rechazó un mensaje: %s", detalle)
    return ResultadoWhatsApp("fallido", detalle)
