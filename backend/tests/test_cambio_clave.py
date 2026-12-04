"""Claves temporales con cambio obligatorio y cambio de la clave propia.

Una contraseña temporal (alta de taller, reset del superadmin, reset del admin
a su personal) solo sirve para entrar y elegir otra: mientras la marca
``debe_cambiar_password`` esté puesta, la API deja ver el perfil, cambiar la
clave y salir, nada más."""

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.email import ResultadoEnvio
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Taller, Usuario
from app.models.usuario import RolUsuario

CLAVE = "Clave1234"
NUEVA = "OtraClave567"


def _usuario_db(email: str) -> Usuario:
    with SessionLocal() as db:
        return db.scalar(select(Usuario).where(Usuario.email == email))


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        juan = Cliente(nombre="Juan", apellido="Perez", dni="12345678", email="juan@x.com")
        db.add(juan)
        db.flush()
        usuarios = {
            "admin": Usuario(nombre="Admin", apellido="Taller", email="admin@x.com",
                             password_hash=hash_password(CLAVE), rol=RolUsuario.administrador),
            "recep": Usuario(nombre="Rosa", apellido="Recep", email="recep@x.com",
                             password_hash=hash_password(CLAVE), rol=RolUsuario.recepcion),
            "temporal": Usuario(nombre="Tomas", apellido="Temporal", email="temp@x.com",
                                password_hash=hash_password(CLAVE), rol=RolUsuario.administrador,
                                debe_cambiar_password=True),
            "cliente": Usuario(nombre="Juan", apellido="Perez", email="juan@x.com",
                               password_hash=hash_password(CLAVE), rol=RolUsuario.cliente,
                               cliente_id=juan.id),
            "super": Usuario(nombre="Super", apellido="Admin", email="super@x.com",
                             password_hash=hash_password(CLAVE), rol=RolUsuario.superadmin,
                             taller_id=None),
        }
        db.add_all(usuarios.values())
        db.commit()
        return {
            "ids": {k: u.id for k, u in usuarios.items()},
            "h": {k: {"Authorization": "Bearer " + create_access_token(u.id)}
                  for k, u in usuarios.items()},
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def correo(monkeypatch):
    mock = AsyncMock(return_value=ResultadoEnvio("enviado", "Asunto"))
    monkeypatch.setattr("app.api.v1.plataforma_talleres.service.enviar_password_temporal", mock)
    return mock


def _cambiar(api, headers, actual, nueva):
    return api.post("/api/v1/auth/cambiar-password", headers=headers,
                    json={"password_actual": actual, "password_nueva": nueva})


def _login(api, email, password):
    return api.post("/api/v1/auth/login", json={"email": email, "password": password})


# --- Bloqueo mientras la clave es temporal ------------------------------------------


def test_con_la_marca_puesta_solo_se_permite_lo_minimo(api, datos):
    h = datos["h"]["temporal"]
    me = api.get("/api/v1/auth/me", headers=h)
    assert me.status_code == 200 and me.json()["debe_cambiar_password"] is True

    for metodo, ruta in (("GET", "/api/v1/users"), ("GET", "/api/v1/clientes"),
                         ("POST", "/api/v1/clientes"), ("GET", "/api/v1/ordenes")):
        r = api.request(metodo, ruta, headers=h, json={} if metodo == "POST" else None)
        assert r.status_code == 403, (ruta, r.text)
        assert r.json()["codigo"] == "cambio_password_obligatorio"

    assert api.post("/api/v1/auth/logout", headers=h).status_code == 200


def test_sin_la_marca_la_api_anda_normal(api, datos):
    assert api.get("/api/v1/auth/me", headers=datos["h"]["admin"]).json()["debe_cambiar_password"] is False
    assert api.get("/api/v1/users", headers=datos["h"]["admin"]).status_code == 200


# --- Cambio de la clave propia ----------------------------------------------------


def test_cambiar_la_clave_limpia_la_marca_y_sube_token_version(api, datos):
    version = _usuario_db("temp@x.com").token_version
    r = _cambiar(api, datos["h"]["temporal"], CLAVE, NUEVA)
    assert r.status_code == 200, r.text
    assert r.json()["usuario"]["debe_cambiar_password"] is False

    usuario = _usuario_db("temp@x.com")
    assert usuario.debe_cambiar_password is False
    assert usuario.token_version == version + 1
    # El token viejo deja de valer; el nuevo sirve y ya puede trabajar.
    assert api.get("/api/v1/auth/me", headers=datos["h"]["temporal"]).status_code == 401
    nuevo = {"Authorization": "Bearer " + r.json()["access_token"]}
    assert api.get("/api/v1/users", headers=nuevo).status_code == 200
    assert _login(api, "temp@x.com", NUEVA).status_code == 200
    assert _login(api, "temp@x.com", CLAVE).status_code == 401


def test_la_clave_actual_equivocada_da_400(api, datos):
    r = _cambiar(api, datos["h"]["recep"], "noEsLaClave1", NUEVA)
    assert r.status_code == 400
    assert _usuario_db("recep@x.com").token_version == 0
    assert _login(api, "recep@x.com", CLAVE).status_code == 200


def test_la_clave_nueva_tiene_que_ser_fuerte_y_distinta(api, datos):
    h = datos["h"]["recep"]
    assert _cambiar(api, h, CLAVE, "corta1").status_code == 422
    assert _cambiar(api, h, CLAVE, "sololetrass").status_code == 422
    assert _cambiar(api, h, CLAVE, CLAVE).status_code == 400


def test_el_cliente_del_portal_tambien_cambia_su_clave(api, datos):
    r = _cambiar(api, datos["h"]["cliente"], CLAVE, NUEVA)
    assert r.status_code == 200
    assert r.json()["usuario"]["rol"] == "cliente"
    assert _login(api, "juan@x.com", NUEVA).status_code == 200


def test_cambiar_la_clave_pide_sesion(api, datos):
    assert api.post("/api/v1/auth/cambiar-password",
                    json={"password_actual": CLAVE, "password_nueva": NUEVA}).status_code in (401, 403)


# --- Quién pone la marca -----------------------------------------------------------


def test_el_reset_del_superadmin_pone_la_marca(api, datos, correo):
    r = api.post(f"/api/v1/plataforma/usuarios/{datos['ids']['recep']}/restablecer-password",
                 headers=datos["h"]["super"])
    assert r.status_code == 200
    assert _usuario_db("recep@x.com").debe_cambiar_password is True


def test_la_clave_que_pone_el_admin_a_otro_es_temporal(api, datos):
    r = api.put(f"/api/v1/users/{datos['ids']['recep']}", headers=datos["h"]["admin"],
                json={"password": "Temporal123"})
    assert r.status_code == 200
    assert _usuario_db("recep@x.com").debe_cambiar_password is True


def test_la_clave_que_el_admin_se_pone_a_si_mismo_no_es_temporal(api, datos):
    r = api.put(f"/api/v1/users/{datos['ids']['admin']}", headers=datos["h"]["admin"],
                json={"password": "MiPropia123"})
    assert r.status_code == 200
    assert _usuario_db("admin@x.com").debe_cambiar_password is False


# --- Alta de taller -----------------------------------------------------------------


def _alta(api, datos, email="nuevo@x.com"):
    return api.post("/api/v1/plataforma/talleres", headers=datos["h"]["super"], json={
        "nombre": "Taller Nuevo",
        "admin": {"nombre": "Nora", "apellido": "Nueva", "email": email},
    })


def test_el_alta_de_taller_no_devuelve_la_temporal(api, datos, correo):
    r = _alta(api, datos)
    assert r.status_code == 201, r.text
    assert "password_temporal" not in r.json()
    email, _nombre, temporal = correo.await_args.args
    assert email == "nuevo@x.com"
    assert correo.await_args.kwargs["taller_nuevo"] == "Taller Nuevo"
    assert temporal not in r.text
    assert _usuario_db("nuevo@x.com").debe_cambiar_password is True

    # Con la temporal entra, pero no trabaja hasta cambiarla.
    sesion = _login(api, "nuevo@x.com", temporal)
    assert sesion.status_code == 200
    h = {"Authorization": "Bearer " + sesion.json()["access_token"]}
    assert api.get("/api/v1/users", headers=h).status_code == 403
    assert _cambiar(api, h, temporal, NUEVA).status_code == 200


def test_si_el_correo_del_alta_falla_no_se_crea_el_taller(api, datos, correo):
    correo.return_value = ResultadoEnvio("fallido", "Asunto", "SMTP caído")
    assert _alta(api, datos).status_code == 502
    assert _usuario_db("nuevo@x.com") is None
    with SessionLocal() as db:
        assert db.scalar(select(Taller).where(Taller.nombre == "Taller Nuevo")) is None


def test_en_produccion_sin_correo_configurado_el_alta_falla(api, datos, correo, monkeypatch):
    correo.return_value = ResultadoEnvio("omitido", "Asunto", "El servidor de correo no está configurado")
    monkeypatch.setattr(get_settings(), "environment", "prod")
    assert _alta(api, datos).status_code == 502
    assert _usuario_db("nuevo@x.com") is None


def test_en_desarrollo_sin_correo_la_temporal_queda_en_el_log(api, datos, correo, caplog, monkeypatch):
    monkeypatch.setattr(type(get_settings()), "es_dev_explicito", property(lambda _: True))
    correo.return_value = ResultadoEnvio("omitido", "Asunto", "El servidor de correo no está configurado")
    assert _alta(api, datos).status_code == 201
    temporal = correo.await_args.args[2]
    assert temporal in caplog.text


def test_sin_environment_explicito_la_temporal_no_va_al_log(api, datos, correo, caplog, monkeypatch):
    # Un staging sin ENVIRONMENT cae en el "dev" por defecto: no alcanza para loguear la clave.
    monkeypatch.setattr(type(get_settings()), "es_dev_explicito", property(lambda _: False))
    correo.return_value = ResultadoEnvio("omitido", "Asunto", "El servidor de correo no está configurado")
    assert _alta(api, datos).status_code == 502
    assert _usuario_db("nuevo@x.com") is None
    assert "contraseña temporal" not in caplog.text


def test_environment_dev_por_defecto_no_es_explicito(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    por_defecto = type(get_settings())(_env_file=None)
    assert por_defecto.environment == "dev"
    assert not por_defecto.es_dev_explicito
    monkeypatch.setenv("ENVIRONMENT", "dev")
    assert type(get_settings())(_env_file=None).es_dev_explicito
