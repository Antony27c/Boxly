"""Validación y normalizado de las imágenes que sube el taller.

Las fotos de las órdenes se procesan con Pillow antes de guardarse: se
rechazan los archivos que no son imágenes reales, se re-encodean a JPEG o
PNG (sin EXIF ni GPS) y se acota el tamaño para no guardar originales
pesados ni con metadatos de ubicación.

Los archivos no se sirven como estáticos públicos: la API devuelve URLs
firmadas con vencimiento (``firmar_url``) y ``archivo_firmado`` las valida
antes de entregar el archivo. Solo quien puede ver la orden (personal del
taller o el cliente en el portal) recibe una URL válida.
"""

import hashlib
import hmac
import time
from io import BytesIO
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, status
from PIL import Image

from app.core.config import UPLOADS_DIR, get_settings

MAX_BYTES_IMAGEN = 5 * 1024 * 1024
MAX_LADO_PX = 4000
# Tope de píxeles de entrada, chequeado con el header antes de decodificar:
# 5 MB comprimidos pueden ser una "bomba" de ~90 Mpx (más de 300 MB en RAM
# por request). 40 Mpx cubre las fotos de celular a resolución completa.
MAX_PIXELES = 40_000_000

# Formatos aceptados de entrada; la salida siempre es JPEG o PNG.
_FORMATOS_ENTRADA = {"JPEG", "PNG", "WEBP"}


def _tiene_transparencia(imagen: Image.Image) -> bool:
    return imagen.mode in ("RGBA", "LA") or (
        imagen.mode == "P" and "transparency" in imagen.info
    )


def _validar_pixeles(imagen: Image.Image) -> None:
    ancho, alto = imagen.size
    if ancho * alto > MAX_PIXELES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                "La imagen tiene demasiada resolución: el máximo es "
                f"{MAX_PIXELES // 1_000_000} megapíxeles"
            ),
        )


def procesar(contenido: bytes, max_lado: int = MAX_LADO_PX) -> tuple[bytes, str]:
    """Valida y normaliza una imagen subida.

    Devuelve ``(bytes, extension)`` con la imagen re-encodeada: sin EXIF ni
    GPS, con el lado máximo acotado a ``max_lado`` y en JPEG (o PNG si
    tiene transparencia). Lanza HTTPException 413 si pesa más de 5 MB o
    tiene más de ``MAX_PIXELES``, o 400 si no se puede decodificar como
    imagen JPG, PNG o WEBP.
    """
    if len(contenido) > MAX_BYTES_IMAGEN:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="La imagen no puede pesar más de 5 MB",
        )
    try:
        # verify() solo revisa la estructura del archivo; hay que reabrirla
        # para trabajar con ella (verify deja la imagen inutilizable).
        with Image.open(BytesIO(contenido)) as imagen:
            # open() solo lee el header: el tamaño se conoce sin decodificar.
            _validar_pixeles(imagen)
            imagen.verify()
        with Image.open(BytesIO(contenido)) as imagen:
            if imagen.format not in _FORMATOS_ENTRADA:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Solo se permiten imágenes JPG, PNG o WEBP",
                )
            # Sin load() previo: thumbnail decodifica él mismo y, en JPEG,
            # usa draft() para decodificar ya reducido.
            imagen.thumbnail((max_lado, max_lado))
            salida = BytesIO()
            if _tiene_transparencia(imagen):
                if imagen.mode != "RGBA":
                    imagen = imagen.convert("RGBA")
                # Sin pasar exif= no se escribe ningún metadato.
                imagen.save(salida, format="PNG", optimize=True)
                return salida.getvalue(), ".png"
            imagen.convert("RGB").save(
                salida, format="JPEG", quality=85, optimize=True
            )
            return salida.getvalue(), ".jpg"
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo no es una imagen válida",
        ) from None


def guardar(contenido: bytes, destino: Path) -> None:
    """Escribe los bytes en ``destino`` creando las carpetas que falten."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(contenido)


# --- URLs firmadas -----------------------------------------------------------
# Formato: /uploads/s/{vence}/{firma}/{ruta}, con la ruta relativa a
# UPLOADS_DIR (ordenes/{orden_id}/{uuid}.jpg). La firma (HMAC-SHA256) cubre
# vencimiento y ruta. Las filas guardan la URL cruda (/uploads/{ruta}): las
# fotos subidas antes del esquema firmado se sirven igual.

PREFIJO_UPLOADS = "/uploads/"
PREFIJO_FIRMADO = "/uploads/s/"

_TIPOS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def _clave() -> bytes:
    # Derivada del secreto JWT, con separación de dominio: una firma de
    # imagen no sirve como nada más.
    secreto = get_settings().jwt_secret_key.encode()
    return hmac.new(secreto, b"boxly:imagenes-orden", hashlib.sha256).digest()


def _firma(vence: int, ruta: str) -> str:
    mensaje = f"{vence}:{ruta}".encode()
    return hmac.new(_clave(), mensaje, hashlib.sha256).hexdigest()[:32]


def firmar_url(url: str, ahora: Optional[float] = None) -> str:
    """URL firmada para una foto guardada como ``/uploads/{ruta}``.

    El vencimiento se redondea a la ventana de ``imagenes_url_ttl_segundos``:
    la URL vale entre uno y dos TTL y no cambia entre requests cercanos, así
    el navegador puede cachear la imagen. Otras URLs se devuelven tal cual.
    """
    if not url.startswith(PREFIJO_UPLOADS) or url.startswith(PREFIJO_FIRMADO):
        return url
    ruta = url.removeprefix(PREFIJO_UPLOADS)
    ttl = max(get_settings().imagenes_url_ttl_segundos, 1)
    vence = (int(ahora if ahora is not None else time.time()) // ttl + 2) * ttl
    return f"{PREFIJO_FIRMADO}{vence}/{_firma(vence, ruta)}/{ruta}"


def archivo_firmado(vence: str, firma: str, ruta: str) -> tuple[Path, str, int]:
    """Valida una URL firmada y devuelve ``(archivo, content_type, segundos)``.

    404 ante cualquier problema (firma inválida o vencida, ruta fuera de
    UPLOADS_DIR, extensión no permitida o archivo inexistente): no se
    distingue para no dar pistas sobre qué archivos existen.
    """
    no_encontrado = HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imagen no encontrada")
    # Tope de dígitos: int() de un número enorme falla (límite de Python) y
    # terminaba en un 500 en vez del 404.
    if not (vence.isascii() and vence.isdigit() and len(vence) <= 12):
        raise no_encontrado
    restante = int(vence) - int(time.time())
    if restante <= 0 or not hmac.compare_digest(firma.encode(), _firma(int(vence), ruta).encode()):
        raise no_encontrado
    base = UPLOADS_DIR.resolve()
    archivo = (base / ruta).resolve()
    tipo = _TIPOS.get(archivo.suffix.lower())
    if tipo is None or not archivo.is_relative_to(base) or not archivo.is_file():
        raise no_encontrado
    return archivo, tipo, restante
