"""Aviso por correo de cada pedido de demo o de plan que llega desde la landing."""
import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.v1.publico import service as publico_service
from app.core import email as correo
from app.core.config import get_settings
from app.core.email import ResultadoEnvio
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import SolicitudContacto

RUTA = "/api/v1/publico/contacto"
PEDIDO = {
    "nombre": "Carlos Díaz",
    "taller": "Taller El Pistón",
    "email": "carlos@piston.com",
    "mensaje": "Me interesa el plan Pro.",
}


@pytest.fixture
def api():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def enviados(monkeypatch):
    """Correos que saldrían: (destino, asunto, html)."""
    lista = []

    async def falso(email, asunto, html, motivo):
        lista.append((email, asunto, html))
        return ResultadoEnvio("enviado", asunto)

    monkeypatch.setattr(correo, "_enviar", falso)
    return lista


def _guardadas():
    with SessionLocal() as db:
        return db.scalar(select(func.count(SolicitudContacto.id)))


def test_cada_pedido_avisa_a_la_casilla_de_solicitudes(api, enviados, monkeypatch):
    monkeypatch.setattr(get_settings(), "solicitudes_email", "ventas@ejemplo.com")
    assert api.post(RUTA, json=PEDIDO).status_code == 201

    [(destino, asunto, html)] = enviados
    assert destino == "ventas@ejemplo.com"
    assert asunto == "Nueva solicitud de Boxly: Taller El Pistón"
    for dato in ("Carlos Díaz", "carlos@piston.com", "Me interesa el plan Pro.", "/plataforma/solicitudes"):
        assert dato in html


def test_sin_casilla_de_solicitudes_va_a_soporte(api, enviados, monkeypatch):
    monkeypatch.setattr(get_settings(), "solicitudes_email", "")
    api.post(RUTA, json=PEDIDO)
    assert enviados[0][0] == get_settings().soporte_email


@pytest.mark.parametrize("falla", ["fallido", "excepcion"])
def test_si_el_correo_falla_el_pedido_igual_queda(api, monkeypatch, falla):
    async def enviar(*args):
        if falla == "excepcion":
            raise RuntimeError("sin conexión")
        return ResultadoEnvio("fallido", "asunto", "sin conexión")

    monkeypatch.setattr(publico_service, "enviar_aviso_solicitud", enviar)
    assert api.post(RUTA, json=PEDIDO).status_code == 201
    assert _guardadas() == 1


def test_el_campo_trampa_no_manda_correo(api, enviados):
    assert api.post(RUTA, json={**PEDIDO, "sitio_web": "http://spam.example"}).status_code == 201
    assert enviados == [] and _guardadas() == 0


def test_escapa_el_html_y_deja_el_asunto_en_una_linea(enviados):
    asyncio.run(correo.enviar_aviso_solicitud(
        "<b>Ana</b>", "Taller\r\nBcc: otro@x.com", "ana@x.com", None, None, "<script>x</script>"
    ))
    [(_, asunto, html)] = enviados
    assert "\n" not in asunto and "\r" not in asunto
    assert "<script>" not in html and "&lt;b&gt;Ana" in html
