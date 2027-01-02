import logging
from dataclasses import dataclass
from datetime import datetime
from html import escape

import httpx
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType

from app.core import correo_estilo as estilo
from app.core.config import get_settings
from app.core.marca import Marca
from app.core.suscripcion import ZONA_ARGENTINA
from app.schemas.orden import ESTADOS_ORDEN

logger = logging.getLogger(__name__)

_fastmail: FastMail | None = None


@dataclass
class ResultadoEnvio:
    resultado: str  # "enviado" | "fallido" | "omitido"
    asunto: str
    error: str | None = None


def _remitente() -> str:
    settings = get_settings()
    return settings.smtp_from_email or settings.smtp_user


def _get_fastmail() -> FastMail:
    global _fastmail
    if _fastmail is None:
        settings = get_settings()
        _fastmail = FastMail(
            ConnectionConfig(
                MAIL_FROM=_remitente(),
                MAIL_USERNAME=settings.smtp_user,
                MAIL_PASSWORD=settings.smtp_password,
                MAIL_FROM_NAME=settings.smtp_from_name,
                MAIL_PORT=settings.smtp_port,
                MAIL_SERVER=settings.smtp_host,
                MAIL_STARTTLS=settings.smtp_tls,
                MAIL_SSL_TLS=False,
                USE_CREDENTIALS=True,
                VALIDATE_CERTS=True,
                TIMEOUT=15,  # puerto bloqueado: que falle rápido en vez de colgar 60 s
            )
        )
    return _fastmail


def pesos(valor) -> str:
    """Monto en pesos con el formato argentino: $ 15.000,00."""
    return "$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _fuerte(texto: str) -> str:
    return f"<strong>{escape(texto)}</strong>"


def _avance(estado_codigo: str) -> str:
    if estado_codigo == "cancelado":
        return estilo.resultado("Esta orden fue cancelada.", bien=False)
    etapas = [codigo for codigo in ESTADOS_ORDEN if codigo != "cancelado"]
    if estado_codigo not in etapas:
        return ""
    return estilo.avance(
        etapas.index(estado_codigo) + 1, len(etapas), ESTADOS_ORDEN[estado_codigo][0]
    )


def _como_pagar(enlace: str) -> str:
    """Online por Mercado Pago si el taller cobra online (hay enlace); si no, en el local."""
    if not enlace:
        return estilo.parrafo(
            "Lo abonás en el taller cuando retires tu vehículo: "
            "efectivo, tarjeta, transferencia u otro medio."
        )
    return (
        estilo.parrafo("Podés pagar online con Mercado Pago desde tu cuenta de Boxly.")
        + estilo.boton("Pagar mi orden", enlace)
        + estilo.nota("También podés abonarlo en el taller cuando retires tu vehículo.")
    )


def _bloque_pago(estado_codigo: str, monto: str | None, pagada: bool, enlace: str) -> str:
    """Cómo pagar, solo con la orden lista o entregada."""
    if estado_codigo not in ("listo", "entregado"):
        return ""
    if pagada:
        return estilo.resultado("✔ Esta orden ya está paga. ¡Gracias!", bien=True)
    if not monto:
        return estilo.caja("Cómo pagar", estilo.parrafo(
            "El taller todavía está definiendo el monto a pagar. "
            "Te avisamos por este medio apenas esté listo."
        ))
    return estilo.caja("Total a pagar", estilo.monto(monto) + _como_pagar(enlace))


def _proveedor() -> str:
    """Resend o Brevo (HTTPS) si hay clave; si no, SMTP."""
    settings = get_settings()
    if settings.resend_api_key:
        return "resend"
    if settings.brevo_api_key:
        return "brevo"
    return "smtp"


async def _post_json(url: str, headers: dict, payload: dict) -> tuple[int, str]:
    async with httpx.AsyncClient(timeout=15) as cliente:
        respuesta = await cliente.post(url, headers=headers, json=payload)
    return respuesta.status_code, respuesta.text


async def _enviar_http(
    proveedor: str, email: str, asunto: str, html: str, nombre: str | None = None
) -> None:
    settings = get_settings()
    nombre = nombre or settings.smtp_from_name
    if proveedor == "resend":
        url = "https://api.resend.com/emails"
        headers = {"Authorization": f"Bearer {settings.resend_api_key}"}
        remitente = _remitente() or "onboarding@resend.dev"
        payload = {"from": f"{nombre} <{remitente}>", "to": [email], "subject": asunto, "html": html}
    else:
        url = "https://api.brevo.com/v3/smtp/email"
        headers = {"api-key": settings.brevo_api_key}
        payload = {
            "sender": {"name": nombre, "email": _remitente()},
            "to": [{"email": email}],
            "subject": asunto,
            "htmlContent": html,
        }
    estado, cuerpo = await _post_json(url, headers, payload)
    if estado >= 300:
        raise RuntimeError(f"{proveedor} respondió {estado}: {cuerpo[:300]}")


def _nombre_remitente(marca: Marca) -> str:
    """Va en un encabezado: sin los caracteres que lo romperían."""
    return " ".join("".join(c for c in marca.nombre if c not in '<>",;:@\\()[]').split())


async def _enviar(
    email: str, asunto: str, html: str, orden_codigo: str, marca: Marca | None = None
) -> ResultadoEnvio:
    """Manda el correo. Nunca lanza: devuelve cómo salió."""
    settings = get_settings()
    proveedor = _proveedor()
    if proveedor == "smtp":
        configurado = bool(settings.smtp_user and settings.smtp_password and _remitente())
    else:
        configurado = bool(_remitente()) or proveedor == "resend"
    if not configurado:
        logger.warning("Correo sin configurar: no se envía el aviso de la orden %s", orden_codigo)
        return ResultadoEnvio("omitido", asunto, "El servidor de correo no está configurado")
    try:
        if proveedor == "smtp":
            message = MessageSchema(subject=asunto, recipients=[email], body=html, subtype=MessageType.html)
            await _get_fastmail().send_message(message)
        else:
            extra = {"nombre": _nombre_remitente(marca)} if marca else {}
            await _enviar_http(proveedor, email, asunto, html, **extra)
    except Exception as problema:
        logger.exception("No se pudo enviar el aviso de la orden %s a %s", orden_codigo, email)
        return ResultadoEnvio("fallido", asunto, f"{type(problema).__name__}: {problema}"[:500])
    return ResultadoEnvio("enviado", asunto)


def _extra(marca: Marca | None) -> dict:
    return {"marca": marca} if marca else {}


def _fecha() -> str:
    return datetime.now(ZONA_ARGENTINA).strftime("%d/%m/%Y %H:%M")


async def enviar_notificacion_cambio_estado(
    email: str,
    cliente_nombre: str,
    vehiculo_patente: str,
    vehiculo_marca: str,
    vehiculo_modelo: str,
    orden_codigo: str,
    estado_nombre: str,
    comentario: str,
    estado_codigo: str = "",
    monto: str | None = None,
    pagada: bool = False,
    enlace_pago: str = "",
    marca: Marca | None = None,
) -> ResultadoEnvio:
    """Aviso al cliente de que cambió el estado de su orden.

    `monto` es el cobro emitido (None si todavía no hay); `enlace_pago` lleva a
    la orden en el portal y va vacío si el taller no cobra online.
    """
    auto = f"{vehiculo_marca} {vehiculo_modelo}"
    html = estilo.pagina(
        f"Tu {auto}: {estado_nombre}",
        estilo.parrafo(f"Hola {_fuerte(cliente_nombre)}, hay novedades de tu vehículo.")
        + _avance(estado_codigo)
        + (estilo.cita(comentario) if comentario else "")
        + _bloque_pago(estado_codigo, monto, pagada, enlace_pago)
        + estilo.ficha([
            ("Vehículo", escape(f"{auto} ({vehiculo_patente})")),
            ("Orden", escape(orden_codigo)),
            ("Estado", escape(estado_nombre)),
        ])
        + estilo.nota("¿Tenés alguna consulta? Comunicate con tu taller."),
        _fecha(), marca, comentario,
    )
    asunto = " ".join(f"Tu {auto}: {estado_nombre} (orden {orden_codigo})".split())
    return await _enviar(email, asunto, html, orden_codigo, **_extra(marca))


async def enviar_notificacion_cobro(
    email: str,
    cliente_nombre: str,
    vehiculo_patente: str,
    vehiculo_marca: str,
    vehiculo_modelo: str,
    orden_codigo: str,
    estado_nombre: str,
    monto: str,
    enlace_pago: str = "",
    marca: Marca | None = None,
) -> ResultadoEnvio:
    """Aviso al cliente de que se emitió (aprobó) el cobro de su orden, con cómo pagarlo."""
    auto = f"{vehiculo_marca} {vehiculo_modelo}"
    html = estilo.pagina(
        "Ya está el total de tu orden",
        estilo.parrafo(
            f"Hola {_fuerte(cliente_nombre)}, el taller definió cuánto tenés que pagar "
            f"por tu {_fuerte(auto)}."
        )
        + estilo.caja("Total a pagar", estilo.monto(monto) + _como_pagar(enlace_pago))
        + estilo.ficha([
            ("Vehículo", escape(f"{auto} ({vehiculo_patente})")),
            ("Orden", escape(orden_codigo)),
            ("Estado", escape(estado_nombre)),
        ])
        + estilo.nota("¿Tenés alguna consulta? Comunicate con tu taller."),
        _fecha(), marca, f"Total a pagar: {monto}",
    )
    asunto = " ".join(f"Total a pagar por tu {auto} (orden {orden_codigo})".split())
    return await _enviar(email, asunto, html, orden_codigo, **_extra(marca))


async def enviar_presupuesto(
    email: str, cliente_nombre: str, vehiculo_patente: str, vehiculo_marca: str, vehiculo_modelo: str,
    orden_codigo: str, trabajos: list[tuple[str, str]], total: str, enlace: str,
    recordatorio: bool = False, marca: Marca | None = None,
) -> ResultadoEnvio:
    """El presupuesto para que lo responda en su portal. ``trabajos``: (descripción, monto)."""
    auto = f"{vehiculo_marca} {vehiculo_modelo}"
    if recordatorio:
        titulo = "Tu presupuesto espera respuesta"
        intro = f"el taller todavía no sabe si querés seguir con los trabajos de tu {_fuerte(auto)}."
    else:
        titulo = "Tu presupuesto está listo"
        intro = f"el taller revisó tu {_fuerte(auto)} y te pasa lo que encontró."
    html = estilo.pagina(
        titulo,
        estilo.parrafo(
            f"Hola {_fuerte(cliente_nombre)}, {intro} Miralo y respondé si lo aceptás o si tenés "
            "una duda."
        )
        + estilo.caja("Total del presupuesto", estilo.monto(total) + estilo.boton("Ver y responder", enlace))
        + estilo.ficha([(nombre, escape(monto)) for nombre, monto in trabajos])
        + estilo.nota(
            f"Vehículo {escape(vehiculo_patente)}, orden {escape(orden_codigo)}. "
            "Si preferís responder por teléfono, comunicate con tu taller."
        ),
        _fecha(), marca, f"Total: {total}",
    )
    asunto = " ".join(f"Presupuesto de tu {auto} (orden {orden_codigo})".split())
    return await _enviar(email, asunto, html, orden_codigo, **_extra(marca))


async def enviar_invitacion_portal(
    email: str, cliente_nombre: str, enlace: str, marca: Marca | None = None
) -> ResultadoEnvio:
    """Invitación para que el cliente confirme sus datos y cree su contraseña."""
    from app.core.security import INVITACION_HORAS

    html = estilo.pagina(
        "Activá tu cuenta",
        estilo.parrafo(f"Hola {_fuerte(cliente_nombre)}, tu taller te dio de alta en Boxly.")
        + estilo.parrafo(
            "Desde tu cuenta vas a poder seguir el estado de tus vehículos, ver tus órdenes "
            "y pagar online si tu taller lo ofrece."
        )
        + estilo.boton("Activar mi cuenta", enlace, repetir=True)
        + estilo.nota(f"El enlace vale {INVITACION_HORAS} horas. Si no esperabas este correo, ignoralo."),
        _fecha(), marca, "Elegí tu contraseña y seguí tu auto desde el celular.",
    )
    return await _enviar(email, "Activá tu cuenta de Boxly", html, "invitación", **_extra(marca))


async def enviar_password_temporal(
    email: str, nombre: str, password: str, *, taller_nuevo: str | None = None
) -> ResultadoEnvio:
    """Contraseña temporal (restablecimiento o, con ``taller_nuevo``, alta del
    primer administrador de un taller): solo la ve el dueño del correo y la
    tiene que cambiar en el primer ingreso."""
    if taller_nuevo is None:
        titulo, asunto = "Restablecimos tu contraseña", "Tu contraseña temporal de Boxly"
        motivo = "Soporte de Boxly restableció la contraseña de tu cuenta y cerró tus sesiones abiertas."
    else:
        titulo, asunto = "Te damos la bienvenida a Boxly", "Tu cuenta de Boxly está lista"
        motivo = (
            f"Dimos de alta <strong>{escape(taller_nuevo)}</strong> en Boxly "
            "y vos sos su administrador."
        )
    entrar = f"{get_settings().frontend_url.rstrip('/')}/login"
    html = estilo.pagina(
        titulo,
        estilo.parrafo(f"Hola {_fuerte(nombre)}. {motivo}")
        + estilo.parrafo("Tu contraseña temporal es:")
        + estilo.clave(password)
        + estilo.parrafo(
            f"Entrá con tu correo ({escape(email)}) y esa contraseña. Boxly te va a pedir que "
            "elijas una nueva, y la temporal deja de servir."
        )
        + estilo.boton("Entrar a Boxly", entrar)
        + estilo.nota("Si no esperabas este correo, avisale a Boxly o al administrador de tu taller."),
        _fecha(),
    )
    return await _enviar(email, asunto, html, "alta de taller" if taller_nuevo else "restablecimiento")


async def _enviar_aviso_cuenta(
    email: str, nombre: str, asunto: str, titulo: str, cuerpo: str, motivo: str,
    marca: Marca | None = None,
) -> ResultadoEnvio:
    """Correo suelto con saludo. ``cuerpo`` es HTML ya escapado por quien llama."""
    saludo = f"Hola {_fuerte(nombre)}," if nombre else "Hola,"
    html = estilo.pagina(titulo, estilo.parrafo(saludo) + cuerpo, _fecha(), marca)
    return await _enviar(email, asunto, html, motivo, **_extra(marca))


async def enviar_confirmacion_cambio_email(
    email_nuevo: str, nombre: str, enlace: str, minutos: int
) -> ResultadoEnvio:
    """Al correo NUEVO: el enlace de un solo uso para confirmar que es suyo."""
    cuerpo = (
        estilo.parrafo(
            "Pediste usar este correo para entrar a tu cuenta de Boxly. "
            "Confirmalo para completar el cambio:"
        )
        + estilo.boton("Confirmar mi correo", enlace, repetir=True)
        + estilo.nota(
            f"El enlace vale {minutos} minutos y se usa una sola vez. Al confirmarlo se cierran "
            "tus sesiones abiertas y vas a entrar con este correo. Si no lo pediste, ignoralo: "
            "no se cambia nada."
        )
    )
    return await _enviar_aviso_cuenta(
        email_nuevo, nombre, "Confirmá tu correo nuevo de Boxly", "Confirmá tu correo nuevo",
        cuerpo, "confirmación de correo",
    )


async def enviar_aviso_cambio_email(email_viejo: str, nombre: str, email_nuevo: str) -> ResultadoEnvio:
    """Al correo VIEJO: se pidió cambiarlo, por si no fue la persona."""
    cuerpo = estilo.parrafo(
        f"Alguien pidió cambiar el correo de tu cuenta de Boxly a {_fuerte(email_nuevo)}. "
        "El cambio recién vale cuando se confirme desde ese correo; hasta entonces seguís "
        "entrando con este."
    ) + estilo.parrafo(
        "Si fuiste vos, no tenés que hacer nada acá. Si no fuiste, cambiá tu contraseña "
        "ahora y avisale a tu administrador."
    )
    return await _enviar_aviso_cuenta(
        email_viejo, nombre, "Pidieron cambiar el correo de tu cuenta de Boxly",
        "Pidieron cambiar tu correo", cuerpo, "aviso de cambio de correo",
    )


async def enviar_aviso_email_en_uso(email: str) -> ResultadoEnvio:
    """Al correo pedido cuando ya tiene cuenta: así quien lo pidió no se entera de
    qué correos existen (la respuesta de la API es la misma) y el dueño sí."""
    cuerpo = estilo.parrafo(
        "Alguien intentó usar este correo para otra cuenta de Boxly, pero ya tiene una. "
        "No se cambió nada."
    ) + estilo.parrafo(
        "Si fuiste vos, seguí entrando con tu cuenta de siempre. Si no, ignorá este correo."
    )
    return await _enviar_aviso_cuenta(
        email, "", "Intentaron usar tu correo en Boxly", "Intento de uso de tu correo",
        cuerpo, "aviso de correo en uso",
    )


async def enviar_aviso_solicitud(
    nombre: str, taller: str, email: str, telefono: str | None, ciudad: str | None, mensaje: str | None
) -> ResultadoEnvio:
    """A quien atiende las ventas: alguien pidió una demo o un plan desde la landing."""
    settings = get_settings()
    panel = f"{settings.frontend_url.rstrip('/')}/plataforma/solicitudes"
    correo = escape(email)
    cuerpo = (
        estilo.parrafo("Llegó un pedido nuevo desde la página de Boxly.")
        + estilo.ficha([
            ("Taller", escape(taller)),
            ("Nombre", escape(nombre)),
            ("Correo", f'<a href="mailto:{correo}">{correo}</a>'),
            ("Teléfono", escape(telefono or "(no lo dejó)")),
            ("Ciudad", escape(ciudad or "(no la dejó)")),
            ("Mensaje", escape(mensaje or "(sin mensaje)")),
        ])
        + estilo.boton("Ver la solicitud", panel)
    )
    # El asunto es un encabezado: sin saltos de línea aunque el nombre los traiga.
    asunto = " ".join(f"Nueva solicitud de Boxly: {taller}".split())
    return await _enviar_aviso_cuenta(
        settings.solicitudes_email or settings.soporte_email, "", asunto,
        "Nueva solicitud", cuerpo, "aviso de solicitud",
    )


async def enviar_recordatorio_service(
    email: str, nombre: str, taller: str, auto: str, trabajo: str, cuando: str,
    telefono: str | None, marca: Marca | None = None,
) -> ResultadoEnvio:
    """Al dueño del auto, unos días antes: le toca el próximo service."""
    contacto = f" al {_fuerte(telefono)}" if telefono else ""
    cuerpo = (
        estilo.parrafo(f"A tu {_fuerte(auto)} le toca el próximo service.")
        + estilo.ficha([("Trabajo", escape(trabajo)), ("Fecha sugerida", escape(cuando))])
        + estilo.parrafo(f"Para pedir turno, comunicate con {_fuerte(taller)}{contacto}.")
        + estilo.nota("Si no querés recibir estos recordatorios, avisale al taller.")
    )
    asunto = " ".join(f"{taller}: le toca service a tu {auto}".split())
    return await _enviar_aviso_cuenta(
        email, nombre, asunto, "Se acerca el próximo service", cuerpo, "recordatorio de service",
        **_extra(marca),
    )


# evento -> (título, comienzo del asunto, frase)
_TURNO = {
    "nuevo": ("Tenés un turno", "turno para el", "te agendamos un turno en el taller."),
    "movido": ("Tu turno cambió", "tu turno cambió al", "cambiamos tu turno. Esta es la nueva fecha:"),
    "confirmado": ("Turno confirmado", "turno confirmado para el",
                   "tu turno está confirmado. ¡Te esperamos!"),
    "cancelado": ("Se canceló tu turno", "se canceló tu turno del", "se canceló este turno:"),
    "recordatorio": ("Te esperamos mañana", "te esperamos mañana,", "te recordamos tu turno de mañana."),
}


async def enviar_aviso_turno(
    email: str, nombre: str, taller: str, evento: str, cuando: str, auto: str | None,
    telefono: str | None, marca: Marca | None = None,
) -> ResultadoEnvio:
    """``evento``: nuevo, movido, confirmado, cancelado o recordatorio."""
    titulo, comienzo, frase = _TURNO[evento]
    contacto = f"{escape(taller)}{f' al {_fuerte(telefono)}' if telefono else ''}"
    filas = [("Cuándo", escape(cuando)), ("Taller", escape(taller))]
    if auto:
        filas.append(("Vehículo", escape(auto)))
    motivo = "Para pedir otro turno" if evento == "cancelado" else "Si no podés venir"
    html = estilo.pagina(
        titulo,
        estilo.parrafo(f"Hola {_fuerte(nombre)}, {frase}")
        + estilo.ficha(filas)
        + estilo.nota(f"{motivo}, comunicate con {contacto}."),
        _fecha(), marca, f"{cuando}, {taller}",
    )
    asunto = " ".join(f"{taller}: {comienzo} {cuando}".split())
    return await _enviar(email, asunto, html, "turno", **_extra(marca))
