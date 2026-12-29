"""Conversación del bot de Boxly: muestra a un interesado cómo serían los avisos de su taller.

Los datos son inventados y cada ejemplo lo dice. No guarda nada de quien escribe.
"""
import unicodedata

from sqlalchemy.orm import Session

from app.api.v1.publico.service import planes_activos
from app.core.config import get_settings
from app.core.email import pesos
from app.core.whatsapp import Mensaje, Opcion
from app.models.suscripcion import DIAS_DEMO

TALLER = "Taller El Ejemplo"
AUTO = "Ford Focus (AB123CD)"

EJEMPLOS = {
    "turno": f"*{TALLER}*\n\nTu turno del lunes 12/04 a las 09:00 está confirmado.\n\nAuto: {AUTO}",
    "recordatorio": f"*{TALLER}*\n\nTe recordamos tu turno de mañana a las 09:00.\n\nAuto: {AUTO}",
    "estado": (
        f"*{TALLER}*\n\nTu {AUTO} cambió de estado: En reparación.\n\n"
        "«Ya tenemos los repuestos. Empezamos con el cambio de pastillas.»"
    ),
    "listo": (
        f"*{TALLER}*\n\n¡Tu {AUTO} está listo para retirar!\n\nTotal a pagar: {pesos(85000)}."
    ),
    "consulta": (
        f"*Cliente:* ¿Cómo va mi auto?\n\n*{TALLER}:* Tu {AUTO} está en reparación.\n\n"
        "Último avance: «Cambiamos las pastillas, falta la prueba en calle»."
    ),
    "service": (
        f"*{TALLER}*\n\nA tu {AUTO} le toca: cambio de aceite y filtro.\n\n"
        "Fecha sugerida: 20/04. Para pedir turno, comunicate con el taller."
    ),
}

MENU = Opcion("menu", "Ver otro ejemplo")
PLANES = Opcion("planes", "Planes y precios", "Qué cuesta Boxly por mes")
PROBAR = Opcion("probar", "Quiero probarlo", "Pedí una demo para tu taller")

OPCIONES_MENU = (
    Opcion("turno", "Turno confirmado", "El aviso cuando confirmás un turno"),
    Opcion("recordatorio", "Recordatorio", "El aviso del día anterior al turno"),
    Opcion("estado", "Avance del trabajo", "El aviso cuando el auto cambia de estado"),
    Opcion("listo", "Auto listo", "El aviso para que pasen a retirarlo"),
    Opcion("consulta", "¿Cómo va mi auto?", "Tu cliente pregunta y el bot contesta"),
    Opcion("service", "Próximo service", "El aviso cuando toca volver al taller"),
    PLANES,
    PROBAR,
)

BIENVENIDA = (
    "¡Hola! Soy el bot de *Boxly*, el sistema de gestión para talleres mecánicos.\n\n"
    "Te muestro cómo serían los mensajes que recibirían los clientes de tu taller. "
    "Elegí un ejemplo:"
)
OTRO = "Elegí qué querés ver:"

# Para quien escribe en vez de tocar una opción. Gana la primera que coincide.
PALABRAS = (
    ("planes", ("precio", "plan", "cuesta", "cuanto sale", "valor", "costo")),
    ("probar", ("probar", "demo", "contratar", "persona", "asesor", "contacto")),
    ("consulta", ("como va", "mi auto")),
    ("recordatorio", ("recordatorio",)),
    ("service", ("service", "aceite")),
    ("listo", ("listo", "retirar")),
    ("estado", ("estado", "avance")),
    ("turno", ("turno",)),
)


def _simple(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")


def _entender(texto: str) -> str | None:
    texto = _simple(texto)
    for clave, palabras in PALABRAS:
        if any(p in texto for p in palabras):
            return clave
    return None


def _web(ruta: str) -> str:
    return get_settings().frontend_url.rstrip("/") + ruta


def _planes(db: Session) -> Mensaje:
    lineas = [f"*{p.nombre}*: {pesos(p.precio_mensual)} por mes" for p in planes_activos(db)]
    if not lineas:
        lineas = ["Escribinos y te pasamos los precios."]
    texto = "\n".join(lineas) + f"\n\nQué incluye cada uno: {_web('/boxly/planes')}"
    return Mensaje(texto, (MENU, PROBAR))


def _probar() -> Mensaje:
    return Mensaje(
        f"¡Genial! Podés pedir una demo de {DIAS_DEMO} días acá:\n{_web('/boxly#contacto')}\n\n"
        "Dejanos los datos de tu taller y te contactamos.",
        (MENU, PLANES),
    )


def responder(db: Session, texto: str = "", opcion: str = "") -> Mensaje:
    """``opcion`` es el id de lo que tocó; ``texto``, lo que escribió."""
    clave = opcion or _entender(texto)
    if clave == "planes":
        return _planes(db)
    if clave == "probar":
        return _probar()
    if clave in EJEMPLOS:
        return Mensaje(
            f"_Ejemplo de lo que vería tu cliente:_\n\n{EJEMPLOS[clave]}", (MENU, PLANES, PROBAR)
        )
    return Mensaje(OTRO if clave == "menu" else BIENVENIDA, OPCIONES_MENU)
