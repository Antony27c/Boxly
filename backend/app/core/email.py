import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape

import httpx
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType

from app.core.config import get_settings
from app.core.marca import Marca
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


# Plantilla HTML para notificación de cambio de estado
ESTADO_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{
            background: #2563eb; color: white; padding: 20px; text-align: center;
            border-radius: 8px 8px 0 0;
        }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 8px 8px; }}
        .info {{ background: white; padding: 15px; border-left: 4px solid #2563eb; margin: 20px 0; }}
        .estado {{ font-size: 18px; font-weight: bold; color: #2563eb; }}
        .footer {{ text-align: center; margin-top: 30px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔧 Boxly Taller Mecánico</h1>
        </div>
        <div class="content">
            <h2>Actualización de tu orden de trabajo</h2>
            <p>Hola <strong>{cliente_nombre}</strong>,</p>
            <p>Tu vehículo <strong>{vehiculo_patente}</strong> ({vehiculo_marca} {vehiculo_modelo})
            ha cambiado de estado.</p>
            
            <div class="info">
                <p><strong>Orden:</strong> {orden_codigo}</p>
                <p><strong>Nuevo estado:</strong> <span class="estado">{estado_nombre}</span></p>
                <p><strong>Descripción:</strong> {comentario}</p>
            </div>
            
            {progreso}
            {pago}

            <p>Si tenés alguna consulta, no dudes en contactarnos.</p>
            
            <div class="footer">
                <p>Boxly Taller Mecánico - {fecha}</p>
            </div>
        </div>
    </div>
</body>
</html>
"""
 
COBRO_TEMPLATE = ESTADO_TEMPLATE.replace("{progreso}", "").replace(
    "<h2>Actualización de tu orden de trabajo</h2>", "<h2>Tu orden tiene un cobro emitido</h2>"
).replace(
    "ha cambiado de estado.", "ya tiene el monto a pagar definido."
).replace(
    """<p><strong>Nuevo estado:</strong> <span class="estado">{estado_nombre}</span></p>
                <p><strong>Descripción:</strong> {comentario}</p>""",
    """<p><strong>Monto a pagar:</strong> <span class="estado">{monto}</span></p>
                <p><strong>Estado de la orden:</strong> {estado_nombre}</p>""",
)


def _barra_progreso(estado_codigo: str) -> str:
    """Etapas de la orden con las superadas y la actual marcadas (estilos en línea: es para email)."""
    if estado_codigo == "cancelado":
        return (
            '<p style="color:#b91c1c;font-weight:bold;margin:20px 0;">'
            "Esta orden fue cancelada.</p>"
        )
    etapas = [codigo for codigo in ESTADOS_ORDEN if codigo != "cancelado"]
    if estado_codigo not in etapas:
        return ""
    actual = etapas.index(estado_codigo)
    celdas = []
    for indice, codigo in enumerate(etapas):
        if indice < actual:
            fondo, color, peso = "#16a34a", "#16a34a", "normal"
        elif indice == actual:
            fondo, color, peso = "#2563eb", "#2563eb", "bold"
        else:
            fondo, color, peso = "#d1d5db", "#6b7280", "normal"
        celdas.append(
            '<td align="center" valign="top" style="padding:0 2px;">'
            f'<div style="height:6px;background:{fondo};border-radius:3px;"></div>'
            f'<div style="font-size:11px;color:{color};font-weight:{peso};margin-top:6px;">'
            f"{escape(ESTADOS_ORDEN[codigo][0])}</div></td>"
        )
    return (
        '<p style="margin:20px 0 6px;"><strong>Avance de tu orden</strong> '
        f"(etapa {actual + 1} de {len(etapas)})</p>"
        '<table width="100%" cellpadding="0" cellspacing="0" role="presentation"><tr>'
        + "".join(celdas)
        + "</tr></table>"
    )


def pesos(valor) -> str:
    """Monto en pesos con el formato argentino: $ 15.000,00."""
    return "$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


_CAJA = "background:#fff;border:1px solid #e5e7eb;border-radius:6px;padding:16px;margin:20px 0;"
_TITULO_PAGO = '<p style="margin:0 0 6px;"><strong>Cómo pagar</strong></p>'


def _como_pagar(enlace: str) -> str:
    """Online por Mercado Pago si el taller cobra online (hay enlace); si no, en el local."""
    if not enlace:
        return (
            '<p style="margin:0;">Lo abonás en el taller cuando retires tu vehículo: '
            "efectivo, tarjeta, transferencia u otro medio.</p>"
        )
    return (
        '<p style="margin:0 0 12px;">Podés pagar online con Mercado Pago desde tu cuenta de Boxly:</p>'
        f'<p style="text-align:center;margin:0 0 12px;"><a href="{escape(enlace, quote=True)}" '
        'style="background:#2563eb;color:white;padding:12px 28px;border-radius:6px;'
        'text-decoration:none;font-weight:bold;display:inline-block;">Pagar mi orden</a></p>'
        '<p style="font-size:13px;color:#666;margin:0;">También podés abonarlo en el taller '
        "cuando retires tu vehículo.</p>"
    )


def _bloque_pago(estado_codigo: str, monto: str | None, pagada: bool, enlace: str) -> str:
    """Cómo pagar, solo con la orden lista o entregada (estilos en línea: es para email)."""
    if estado_codigo not in ("listo", "entregado"):
        return ""
    if pagada:
        return (
            '<p style="color:#16a34a;font-weight:bold;margin:20px 0;">'
            "✔ Esta orden ya está paga. ¡Gracias!</p>"
        )
    if not monto:
        return (
            f'<div style="{_CAJA}">{_TITULO_PAGO}'
            '<p style="margin:0;">El taller todavía está definiendo el monto a pagar. '
            "Te avisamos por este medio apenas esté listo.</p></div>"
        )
    return (
        f'<div style="{_CAJA}">{_TITULO_PAGO}'
        f'<p style="margin:0 0 12px;">Monto a pagar: <strong>{escape(monto)}</strong></p>'
        f"{_como_pagar(enlace)}</div>"
    )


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


_TITULO_BOXLY = "<h1>🔧 Boxly Taller Mecánico</h1>"
_PIE_BOXLY = "Boxly Taller Mecánico - "
_COLOR_BOXLY = "#2563eb"


def _vestir(html: str, marca: Marca) -> str:
    """El mismo correo con el logo, el nombre y el color del taller."""
    nombre = escape(marca.nombre)
    titulo = f"<h1>{nombre}</h1>"
    if marca.logo_url:
        # Sobre blanco: un logo pensado para papel no se pierde en el color de fondo.
        titulo = (
            f'<img src="{escape(marca.logo_url, quote=True)}" alt="{nombre}" '
            'style="max-height: 72px; max-width: 220px; background: #fff; padding: 8px; '
            'border-radius: 6px;">' + titulo
        )
    html = html.replace(_TITULO_BOXLY, titulo).replace(_PIE_BOXLY, f"{nombre} · con Boxly - ")
    return html.replace(_COLOR_BOXLY, marca.color) if marca.color else html


def _nombre_remitente(marca: Marca) -> str:
    """Va en un encabezado: sin los caracteres que lo romperían."""
    return " ".join("".join(c for c in marca.nombre if c not in '<>",;:@\\()[]').split())


async def _enviar(
    email: str, asunto: str, html: str, orden_codigo: str, marca: Marca | None = None
) -> ResultadoEnvio:
    """Manda el correo. Nunca lanza: devuelve cómo salió."""
    if marca is not None:
        html = _vestir(html, marca)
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
    return datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")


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
    html = ESTADO_TEMPLATE.format(
        cliente_nombre=escape(cliente_nombre),
        vehiculo_patente=escape(vehiculo_patente),
        vehiculo_marca=escape(vehiculo_marca),
        vehiculo_modelo=escape(vehiculo_modelo),
        orden_codigo=escape(orden_codigo),
        estado_nombre=escape(estado_nombre),
        comentario=escape(comentario),
        progreso=_barra_progreso(estado_codigo),
        pago=_bloque_pago(estado_codigo, monto, pagada, enlace_pago),
        fecha=_fecha(),
    )
    return await _enviar(
        email, f"Actualización de orden {orden_codigo} - {estado_nombre}", html, orden_codigo,
        **_extra(marca),
    )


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
    html = COBRO_TEMPLATE.format(
        cliente_nombre=escape(cliente_nombre),
        vehiculo_patente=escape(vehiculo_patente),
        vehiculo_marca=escape(vehiculo_marca),
        vehiculo_modelo=escape(vehiculo_modelo),
        orden_codigo=escape(orden_codigo),
        estado_nombre=escape(estado_nombre),
        monto=escape(monto),
        pago=f'<div style="{_CAJA}">{_TITULO_PAGO}{_como_pagar(enlace_pago)}</div>',
        fecha=_fecha(),
    )
    return await _enviar(
        email, f"Cobro emitido - orden {orden_codigo}", html, orden_codigo, **_extra(marca)
    )


INVITACION_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
        <div style="background: #2563eb; color: white; padding: 20px; text-align: center;
                    border-radius: 8px 8px 0 0;">
            <h1>🔧 Boxly Taller Mecánico</h1>
        </div>
        <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 8px 8px;">
            <h2>Activá tu cuenta</h2>
            <p>Hola <strong>{cliente_nombre}</strong>,</p>
            <p>El taller te dio de alta en Boxly.
            Desde tu cuenta vas a poder seguir el estado de tus vehículos, ver tus órdenes y pagar online.</p>
            <p>Revisá que tus datos sean correctos y elegí tu contraseña:</p>
            <p style="text-align: center; margin: 30px 0;">
                <a href="{enlace}"
                   style="background: #2563eb; color: white; padding: 12px 28px; border-radius: 6px;
                          text-decoration: none; font-weight: bold;">Activar mi cuenta</a>
            </p>
            <p style="font-size: 13px; color: #666;">
                Si el botón no funciona, copiá este enlace en tu navegador:<br>{enlace}
            </p>
            <p style="font-size: 13px; color: #666;">
                El enlace vale {horas} horas. Si no esperabas este correo, ignoralo.
            </p>
            <p style="text-align: center; margin-top: 30px; color: #666; font-size: 12px;">
                Boxly Taller Mecánico - {fecha}
            </p>
        </div>
    </div>
</body>
</html>
"""


async def enviar_invitacion_portal(
    email: str, cliente_nombre: str, enlace: str, marca: Marca | None = None
) -> ResultadoEnvio:
    """Invitación para que el cliente confirme sus datos y cree su contraseña."""
    from app.core.security import INVITACION_HORAS

    html = INVITACION_TEMPLATE.format(
        cliente_nombre=escape(cliente_nombre),
        enlace=escape(enlace, quote=True),
        horas=INVITACION_HORAS,
        fecha=_fecha(),
    )
    return await _enviar(email, "Activá tu cuenta de Boxly", html, "invitación", **_extra(marca))


PASSWORD_TEMPORAL_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
        <div style="background: #2563eb; color: white; padding: 20px; text-align: center;
                    border-radius: 8px 8px 0 0;">
            <h1>🔧 Boxly Taller Mecánico</h1>
        </div>
        <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 8px 8px;">
            <h2>{titulo}</h2>
            <p>Hola <strong>{nombre}</strong>,</p>
            <p>{motivo} Tu contraseña temporal es:</p>
            <p style="text-align: center; margin: 24px 0; font-size: 22px; font-family: monospace;
                      letter-spacing: 2px;"><strong>{password}</strong></p>
            <p>Entrá con tu correo ({email}) y esa contraseña: Boxly te va a pedir que elijas
            una nueva antes de seguir. La temporal deja de servir apenas la cambiás.</p>
            <p style="font-size: 13px; color: #666;">
                Si no esperabas este correo, avisale a Boxly o al administrador de tu taller.
            </p>
            <p style="text-align: center; margin-top: 30px; color: #666; font-size: 12px;">
                Boxly Taller Mecánico - {fecha}
            </p>
        </div>
    </div>
</body>
</html>
"""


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
            f"Dimos de alta el taller <strong>{escape(taller_nuevo)}</strong> en Boxly "
            "y vos sos su administrador."
        )
    html = PASSWORD_TEMPORAL_TEMPLATE.format(
        titulo=titulo,
        motivo=motivo,
        nombre=escape(nombre),
        email=escape(email),
        password=escape(password),
        fecha=_fecha(),
    )
    return await _enviar(email, asunto, html, "alta de taller" if taller_nuevo else "restablecimiento")


AVISO_CUENTA_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
    <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
        <div style="background: #2563eb; color: white; padding: 20px; text-align: center;
                    border-radius: 8px 8px 0 0;">
            <h1>🔧 Boxly Taller Mecánico</h1>
        </div>
        <div style="background: #f9fafb; padding: 30px; border-radius: 0 0 8px 8px;">
            <h2>{titulo}</h2>
            <p>{saludo}</p>
            {cuerpo}
            <p style="text-align: center; margin-top: 30px; color: #666; font-size: 12px;">
                Boxly Taller Mecánico - {fecha}
            </p>
        </div>
    </div>
</body>
</html>
"""


async def _enviar_aviso_cuenta(
    email: str, nombre: str, asunto: str, titulo: str, cuerpo: str, motivo: str,
    marca: Marca | None = None,
) -> ResultadoEnvio:
    """Correo de seguridad de la cuenta. ``cuerpo`` es HTML ya escapado por quien llama."""
    saludo = f"Hola <strong>{escape(nombre)}</strong>," if nombre else "Hola,"
    html = AVISO_CUENTA_TEMPLATE.format(titulo=titulo, saludo=saludo, cuerpo=cuerpo, fecha=_fecha())
    return await _enviar(email, asunto, html, motivo, **_extra(marca))


async def enviar_confirmacion_cambio_email(
    email_nuevo: str, nombre: str, enlace: str, minutos: int
) -> ResultadoEnvio:
    """Al correo NUEVO: el enlace de un solo uso para confirmar que es suyo."""
    cuerpo = (
        "<p>Pediste usar este correo para entrar a tu cuenta de Boxly. "
        "Confirmalo para completar el cambio:</p>"
        '<p style="text-align: center; margin: 30px 0;">'
        f'<a href="{escape(enlace, quote=True)}" style="background: #2563eb; color: white; '
        'padding: 12px 28px; border-radius: 6px; text-decoration: none; font-weight: bold;">'
        "Confirmar mi correo</a></p>"
        '<p style="font-size: 13px; color: #666;">'
        f"Si el botón no funciona, copiá este enlace en tu navegador:<br>{escape(enlace)}</p>"
        '<p style="font-size: 13px; color: #666;">'
        f"El enlace vale {minutos} minutos y se usa una sola vez. Al confirmarlo se cierran "
        "tus sesiones abiertas y vas a entrar con este correo. Si no lo pediste, ignoralo: "
        "no se cambia nada.</p>"
    )
    return await _enviar_aviso_cuenta(
        email_nuevo, nombre, "Confirmá tu correo nuevo de Boxly", "Confirmá tu correo nuevo",
        cuerpo, "confirmación de correo",
    )


async def enviar_aviso_cambio_email(email_viejo: str, nombre: str, email_nuevo: str) -> ResultadoEnvio:
    """Al correo VIEJO: se pidió cambiarlo, por si no fue la persona."""
    cuerpo = (
        f"<p>Alguien pidió cambiar el correo de tu cuenta de Boxly a <strong>{escape(email_nuevo)}</strong>. "
        "El cambio recién vale cuando se confirme desde ese correo; hasta entonces seguís "
        "entrando con este.</p>"
        "<p>Si fuiste vos, no tenés que hacer nada acá. Si no fuiste, cambiá tu contraseña "
        "ahora y avisale a tu administrador.</p>"
    )
    return await _enviar_aviso_cuenta(
        email_viejo, nombre, "Pidieron cambiar el correo de tu cuenta de Boxly",
        "Pidieron cambiar tu correo", cuerpo, "aviso de cambio de correo",
    )


async def enviar_aviso_email_en_uso(email: str) -> ResultadoEnvio:
    """Al correo pedido cuando ya tiene cuenta: así quien lo pidió no se entera de
    qué correos existen (la respuesta de la API es la misma) y el dueño sí."""
    cuerpo = (
        "<p>Alguien intentó usar este correo para otra cuenta de Boxly, pero ya tiene una. "
        "No se cambió nada.</p>"
        "<p>Si fuiste vos, seguí entrando con tu cuenta de siempre. Si no, ignorá este correo.</p>"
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
        "<p>Llegó un pedido nuevo desde la página de Boxly.</p><ul>"
        f"<li>Taller: <strong>{escape(taller)}</strong></li>"
        f"<li>Nombre: {escape(nombre)}</li>"
        f'<li>Correo: <a href="mailto:{correo}">{correo}</a></li>'
        f"<li>Teléfono: {escape(telefono or '(no lo dejó)')}</li>"
        f"<li>Ciudad: {escape(ciudad or '(no la dejó)')}</li>"
        f"<li>Mensaje: {escape(mensaje or '(sin mensaje)')}</li></ul>"
        f'<p><a href="{escape(panel)}">Ver la solicitud en el panel</a></p>'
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
    contacto = f" al <strong>{escape(telefono)}</strong>" if telefono else ""
    cuerpo = (
        f"<p>A tu <strong>{escape(auto)}</strong> le toca: <strong>{escape(trabajo)}</strong>.</p>"
        f"<p>Fecha sugerida: {escape(cuando)}.</p>"
        f"<p>Para pedir turno, comunicate con <strong>{escape(taller)}</strong>{contacto}.</p>"
        '<p style="font-size: 13px; color: #666;">Si no querés recibir estos recordatorios, '
        "avisale al taller.</p>"
    )
    asunto = " ".join(f"{taller}: le toca service a tu {auto}".split())
    return await _enviar_aviso_cuenta(
        email, nombre, asunto, "Se acerca el próximo service", cuerpo, "recordatorio de service",
        **_extra(marca),
    )
