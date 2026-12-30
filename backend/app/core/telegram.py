"""Envío de mensajes con el bot de Telegram de Boxly (un solo bot para todos los talleres)."""
import hashlib
import logging
import re
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.core.whatsapp import Mensaje

logger = logging.getLogger(__name__)

# La clave del bot va en la URL de cada llamada: httpx registra las URLs en INFO.
logging.getLogger("httpx").setLevel(logging.WARNING)

URL_API = "https://api.telegram.org"
MAX_TEXTO = 4096
TITULO = "🔧 "  # con esto empiezan los avisos de un taller


@dataclass
class ResultadoTelegram:
    resultado: str  # "enviado" | "fallido"
    error: str | None = None
    # El cliente bloqueó el bot o borró el chat: no tiene sentido insistir.
    chat_perdido: bool = False


def configurado() -> bool:
    settings = get_settings()
    return bool(settings.telegram_bot_token and settings.telegram_bot_username)


def secreto_webhook() -> str:
    """Lo que Telegram manda en cada aviso para probar que es él. Sale de la clave
    del bot: cambia con ella y no hay otra variable para cargar."""
    return hashlib.sha256(f"boxly-webhook:{get_settings().telegram_bot_token}".encode()).hexdigest()


def llamar(metodo: str, datos: dict | None = None, espera: float = 10) -> tuple[int, dict]:
    """Llama a la API del bot. Los errores de red salen sin la URL, que lleva la clave."""
    url = f"{URL_API}/bot{get_settings().telegram_bot_token}/{metodo}"
    try:
        respuesta = httpx.post(url, json=datos or {}, timeout=espera)
        return respuesta.status_code, respuesta.json()
    except (httpx.HTTPError, ValueError) as problema:
        raise ConnectionError(f"Telegram no respondió bien ({type(problema).__name__})") from None


def _negrita(texto: str) -> list[dict]:
    """El nombre del taller en negrita. Va por posición y no con marcas en el texto: así
    los datos del taller no pueden romper el formato. Telegram cuenta en UTF-16."""
    if not texto.startswith(TITULO):
        return []
    primera = texto.split("\n", 1)[0]
    return [{"type": "bold", "offset": 0, "length": _largo(primera)}]


def _largo(texto: str) -> int:
    return len(texto.encode("utf-16-le")) // 2


def _sin_marcas(texto: str) -> tuple[str, list[dict]]:
    """Pasa el *negrita* y el _cursiva_ de WhatsApp al formato por posición de Telegram."""
    limpio, formato, desde = "", [], 0
    for marca in re.finditer(r"(?<!\w)([*_])(\S(?:[^\n]*?\S)?)\1(?!\w)", texto):
        limpio += texto[desde : marca.start()]
        tipo = "bold" if marca[1] == "*" else "italic"
        formato.append({"type": tipo, "offset": _largo(limpio), "length": _largo(marca[2])})
        limpio += marca[2]
        desde = marca.end()
    return limpio + texto[desde:], formato


def enviar(chat_id: int, texto: str) -> ResultadoTelegram:
    """Manda texto plano, con el nombre del taller en negrita. Nunca lanza."""
    return _mandar(
        "sendMessage",
        {
            "chat_id": chat_id,
            "text": texto[:MAX_TEXTO],
            "entities": _negrita(texto),
            "link_preview_options": {"is_disabled": True},
        },
    )


def enviar_mensaje(chat_id: int, mensaje: Mensaje) -> ResultadoTelegram:
    """Un mensaje con opciones: salen como teclado y tocar una escribe su título. Nunca lanza."""
    texto, formato = _sin_marcas(mensaje.texto)
    titulos = [{"text": opcion.titulo} for opcion in mensaje.opciones]
    teclado = {
        "keyboard": [titulos[i : i + 2] for i in range(0, len(titulos), 2)],
        "resize_keyboard": True,
    }
    datos = {"chat_id": chat_id, "reply_markup": teclado if titulos else {"remove_keyboard": True}}
    if mensaje.imagen:
        return _mandar("sendPhoto", {
            **datos, "photo": mensaje.imagen, "caption": texto, "caption_entities": formato,
        })
    return _mandar("sendMessage", {
        **datos, "text": texto, "entities": formato, "link_preview_options": {"is_disabled": True},
    })


def _mandar(metodo: str, datos: dict) -> ResultadoTelegram:
    try:
        estado, cuerpo = llamar(metodo, datos)
    except ConnectionError as problema:
        logger.error("Aviso de Telegram sin enviar: %s", problema)
        return ResultadoTelegram("fallido", str(problema))
    if estado == 200 and cuerpo.get("ok"):
        return ResultadoTelegram("enviado")
    detalle = str(cuerpo.get("description") or f"HTTP {estado}")[:300]
    logger.error("Telegram rechazó un aviso: %s", detalle)
    return ResultadoTelegram(
        "fallido", detalle, chat_perdido=estado == 403 or "chat not found" in detalle.lower()
    )
