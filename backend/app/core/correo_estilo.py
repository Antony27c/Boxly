"""Aspecto de los correos: una sola página y sus piezas.

Todo con tablas y estilos en línea, que es lo que respetan Gmail y Outlook. Las piezas
reciben texto y lo escapan, salvo las que dicen que reciben HTML.
"""
from html import escape

from app.core.config import get_settings
from app.core.marca import Marca

# La marca se conoce recién al armar la página: las piezas dejan estos huecos.
_ACENTO, _SOBRE_ACENTO = "{{acento}}", "{{sobre-acento}}"

_FUENTE = "font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"
_TEXTO, _SUAVE, _LINEA, _OK, _MAL = "#1f2328", "#5f6672", "#e3e6ea", "#157347", "#b42318"


def parrafo(html: str) -> str:
    """``html`` ya escapado por quien llama."""
    return f'<p style="margin:0 0 16px;">{html}</p>'


def nota(html: str) -> str:
    """Letra chica. ``html`` ya escapado por quien llama."""
    return f'<p style="margin:0 0 12px;font-size:13px;line-height:1.5;color:{_SUAVE};">{html}</p>'


def boton(texto: str, enlace: str, *, repetir: bool = False) -> str:
    """Con ``repetir``, el enlace va también escrito por si el botón no abre."""
    url = escape(enlace, quote=True)
    html = (
        '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:24px auto;"><tr>'
        f'<td style="background:{_ACENTO};border-radius:8px;"><a href="{url}" style="display:inline-block;'
        f'padding:14px 32px;font-size:16px;font-weight:700;color:{_SOBRE_ACENTO};text-decoration:none;">'
        f"{escape(texto)}</a></td></tr></table>"
    )
    if repetir:
        html += nota(
            "Si el botón no funciona, copiá este enlace en tu navegador:<br>"
            f'<span style="word-break:break-all;">{url}</span>'
        )
    return html


def ficha(filas: list[tuple[str, str]]) -> str:
    """Datos en dos columnas. Los valores son HTML ya escapado por quien llama."""
    celdas = "".join(
        f'<tr><td style="padding:10px 16px;{borde}color:{_SUAVE};font-size:14px;width:34%;" '
        f'valign="top">{escape(nombre)}</td><td style="padding:10px 16px 10px 0;{borde}'
        f'font-weight:600;word-break:break-word;">{valor}</td></tr>'
        for i, (nombre, valor) in enumerate(filas)
        for borde in (f"border-top:1px solid {_LINEA};" if i else "",)
    )
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 20px;'
        f'background:#f7f8f9;border:1px solid {_LINEA};border-radius:10px;">{celdas}</table>'
    )


def caja(titulo: str, html: str) -> str:
    """``html`` ya escapado por quien llama."""
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 20px;'
        f'border:1px solid {_LINEA};border-radius:10px;"><tr><td style="padding:18px 20px 4px;">'
        f'<p style="margin:0 0 8px;font-weight:700;">{escape(titulo)}</p>{html}</td></tr></table>'
    )


def monto(texto: str) -> str:
    return f'<p style="margin:0 0 12px;font-size:28px;font-weight:700;">{escape(texto)}</p>'


def cita(texto: str) -> str:
    """Lo que escribió el taller."""
    return (
        f'<p style="margin:0 0 20px;padding:4px 0 4px 16px;border-left:4px solid {_ACENTO};">'
        f"{escape(texto)}</p>"
    )


def clave(texto: str) -> str:
    return (
        f'<p style="margin:24px 0;padding:16px;background:#f7f8f9;border:1px dashed {_SUAVE};'
        "border-radius:10px;text-align:center;font-family:Consolas,Menlo,monospace;font-size:24px;"
        f'font-weight:700;letter-spacing:2px;">{escape(texto)}</p>'
    )


def resultado(texto: str, *, bien: bool) -> str:
    color = _OK if bien else _MAL
    return f'<p style="margin:0 0 20px;font-weight:700;color:{color};">{escape(texto)}</p>'


def avance(actual: int, total: int, etapa: str) -> str:
    """Barra de etapas. En el celular los nombres no entran: va solo el de la actual."""
    tramos = "".join(
        f'<td style="padding-right:4px;"><div style="height:8px;border-radius:4px;'
        f'background:{_ACENTO if i <= actual else _LINEA};font-size:0;">&nbsp;</div></td>'
        for i in range(1, total + 1)
    )
    return (
        f'<p style="margin:0 0 8px;font-size:14px;color:{_SUAVE};">Avance de tu orden: '
        f'<strong style="color:{_TEXTO};">{escape(etapa)}</strong> (etapa {actual} de {total})</p>'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="margin:0 0 24px;table-layout:fixed;"><tr>{tramos}</tr></table>'
    )


def _encabezado(marca: Marca | None) -> tuple[str, str]:
    """(fondo, contenido) de la franja de arriba."""
    if marca is None:
        logo = f"{get_settings().frontend_url.rstrip('/')}/favicon.png"
        return "#14171b", (
            '<table role="presentation" cellpadding="0" cellspacing="0"><tr>'
            f'<td style="padding-right:10px;"><img src="{escape(logo, quote=True)}" width="40" height="40" '
            'alt="" style="display:block;border:0;"></td>'
            '<td style="font-size:22px;font-weight:700;color:#ffffff;">Boxly</td></tr></table>'
        )
    nombre = escape(marca.nombre)
    titulo = f'<div style="font-size:22px;font-weight:700;color:#ffffff;">{nombre}</div>'
    if marca.logo_url:
        # Sobre blanco: un logo pensado para papel no se pierde en el color de fondo.
        titulo = (
            f'<img src="{escape(marca.logo_url, quote=True)}" alt="{nombre}" style="display:block;'
            "max-height:72px;max-width:220px;background:#ffffff;padding:8px;border-radius:8px;"
            f'margin-bottom:12px;">{titulo}'
        )
    return marca.color or "#14171b", titulo


def pagina(titulo: str, contenido: str, fecha: str, marca: Marca | None = None, resumen: str = "") -> str:
    """El correo completo. ``contenido`` es HTML armado con las piezas; ``resumen`` es lo que
    la bandeja de entrada muestra al lado del asunto."""
    fondo, encabezado = _encabezado(marca)
    if marca is not None and marca.color:
        # El color de la marca ya viene oscurecido para que se lea el blanco encima.
        acento, sobre = marca.color, "#ffffff"
    else:
        acento, sobre = "#cba135", "#1a1405"
    for hueco, valor in ((_ACENTO, acento), (_SOBRE_ACENTO, sobre)):
        contenido = contenido.replace(hueco, valor)
    firma = f"{escape(marca.nombre)} · con Boxly" if marca else "Boxly · Gestión para talleres mecánicos"
    return (
        '<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<meta name="color-scheme" content="light"><title>{escape(titulo)}</title></head>'
        f'<body style="margin:0;padding:0;background:#eceef1;">'
        f'<div style="display:none;max-height:0;overflow:hidden;">{escape(resumen)}</div>'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        f'style="background:#eceef1;{_FUENTE}font-size:16px;line-height:1.55;color:{_TEXTO};">'
        '<tr><td align="center" style="padding:24px 12px;">'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="max-width:600px;background:#ffffff;border-radius:14px;overflow:hidden;text-align:left;">'
        f'<tr><td style="background:{fondo};padding:22px 28px;border-bottom:4px solid {acento};">'
        f"{encabezado}</td></tr>"
        '<tr><td style="padding:30px 28px 16px;">'
        f'<h1 style="margin:0 0 18px;font-size:24px;line-height:1.25;">{escape(titulo)}</h1>'
        f"{contenido}</td></tr>"
        f'<tr><td style="padding:16px 28px 24px;border-top:1px solid {_LINEA};font-size:12px;'
        f'color:{_SUAVE};">{firma}<br>{fecha}</td></tr>'
        "</table></td></tr></table></body></html>"
    )
