"""Marca propia: logo y color del taller en el portal y en los correos a sus clientes."""
import asyncio
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core import email as correo
from app.core import marca as marca_core
from app.core.marca import Marca, color_legible, marca_del_taller
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, ConfiguracionTaller, Taller, Usuario
from app.models.usuario import RolUsuario

RUTA = "/api/v1/taller"


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    monkeypatch.setattr("app.api.v1.taller.service.UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(marca_core, "UPLOADS_DIR", tmp_path)
    return tmp_path / "logos"


@pytest.fixture
def datos(carpeta):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.get(Taller, 1).plan_codigo = "profesional"
        cliente = Cliente(nombre="Ana", apellido="Paz", dni="1", email="ana@x.com", taller_id=1)
        db.add_all([cliente, ConfiguracionTaller(taller_id=1, nombre="El Pistón")])
        db.flush()
        usuarios = {
            rol: Usuario(
                nombre="U", apellido="P", email=f"{rol}@x.com", password_hash=hash_password("x"),
                rol=RolUsuario(rol), taller_id=1, cliente_id=cliente.id if rol == "cliente" else None,
            )
            for rol in ("administrador", "recepcion", "cliente")
        }
        db.add_all(usuarios.values())
        db.commit()
        return {
            **{r: {"Authorization": "Bearer " + create_access_token(u.id)} for r, u in usuarios.items()},
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _png(lado=1200):
    salida = io.BytesIO()
    Image.new("RGBA", (lado, lado // 2), (200, 0, 0, 128)).save(salida, "PNG")
    return salida.getvalue()


def _subir(api, datos, contenido=None, rol="administrador"):
    return api.post(
        f"{RUTA}/logo", headers=datos[rol], files={"archivo": ("logo.png", contenido or _png(), "image/png")}
    )


def _plan(codigo):
    with SessionLocal() as db:
        db.get(Taller, 1).plan_codigo = codigo
        db.commit()


def test_logo_y_color_los_ve_el_cliente(api, datos, carpeta):
    r = _subir(api, datos)
    assert r.status_code == 200, r.text
    color = api.put(f"{RUTA}/marca", json={"color": "#C62828"}, headers=datos["administrador"])
    assert color.status_code == 200

    taller = api.get(RUTA, headers=datos["cliente"]).json()
    assert taller["marca_disponible"] is True
    assert taller["marca_color"] == "#c62828"
    # Sin sesión: lo tiene que poder mostrar un correo.
    logo = api.get(taller["marca_logo_url"])
    assert logo.status_code == 200 and logo.headers["content-type"] == "image/png"
    with Image.open(io.BytesIO(logo.content)) as imagen:
        assert imagen.size == (600, 300) and "A" in imagen.getbands()


def test_cambiar_y_quitar_el_logo_borra_el_archivo_anterior(api, datos, carpeta):
    primero = _subir(api, datos).json()["marca_logo_url"]
    segundo = _subir(api, datos).json()["marca_logo_url"]
    assert primero != segundo and len(list(carpeta.iterdir())) == 1
    assert api.get(primero).status_code == 404
    r = api.delete(f"{RUTA}/logo", headers=datos["administrador"])
    assert r.json()["marca_logo_url"] is None and list(carpeta.iterdir()) == []


def test_un_logo_invalido_no_pisa_el_que_estaba(api, datos, carpeta):
    actual = _subir(api, datos).json()["marca_logo_url"]
    assert _subir(api, datos, b"<svg onload=alert(1)></svg>").status_code >= 400
    assert api.get(RUTA, headers=datos["administrador"]).json()["marca_logo_url"] == actual
    assert api.get(actual).status_code == 200


@pytest.mark.parametrize("color", ["rojo", "#fff", "#12345g", "#123456;", ""])
def test_color_invalido(api, datos, color):
    r = api.put(f"{RUTA}/marca", json={"color": color}, headers=datos["administrador"])
    assert r.status_code == 422


def test_solo_el_administrador(api, datos):
    for rol in ("recepcion", "cliente"):
        assert _subir(api, datos, rol=rol).status_code == 403
        assert api.put(f"{RUTA}/marca", json={"color": None}, headers=datos[rol]).status_code == 403


def test_si_el_plan_no_la_incluye_no_se_aplica(api, datos):
    _subir(api, datos)
    api.put(f"{RUTA}/marca", json={"color": "#c62828"}, headers=datos["administrador"])
    _plan("pro")
    taller = api.get(RUTA, headers=datos["cliente"]).json()
    assert [taller[c] for c in ("marca_disponible", "marca_color", "marca_logo_url")] == [False, None, None]
    assert _subir(api, datos).status_code == 409
    with SessionLocal() as db:
        assert marca_del_taller(db, 1) is None
    # Lo cargado no se pierde: si vuelve al plan, vuelve su marca.
    _plan("profesional")
    assert api.get(RUTA, headers=datos["cliente"]).json()["marca_color"] == "#c62828"


@pytest.mark.parametrize("nombre", ["..%2F..%2Fapp%2Fmain.py", "x.png", "a" * 32 + ".svg"])
def test_solo_sirve_logos(api, datos, nombre):
    assert api.get(f"/api/v1/publico/logos/{nombre}").status_code == 404


@pytest.mark.parametrize("color", ["#ffffff", "#ffeb3b", "#c62828", "#000000", "#2563eb"])
def test_el_texto_blanco_siempre_se_lee(color):
    rgb = tuple(int(color_legible(color)[i : i + 2], 16) for i in (1, 3, 5))
    assert 1.05 / (marca_core._luminancia(rgb) + 0.05) >= 4.5


# --- Correos ---------------------------------------------------------------------


@pytest.fixture
def enviados(monkeypatch):
    lista = []

    async def http(proveedor, email, asunto, html, nombre=None):
        lista.append((nombre, html))

    monkeypatch.setattr(correo, "_enviar_http", http)
    monkeypatch.setattr(correo.get_settings(), "resend_api_key", "x")
    return lista


def test_correos_con_la_marca_del_taller(enviados):
    marca = Marca("Pérez & Hijos <SRL>", "#c62828", "https://x.com/logo.png")
    asyncio.run(correo.enviar_notificacion_cambio_estado(
        "c@x.com", "Ana", "AA1", "Ford", "Focus", "OT-1", "Listo", "", "listo", marca=marca))
    asyncio.run(correo.enviar_notificacion_cobro(
        "c@x.com", "Ana", "AA1", "Ford", "Focus", "OT-1", "Listo", "$ 1", marca=marca))
    asyncio.run(correo.enviar_invitacion_portal("c@x.com", "Ana", "https://x.com/a", marca=marca))
    asyncio.run(correo.enviar_recordatorio_service(
        "c@x.com", "Ana", "El Pistón", "Ford", "Aceite", "01/01/2027", None, marca=marca))
    assert len(enviados) == 4
    for nombre, html in enviados:
        assert nombre == "Pérez & Hijos SRL"
        assert "Boxly Taller Mecánico" not in html and "#2563eb" not in html
        assert "<h1>Pérez &amp; Hijos &lt;SRL&gt;</h1>" in html and "#c62828" in html
        assert 'src="https://x.com/logo.png"' in html


def test_sin_marca_el_correo_sigue_siendo_de_boxly(enviados):
    asyncio.run(correo.enviar_invitacion_portal("c@x.com", "Ana", "https://x.com/a"))
    [(nombre, html)] = enviados
    assert nombre is None and "Boxly Taller Mecánico" in html and "#2563eb" in html


def test_la_invitacion_sale_con_la_marca(api, datos, enviados):
    logo = _subir(api, datos).json()["marca_logo_url"]
    with SessionLocal() as db:
        sin_cuenta = Cliente(nombre="Leo", apellido="Gil", dni="2", email="leo@x.com", taller_id=1)
        db.add(sin_cuenta)
        db.commit()
        cliente_id = sin_cuenta.id
    r = api.post(f"/api/v1/clientes/{cliente_id}/invitacion", headers=datos["administrador"])
    assert r.status_code == 200, r.text
    [(nombre, html)] = enviados
    assert nombre == "El Pistón" and f"{logo}\"" in html and 'src="http' in html
