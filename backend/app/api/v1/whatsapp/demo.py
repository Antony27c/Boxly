"""Conversación del bot de Boxly: muestra a un interesado cómo serían los avisos de su taller.

Los datos son inventados y cada ejemplo lo dice. Lo que cuenta de Boxly es lo mismo que la
landing (planes, preguntas y seguridad): si cambia allá, cambia acá. No guarda nada de quien
escribe.
"""
import re
import unicodedata

from sqlalchemy.orm import Session

from app.api.v1.publico.service import planes_activos
from app.core.config import get_settings
from app.core.email import pesos
from app.core.whatsapp import Mensaje, Opcion
from app.models.suscripcion import DIAS_DEMO

TALLER = "🔧 *Taller El Ejemplo*"
AUTO = "Ford Focus (AB123CD)"

EJEMPLOS = {
    "turno": (
        f"{TALLER}\n\n¡Tu turno está confirmado! ✅\n\n"
        f"📅 Lunes 12/04 a las 09:00\n🚗 {AUTO}\n\n¡Te esperamos!"
    ),
    "recordatorio": (
        f"{TALLER}\n\nTe recordamos que *mañana* tenés turno. ⏰\n\n"
        f"📅 Lunes 12/04 a las 09:00\n🚗 {AUTO}"
    ),
    "estado": (
        f"{TALLER}\n\nTu {AUTO} ahora está *en reparación*. 🛠️\n\n"
        "«Ya tenemos los repuestos. Empezamos con el cambio de pastillas.»"
    ),
    "listo": (
        f"{TALLER}\n\n¡Tu {AUTO} ya está listo! 🎉\n\n"
        "💵 Total: *$85.000*\n🕘 Podés pasar a retirarlo de 9 a 18."
    ),
    "consulta": (
        f"👤 *Tu cliente:*\n¿Cómo va mi auto?\n\n{TALLER}\n"
        f"Tu {AUTO} está *en reparación*. 🛠️\n\n"
        "Último avance: «Cambiamos las pastillas, falta la prueba en la calle»."
    ),
    "service": (
        f"{TALLER}\n\nA tu {AUTO} le toca el *cambio de aceite y filtro*. 🛢️\n\n"
        "📅 Fecha sugerida: 20/04\n\n¿Querés que te reservemos un lugar? Escribinos."
    ),
}

# Archivos de frontend/public. Meta los descarga de la web cada vez que manda el mensaje.
IMAGEN_SALUDO = "/og-boxly.png"
IMAGENES = {"estado": "/whatsapp/avance.jpg"}

# id, título de la lista (hasta 24 caracteres), respuesta y dónde seguir leyendo.
PREGUNTAS = (
    (
        "p-celular", "¿Anda en el celular?",
        "Sí. 📱 Boxly funciona en el navegador del celular, la tablet o la computadora, "
        "en todos los dispositivos que quieras.\n\n"
        "El plan limita las personas del equipo, no los equipos.",
        "/boxly/producto",
    ),
    (
        "p-clientes", "¿Hay que instalar algo?",
        "No. 🙌 Tu cliente entra a su portal desde el navegador y ve el estado de su auto y las "
        "fotos del trabajo.\n\nSi no quiere usarlo, lo atendés como siempre.",
        "/boxly/producto#como-funciona",
    ),
    (
        "p-datos", "¿Mis datos son seguros?",
        "Sí. 🔒 Cada taller está aislado y cada persona de tu equipo ve solo lo que necesita.\n\n"
        "Boxly no ve los datos de tus clientes, salvo que vos nos des un acceso temporal para "
        "ayudarte. Y te podés descargar un respaldo cuando quieras.",
        "/boxly/producto#seguridad",
    ),
    (
        "p-pago", "¿Cómo se paga?",
        "Todos los meses, en pesos, con débito automático de Mercado Pago. 💳\n\n"
        "Lo activás o lo cancelás vos, con un botón.",
        "/boxly/planes",
    ),
    (
        "p-demo", "¿Cómo es la demo?",
        f"Nos dejás los datos de tu taller y, si la aprobamos, lo usás *{DIAS_DEMO} días sin "
        "cargo* con el plan Box Plus. 🎁\n\nLos días empiezan a contar cuando te damos el acceso.",
        "/boxly#contacto",
    ),
)

# Lo mismo que dice cada tarjeta de la landing.
PARA_QUIEN = {
    "esencial": "Para ordenar la gestión diaria del taller",
    "pro": "Para talleres que facturan y quieren avisar solos a sus clientes",
    "profesional": "El más completo, para talleres que crecen",
}

MENU = Opcion("menu", "Ver ejemplos", "Volver a los mensajes de ejemplo")
PLANES = Opcion("planes", "Planes y precios", "Cuánto sale Boxly por mes")
DUDAS = Opcion("preguntas", "Tengo una duda", "Celular, datos, pagos y demo")
PROBAR = Opcion("probar", "Quiero probarlo", "Pedí la demo para tu taller")

# WhatsApp acepta hasta 10 filas.
OPCIONES_MENU = (
    Opcion("listo", "Auto listo", "Avisa que ya lo pueden retirar"),
    Opcion("estado", "Avance del trabajo", "Avisa cuando el auto cambia de estado"),
    Opcion("turno", "Turno confirmado", "Avisa cuando confirmás un turno"),
    Opcion("recordatorio", "Recordatorio", "Avisa el día anterior al turno"),
    Opcion("consulta", "¿Cómo va mi auto?", "Tu cliente pregunta y el bot contesta"),
    Opcion("service", "Próximo service", "Avisa cuando toca volver al taller"),
    PLANES,
    DUDAS,
    Opcion("web", "Conocer Boxly", "Los enlaces para ver todo en la web"),
    PROBAR,
)

BIENVENIDA = (
    "¡Hola! 👋 Soy el bot de *Boxly*, el sistema para talleres mecánicos.\n\n"
    "¿Tus clientes te escriben todo el día para saber cómo va el auto? "
    "Mirá cómo sería que el aviso les llegue solo.\n\n"
    "Tocá *Ver ejemplos* 👇"
)
OTRO = "¿Qué querés ver? 👇"
CHAU = "¡Gracias a vos! 🙌 Cuando quieras seguir, escribime *hola*."

# Para quien escribe en vez de tocar una opción. Gana la primera que coincide.
PALABRAS = (
    ("probar", ("probar", "demo", "contratar", "persona", "humano", "asesor", "contacto")),
    ("planes", ("precio", "plan", "cuesta", "cuanto", "valor", "costo", "sale")),
    ("p-pago", ("pago", "pagar", "tarjeta", "mercado pago")),
    ("p-datos", ("mis datos", "segur", "privacidad", "respaldo")),
    ("p-celular", ("celular", "computadora", "tablet", "iphone", "android")),
    ("p-clientes", ("instala", "descarga")),
    ("consulta", ("como va", "mi auto")),
    ("recordatorio", ("recordatorio",)),
    ("service", ("service", "aceite")),
    ("listo", ("listo", "retirar")),
    ("estado", ("estado", "avance")),
    ("turno", ("turno",)),
    ("preguntas", ("duda", "pregunta", "consulta")),
    ("web", ("info", "web", "pagina", "saber mas", "que es", "que hace", "funciona")),
    ("menu", ("ejemplo", "menu", "opciones")),
    ("chau", ("gracias", "chau")),
)


def _simple(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")


def _entender(texto: str) -> str | None:
    texto = _simple(texto)
    for clave, palabras in PALABRAS:
        # Desde el comienzo de una palabra: «turnos» vale, «explanada» no es «plan».
        if any(re.search(rf"\b{p}", texto) for p in palabras):
            return clave
    return None


def _web(ruta: str) -> str:
    return get_settings().frontend_url.rstrip("/") + ruta


def _precio(valor) -> str:
    return pesos(valor).replace("$ ", "$").removesuffix(",00")


def _ejemplo(clave: str) -> Mensaje:
    return Mensaje(
        f"_Ejemplo de lo que recibiría tu cliente:_\n\n{EJEMPLOS[clave]}\n\n"
        f"―――――\n👉 Mirá cómo funciona: {_web('/boxly/producto#como-funciona')}",
        (MENU, PLANES, PROBAR),
        _web(IMAGENES[clave]) if clave in IMAGENES else "",
    )


def _planes(db: Session) -> Mensaje:
    tarjetas = []
    for plan in planes_activos(db):
        equipo = f"hasta {plan.max_personal} personas" if plan.max_personal else "equipo sin límite"
        lineas = [f"📦 *{plan.nombre}* · *{_precio(plan.precio_mensual)}* por mes"]
        if plan.codigo in PARA_QUIEN:
            lineas.append(PARA_QUIEN[plan.codigo])
        tarjetas.append("\n".join([*lineas, f"👥 {equipo.capitalize()}"]))
    return Mensaje(
        "\n\n".join([*tarjetas, f"👉 Compará qué trae cada uno: {_web('/boxly/planes')}"]),
        (MENU, DUDAS, PROBAR),
    )


def _probar() -> Mensaje:
    return Mensaje(
        f"¡Buenísimo! 🚀 Pedí la demo de *{DIAS_DEMO} días sin cargo* acá:\n"
        f"👉 {_web('/boxly#contacto')}\n\n"
        "Son un par de datos de tu taller. Los lee una persona del equipo y te contacta.",
        (MENU, PLANES, DUDAS),
    )


def _conocer() -> Mensaje:
    return Mensaje(
        "Todo sobre Boxly en la web 👇\n\n"
        f"🧰 *Qué hace:* {_web('/boxly/producto')}\n\n"
        f"⚙️ *Cómo funciona:* {_web('/boxly/producto#como-funciona')}\n\n"
        f"📦 *Planes y precios:* {_web('/boxly/planes')}\n\n"
        f"🔒 *Seguridad:* {_web('/boxly/producto#seguridad')}\n\n"
        f"❓ *Preguntas frecuentes:* {_web('/boxly/producto#preguntas')}",
        (MENU, DUDAS, PROBAR),
    )


def _preguntas() -> Mensaje:
    filas = tuple(Opcion(clave, titulo) for clave, titulo, _, _ in PREGUNTAS)
    return Mensaje(
        "Estas son las que más nos hacen. 💬\n\n"
        f"Están todas acá: {_web('/boxly/producto#preguntas')}",
        (*filas, MENU, PROBAR),
    )


def responder(db: Session, texto: str = "", opcion: str = "") -> Mensaje:
    """``opcion`` es el id de lo que tocó; ``texto``, lo que escribió."""
    clave = opcion or _entender(texto)
    if clave in EJEMPLOS:
        return _ejemplo(clave)
    for id_pregunta, _, respuesta, ruta in PREGUNTAS:
        if clave == id_pregunta:
            return Mensaje(f"{respuesta}\n\n👉 Más info: {_web(ruta)}", (DUDAS, PLANES, PROBAR))
    if clave == "planes":
        return _planes(db)
    if clave == "probar":
        return _probar()
    if clave == "preguntas":
        return _preguntas()
    if clave == "web":
        return _conocer()
    if clave == "chau":
        return Mensaje(CHAU)
    if clave == "menu":
        return Mensaje(OTRO, OPCIONES_MENU)
    return Mensaje(BIENVENIDA, (MENU, PLANES, PROBAR), _web(IMAGEN_SALUDO))
