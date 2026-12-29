"""
Bot de WhatsApp de Boxly. Desde backend/, con el venv activo:

    python -m scripts.whatsapp_bot probar    # charlá con el bot acá, sin Meta
    python -m scripts.whatsapp_bot estado    # comprueba la conexión con Meta

``probar`` no manda nada: escribí un mensaje, o el número de una opción. Usa una base
en memoria con los precios publicados en boxly.systems (sin internet, los iniciales).
"""
import sys
from decimal import Decimal

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (registra las tablas)
from app.api.v1.whatsapp.demo import responder
from app.core import whatsapp
from app.core.config import get_settings
from app.core.whatsapp import Mensaje
from app.db.base import Base
from app.models import Plan

SITIO = "https://boxly.systems"


def _mostrar(mensaje: Mensaje) -> None:
    if mensaje.imagen:
        print(f"\n[imagen: {mensaje.imagen}]")
    print("\n" + mensaje.texto + "\n")
    for i, opcion in enumerate(mensaje.opciones, 1):
        print(f"  [{i}] {opcion.titulo}")


def _copiar_precios(db: Session) -> bool:
    """Trae los planes de la API pública de la landing. False si no se pudo."""
    try:
        respuesta = httpx.get(f"{SITIO}/api/v1/publico/planes", timeout=10)
        respuesta.raise_for_status()
        publicados = {p["codigo"]: p for p in respuesta.json()}
        for plan in db.query(Plan):
            publicado = publicados.get(plan.codigo)
            plan.activo = publicado is not None
            if publicado:
                plan.nombre = publicado["nombre"]
                plan.precio_mensual = Decimal(str(publicado["precio_mensual"]))
        db.commit()
        return True
    except (httpx.HTTPError, ValueError, KeyError, TypeError, ArithmeticError):
        db.rollback()
        return False


def probar() -> None:
    base = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(base)
    get_settings().frontend_url = SITIO
    with Session(base) as db:
        if not _copiar_precios(db):
            print("Sin conexión con boxly.systems: los precios que vas a ver son de ejemplo.")
    mensaje = Mensaje("(Escribí «hola» para empezar. Ctrl+C para salir.)")
    _mostrar(mensaje)
    while True:
        texto = input("\nVos: ").strip()
        elegida = ""
        if texto.isdigit() and mensaje.opciones:
            if not 1 <= int(texto) <= len(mensaje.opciones):
                print(f"\nElegí un número del 1 al {len(mensaje.opciones)}.")
                continue
            elegida = mensaje.opciones[int(texto) - 1].id
        with Session(base) as db:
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
