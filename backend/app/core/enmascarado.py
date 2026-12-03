"""Enmascarado de datos personales en modo soporte (tarea P2).

Middleware ASGI puro: cuando la request entró en modo soporte (el header
``X-Taller-Soporte`` con acceso vigente, marcado por app.core.dependencies en
``scope["state"]["soporte"]``) y la respuesta es JSON, reescribe el body
enmascarando ``dni``, ``telefono``, ``email``, ``direccion``, ``cuit`` y los
demás campos de ``_CAMPOS`` en cualquier nivel del documento. El formato es
``"****5678"`` (últimos 4 visibles; con menos de 5 caracteres, ``"****"``).

Cualquier otra respuesta con cuerpo (ZIP del respaldo, CSV de auditoría o lo
que se agregue mañana) no se puede enmascarar campo por campo, así que en
modo soporte se reemplaza por un 403 JSON: soporte nunca descarga datos en
claro, sin depender de que cada endpoint nuevo se acuerde de bloquearlo.
``GET /auth/me`` no se toca. Si un body JSON no se puede interpretar, tampoco
se entrega (mismo 403).

Las fotos de las órdenes siguen la misma regla que las descargas: en modo
soporte toda URL de un archivo subido (``/uploads/...``, firmada o no) sale en
``null``. La URL firmada no lleva identidad ni pasa por la auditoría (está
fuera de /api/v1), así que entregarla sería dar el archivo en claro.
"""
import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Campos con datos personales de clientes o del personal del taller.
# destinatario: email del cliente en las notificaciones de la orden;
# usuario_email e ip: filas de auditoría; admin_email: alta de talleres.
_CAMPOS = frozenset({
    "dni", "telefono", "email", "direccion", "cuit",
    "destinatario", "usuario_email", "admin_email", "ip",
})
# URLs de archivos subidos (fotos de órdenes): en soporte salen en null.
_PREFIJO_ARCHIVOS = "/uploads/"
# Respuestas sin cuerpo: no hay datos que filtrar.
_ESTADOS_SIN_CUERPO = frozenset({204, 304})
SOPORTE_SIN_DESCARGAS = "soporte_sin_descargas"
# Marca en scope["state"] de la descarga cambiada por el 403: la auditoría
# (más externa) la registra como lectura de soporte bloqueada.
DESCARGA_BLOQUEADA = "soporte_descarga_bloqueada"
_PREFIJOS_HEADERS_CORS = (b"access-control-", b"vary")
_RECHAZO = json.dumps(
    {
        "detail": "En modo soporte no se pueden descargar archivos con datos del taller",
        "codigo": SOPORTE_SIN_DESCARGAS,
    },
    ensure_ascii=False,
).encode("utf-8")
# La identidad del propio superadmin no se enmascara (contrato P2).
_RUTA_ME = "/api/v1/auth/me"


def _tiene_header_soporte(scope: Scope) -> bool:
    return any(
        nombre == b"x-taller-soporte" for nombre, _ in scope.get("headers", [])
    )


def _modo_soporte(scope: Scope) -> bool:
    estado = scope.get("state")
    return isinstance(estado, dict) and bool(estado.get("soporte"))


def _es_json(mensaje_inicio: Message) -> bool:
    for nombre, valor in mensaje_inicio.get("headers", []):
        if nombre == b"content-type":
            tipo = valor.decode("latin-1").split(";")[0].strip().lower()
            return tipo == "application/json" or tipo.endswith("+json")
    return False


def _enmascarar_texto(valor: str) -> str:
    return "****" if len(valor) < 5 else "****" + valor[-4:]


def _enmascarar(nodo):
    """Recorre dicts y listas; enmascara los campos sensibles en cualquier nivel
    y deja en null las URLs de archivos subidos."""
    if isinstance(nodo, str) and nodo.startswith(_PREFIJO_ARCHIVOS):
        return None
    if isinstance(nodo, dict):
        resultado = {}
        for clave, valor in nodo.items():
            if (
                isinstance(clave, str)
                and clave.lower() in _CAMPOS
                and isinstance(valor, str)
            ):
                resultado[clave] = _enmascarar_texto(valor)
            else:
                resultado[clave] = _enmascarar(valor)
        return resultado
    if isinstance(nodo, list):
        return [_enmascarar(item) for item in nodo]
    return nodo


class EnmascaradoSoporteMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or not _tiene_header_soporte(scope)
            or scope.get("path") == _RUTA_ME
        ):
            await self.app(scope, receive, send)
            return

        # El response.start define si la request es de soporte de verdad. En
        # ese caso los bodies se acumulan (para enmascararlos si son JSON o
        # descartarlos si no) y la respuesta se arma al final; si no, pasan
        # directo.
        inicio: Message | None = None
        interceptar = False
        cuerpo = bytearray()

        async def send_envuelto(mensaje: Message) -> None:
            nonlocal inicio, interceptar
            tipo = mensaje["type"]
            if tipo == "http.response.start":
                inicio = mensaje
                interceptar = _modo_soporte(scope) and (
                    mensaje.get("status") not in _ESTADOS_SIN_CUERPO
                )
                if not interceptar:
                    await send(mensaje)
                return
            if tipo == "http.response.body" and interceptar:
                cuerpo.extend(mensaje.get("body", b""))
                return
            await send(mensaje)

        await self.app(scope, receive, send_envuelto)

        if not interceptar or inicio is None:
            return

        payload = None
        if _es_json(inicio):
            try:
                datos = json.loads(bytes(cuerpo))
                payload = json.dumps(
                    _enmascarar(datos), ensure_ascii=False
                ).encode("utf-8")
            except Exception:
                payload = None
        if payload is None:
            # No es JSON (o no se pudo leer): no hay forma de enmascararlo.
            # Se conservan solo los headers de CORS para que el frontend
            # pueda leer el error.
            inicio = {
                "type": "http.response.start",
                "status": 403,
                "headers": [
                    (nombre, valor)
                    for nombre, valor in inicio.get("headers", [])
                    if nombre.lower().startswith(_PREFIJOS_HEADERS_CORS)
                ] + [(b"content-type", b"application/json")],
            }
            payload = _RECHAZO
            scope["state"][DESCARGA_BLOQUEADA] = True

        headers = [
            (nombre, valor)
            for nombre, valor in inicio.get("headers", [])
            if nombre.lower() != b"content-length"
        ]
        headers.append((b"content-length", str(len(payload)).encode("latin-1")))
        nuevo_inicio = {**inicio, "headers": headers}
        await send(nuevo_inicio)
        await send({"type": "http.response.body", "body": payload, "more_body": False})
