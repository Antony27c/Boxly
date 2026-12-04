"""Rate limiting de la API con slowapi.

Activo por defecto; se desactiva con la variable de entorno RATE_LIMIT_ENABLED=false.

El limiter nace deshabilitado y lo enciende configurar_rate_limit() (que invoca
create_app en main.py): así la app real limita por defecto y los tests que no lo
activan explícitamente no comparten los contadores.

Contadores: con ``REDIS_URL`` se guardan en Redis y los comparten todos los
workers de gunicorn (el "5/minute" es 5 de verdad). Sin ``REDIS_URL`` quedan en
la memoria de cada worker: alcanza para desarrollo, pero en producción con N
workers cada límite rinde hasta N veces más.

Además del límite por IP, el login tiene uno por cuenta (``intentos_login``):
frena a quien prueba claves contra un mismo correo desde muchas IPs.
"""

import logging
import os

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from limits import parse
from limits.strategies import MovingWindowRateLimiter
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded

from app.core.ip import ip_cliente
from app.core.security import decode_access_token

logger = logging.getLogger(__name__)


def _rate_limit_habilitado() -> bool:
    return os.getenv("RATE_LIMIT_ENABLED", "true").strip().lower() != "false"


def _storage_uri() -> str:
    """Redis si está configurado (compartido entre workers); si no, memoria."""
    return os.getenv("REDIS_URL", "").strip() or "memory://"


def clave_por_ip(request: Request) -> str:
    """Clave del límite: la IP de la conexión (app.core.ip), nunca X-Forwarded-For."""
    return ip_cliente(request) or "sin-ip"


def clave_por_usuario(request: Request) -> str:
    """Clave del límite por persona: el usuario del JWT (para rutas autenticadas,
    donde la IP sola se esquiva cambiando de red). Sin token válido, cae a la IP."""
    autorizacion = request.headers.get("authorization", "").split()
    if len(autorizacion) == 2 and autorizacion[0].lower() == "bearer":
        try:
            return f"usuario:{decode_access_token(autorizacion[1])['sub']}"
        except (ValueError, KeyError):
            pass
    return clave_por_ip(request)


# Nace apagado: lo activa configurar_rate_limit() según la variable de entorno.
# Si Redis no responde, slowapi sigue contando en memoria en vez de cortar requests.
limiter = Limiter(
    key_func=clave_por_ip,
    enabled=False,
    storage_uri=_storage_uri(),
    in_memory_fallback_enabled=True,
)


class IntentosLogin:
    """Intentos fallidos de login por correo: después de ``MAXIMO`` fallas en la
    ventana la cuenta queda frenada hasta que la ventana corre (bloqueo
    temporal). Cuenta también correos que no existen, así la respuesta no
    delata cuáles están dados de alta. Un login correcto limpia el contador.

    Usa el mismo almacenamiento que el limiter (Redis o memoria): lo comparten
    los workers y ``limiter.reset()`` también lo limpia. Respeta ``limiter.enabled``."""

    MAXIMO = 5
    VENTANA_MINUTOS = 15

    def __init__(self) -> None:
        self._limite = parse(f"{self.MAXIMO}/{self.VENTANA_MINUTOS} minutes")
        self._contador = MovingWindowRateLimiter(limiter.limiter.storage)

    @staticmethod
    def _clave(email: str) -> str:
        return email.lower().strip()

    def _correr(self, operacion: str, email: str, por_defecto=None):
        """Si el almacenamiento falla (Redis caído) el login sigue andando:
        queda el límite por IP, que tiene su propio respaldo en memoria."""
        if not limiter.enabled:
            return por_defecto
        try:
            return getattr(self._contador, operacion)(self._limite, "login", self._clave(email))
        except Exception:
            logger.exception("Rate limit por cuenta sin almacenamiento: no se aplica")
            return por_defecto

    def bloqueado(self, email: str) -> bool:
        return not self._correr("test", email, por_defecto=True)

    def registrar_fallo(self, email: str) -> None:
        self._correr("hit", email)

    def limpiar(self, email: str) -> None:
        self._correr("clear", email)


intentos_login = IntentosLogin()


async def _handler_429(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": "Demasiados intentos. Probá de nuevo en un minuto."},
    )


def configurar_rate_limit(app: FastAPI) -> None:
    """Registra el limiter en la app y el handler de 429.

    Los límites por ruta se declaran con @limiter.limit(...) en los routers.
    """
    limiter.enabled = _rate_limit_habilitado()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _handler_429)
