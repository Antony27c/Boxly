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


class Intentos:
    """Intentos fallidos con una clave cualquiera: después de ``maximo`` fallas
    en la ventana la clave queda frenada hasta que la ventana corre.

    Usa el mismo almacenamiento que el limiter (Redis o memoria): lo comparten
    los workers y ``limiter.reset()`` también lo limpia. Respeta ``limiter.enabled``."""

    VENTANA_MINUTOS = 15

    def __init__(self, espacio: str, maximo: int) -> None:
        self.espacio = espacio
        self.maximo = maximo
        self._limite = parse(f"{maximo}/{self.VENTANA_MINUTOS} minutes")
        self._contador = MovingWindowRateLimiter(limiter.limiter.storage)

    def _correr(self, operacion: str, clave: str, por_defecto=None):
        """Si el almacenamiento falla (Redis caído) el request sigue andando:
        queda el límite por IP, que tiene su propio respaldo en memoria."""
        if not limiter.enabled:
            return por_defecto
        try:
            return getattr(self._contador, operacion)(self._limite, self.espacio, clave)
        except Exception:
            logger.exception("Rate limit por cuenta sin almacenamiento: no se aplica")
            return por_defecto

    def bloqueado(self, clave: str) -> bool:
        return not self._correr("test", clave, por_defecto=True)

    def registrar_fallo(self, clave: str) -> None:
        self._correr("hit", clave)

    def permitir(self, clave: str) -> bool:
        """Suma uno y dice si todavía entra en el tope (en un solo paso, sin carreras)."""
        return self._correr("hit", clave, por_defecto=True)

    def limpiar(self, clave: str) -> None:
        self._correr("clear", clave)


class IntentosLogin:
    """Intentos fallidos de login. Se cuentan por (correo, IP): ``MAXIMO`` fallas
    desde una IP frenan ese correo solo desde esa IP, así nadie puede trabar la
    cuenta de otro con cinco claves malas. Contra la fuerza bruta repartida en
    muchas IPs queda un tope por correo más alto (``MAXIMO_POR_CUENTA``).

    Tradeoff: quien tenga más de ``MAXIMO_POR_CUENTA`` IPs todavía puede trabar
    una cuenta durante la ventana; es mucho más caro que antes y no deja
    adivinar la clave. Cuenta también correos que no existen, así la respuesta
    no delata cuáles están dados de alta. Un login correcto limpia ambos contadores."""

    MAXIMO = 5
    MAXIMO_POR_CUENTA = 20
    VENTANA_MINUTOS = Intentos.VENTANA_MINUTOS

    def __init__(self) -> None:
        self._por_ip = Intentos("login", self.MAXIMO)
        self._por_cuenta = Intentos("login_cuenta", self.MAXIMO_POR_CUENTA)

    @staticmethod
    def _correo(email: str) -> str:
        return email.lower().strip()

    def _claves(self, email: str, ip: str | None) -> tuple[str, str]:
        correo = self._correo(email)
        return f"{correo}|{ip or 'sin-ip'}", correo

    def bloqueado(self, email: str, ip: str | None) -> bool:
        por_ip, por_cuenta = self._claves(email, ip)
        return self._por_ip.bloqueado(por_ip) or self._por_cuenta.bloqueado(por_cuenta)

    def registrar_fallo(self, email: str, ip: str | None) -> None:
        por_ip, por_cuenta = self._claves(email, ip)
        self._por_ip.registrar_fallo(por_ip)
        self._por_cuenta.registrar_fallo(por_cuenta)

    def limpiar(self, email: str, ip: str | None) -> None:
        por_ip, por_cuenta = self._claves(email, ip)
        self._por_ip.limpiar(por_ip)
        self._por_cuenta.limpiar(por_cuenta)


intentos_login = IntentosLogin()
# Contra la fuerza bruta de la clave actual con un token robado: por usuario, no por IP.
intentos_cambio_password = Intentos("cambio_password", 5)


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
