"""
Bot de WhatsApp de Boxly. Desde backend/, con el venv activo:

    python -m scripts.whatsapp_bot probar    # charlá con el bot acá, sin Meta ni internet
    python -m scripts.whatsapp_bot estado    # comprueba la conexión con Meta

``probar`` no manda nada: escribí un mensaje, o el número de una opción.
"""
import sys

import httpx

from app.api.v1.whatsapp.demo import responder
from app.core import whatsapp
from app.core.whatsapp import Mensaje
from app.db.session import SessionLocal


def _mostrar(mensaje: Mensaje) -> None:
    print("\n" + mensaje.texto + "\n")
    for i, opcion in enumerate(mensaje.opciones, 1):
        print(f"  [{i}] {opcion.titulo}")


def probar() -> None:
    mensaje = Mensaje("(Escribí «hola» para empezar. Ctrl+C para salir.)")
    _mostrar(mensaje)
    while True:
        texto = input("\nVos: ").strip()
        elegida = ""
        if texto.isdigit() and 1 <= int(texto) <= len(mensaje.opciones):
            elegida = mensaje.opciones[int(texto) - 1].id
        with SessionLocal() as db:
            mensaje = responder(db, texto, elegida)
        _mostrar(mensaje)


def estado() -> None:
    numero = whatsapp.numero_boxly()
    if numero is None:
        sys.exit("Faltan datos de WhatsApp en el .env (las cuatro variables WHATSAPP_*).")
    try:
        respuesta = httpx.get(
            f"{whatsapp.URL_API}/{numero.id}",
            params={"fields": "display_phone_number,verified_name,quality_rating"},
            headers={"Authorization": f"Bearer {numero.token}"},
            timeout=10,
        )
        datos = respuesta.json()
    except (httpx.HTTPError, ValueError) as problema:
        sys.exit(f"Meta no respondió bien ({type(problema).__name__}).")
    if respuesta.status_code != 200:
        sys.exit(f"Meta rechazó la conexión: código {(datos.get('error') or {}).get('code')}")
    print(f"Número: {datos.get('display_phone_number')} ({datos.get('verified_name')})")
    print(f"Calidad: {datos.get('quality_rating')}")


if __name__ == "__main__":
    acciones = {"probar": probar, "estado": estado}
    if len(sys.argv) != 2 or sys.argv[1] not in acciones:
        sys.exit(__doc__)
    # La consola de Windows no siempre es UTF-8.
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        acciones[sys.argv[1]]()
    except (KeyboardInterrupt, EOFError):
        pass
