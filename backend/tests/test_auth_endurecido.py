"""Auth y cuentas endurecidas: logout en el servidor, invitación fuera de la
URL y de un solo uso, reset del superadmin sin ver la clave, límite de
intentos por cuenta y scripts que no corren con claves débiles en producción."""

import sys
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.email import ResultadoEnvio
from app.core.rate_limit import (
    configurar_rate_limit,
    intentos_cambio_password,
    intentos_login,
    limiter,
)
from app.core.security import create_access_token, create_invitation_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Usuario
from app.models.usuario import RolUsuario

CLAVE = "Clave1234"


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(nombre="Admin", apellido="Taller", email="admin@x.com",
                        password_hash=hash_password(CLAVE), rol=RolUsuario.administrador)
        superadmin = Usuario(nombre="Super", apellido="Admin", email="super@x.com",
                             password_hash=hash_password(CLAVE), rol=RolUsuario.superadmin,
                             taller_id=None)
        juan = Cliente(nombre="Juan", apellido="Perez", dni="12345678", email="juan@x.com")
        db.add_all([admin, superadmin, juan])
        db.commit()
        return {
            "admin": admin.id,
            "juan": juan.id,
            "superadmin": {"Authorization": "Bearer " + create_access_token(superadmin.id)},
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def limiter_activo(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    estado_previo = limiter.enabled
    configurar_rate_limit(app)
    limiter.reset()
    yield
    limiter.reset()
    limiter.enabled = estado_previo


def _login(api, email, password):
    return api.post("/api/v1/auth/login", json={"email": email, "password": password})


def _usuario(email: str) -> Usuario | None:
    with SessionLocal() as db:
        return db.scalar(select(Usuario).where(Usuario.email == email))


# --- 1. Logout ------------------------------------------------------------------


def test_logout_invalida_el_token_en_el_servidor(api, datos):
    token = _login(api, "admin@x.com", CLAVE).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    assert api.get("/api/v1/auth/me", headers=h).status_code == 200

    assert api.post("/api/v1/auth/logout", headers=h).status_code == 200
    assert api.get("/api/v1/auth/me", headers=h).status_code == 401
    # La contraseña sigue sirviendo: solo se cerró la sesión.
    assert _login(api, "admin@x.com", CLAVE).status_code == 200


def test_logout_sin_token_valido_da_401(api, datos):
    assert api.post("/api/v1/auth/logout").status_code in (401, 403)
    assert api.post("/api/v1/auth/logout", headers={"Authorization": "Bearer roto"}).status_code == 401


# --- 2. Invitación ---------------------------------------------------------------


def test_los_datos_de_la_invitacion_se_piden_con_el_token_en_el_cuerpo(api, datos):
    token = create_invitation_token(datos["juan"], "juan@x.com")
    r = api.post("/api/v1/auth/activacion/info", json={"token": token})
    assert r.status_code == 200 and r.json()["email"] == "juan@x.com"


def test_la_invitacion_no_sirve_dos_veces(api, datos):
    token = create_invitation_token(datos["juan"], "juan@x.com")
    cuerpo = {"token": token, "password": CLAVE, "confirmo_datos": True}
    assert api.post("/api/v1/auth/activacion", json=cuerpo).status_code == 201
    otra = {**cuerpo, "password": "OtraClave99"}
    assert api.post("/api/v1/auth/activacion", json=otra).status_code == 409
    assert api.post("/api/v1/auth/activacion/info", json={"token": token}).status_code == 409
    # La segunda vez no pisó la contraseña elegida en la primera.
    assert _login(api, "juan@x.com", CLAVE).status_code == 200
    assert _login(api, "juan@x.com", "OtraClave99").status_code == 401


def test_el_enlace_del_correo_lleva_el_token_en_el_fragmento(api, datos, monkeypatch):
    envio = AsyncMock(return_value=ResultadoEnvio("enviado", "Activá tu cuenta de Boxly"))
    monkeypatch.setattr("app.api.v1.clientes.service.enviar_invitacion_portal", envio)
    admin = {"Authorization": "Bearer " + create_access_token(datos["admin"])}
    assert api.post(f"/api/v1/clientes/{datos['juan']}/invitacion", headers=admin).status_code == 200
    enlace = envio.await_args.args[2]
    assert "/activar#token=" in enlace and "?token=" not in enlace


# --- 3. Reset del superadmin ------------------------------------------------------


@pytest.fixture
def correo_reset(monkeypatch):
    mock = AsyncMock(return_value=ResultadoEnvio("enviado", "Tu contraseña temporal de Boxly"))
    monkeypatch.setattr("app.api.v1.plataforma_talleres.service.enviar_password_temporal", mock)
    return mock


def _restablecer(api, datos):
    return api.post(
        f"/api/v1/plataforma/usuarios/{datos['admin']}/restablecer-password",
        headers=datos["superadmin"],
    )


def test_el_reset_manda_la_temporal_al_usuario_y_no_al_superadmin(api, datos, correo_reset):
    r = _restablecer(api, datos)
    assert r.status_code == 200, r.text
    assert "password_temporal" not in r.json()
    email, _nombre, temporal = correo_reset.await_args.args
    assert email == "admin@x.com"
    assert temporal not in r.text
    assert _login(api, "admin@x.com", temporal).status_code == 200
    assert _login(api, "admin@x.com", CLAVE).status_code == 401


def test_si_el_correo_no_sale_la_clave_no_cambia(api, datos, correo_reset):
    correo_reset.return_value = ResultadoEnvio("fallido", "Asunto", "SMTP caído")
    version = _usuario("admin@x.com").token_version
    assert _restablecer(api, datos).status_code == 502
    assert _usuario("admin@x.com").token_version == version
    assert _login(api, "admin@x.com", CLAVE).status_code == 200


# --- 4. Límite de intentos por cuenta ---------------------------------------------


def _desde(ip: str) -> TestClient:
    return TestClient(app, client=(ip, 50000))


def _otro_usuario(email="otro@x.com"):
    with SessionLocal() as db:
        db.add(Usuario(nombre="Otro", apellido="Admin", email=email,
                       password_hash=hash_password(CLAVE), rol=RolUsuario.recepcion))
        db.commit()


def test_el_login_se_frena_por_email_desde_la_misma_ip(datos, limiter_activo):
    # Por HTTP el sexto intento desde la misma IP ya lo corta slowapi (5/minuto),
    # así que el contador por (correo, IP) se prueba directo.
    for _ in range(intentos_login.MAXIMO):
        intentos_login.registrar_fallo("Admin@x.com", "10.0.0.1")
    assert intentos_login.bloqueado("admin@x.com", "10.0.0.1")
    assert not intentos_login.bloqueado("admin@x.com", "10.0.0.2")
    assert not intentos_login.bloqueado("otro@x.com", "10.0.0.1")


def test_cinco_claves_malas_desde_otra_ip_no_traban_la_cuenta(datos, limiter_activo):
    for _ in range(intentos_login.MAXIMO):
        _login(_desde("10.0.0.9"), "admin@x.com", "mala-clave1")
    assert _login(_desde("10.0.1.1"), "admin@x.com", CLAVE).status_code == 200


def test_el_tope_por_cuenta_frena_la_fuerza_bruta_repartida(datos, limiter_activo):
    # Cada intento sale de otra IP: ni el límite por IP ni el de (correo, IP) lo frenan.
    for n in range(intentos_login.MAXIMO_POR_CUENTA):
        assert _login(_desde(f"10.0.9.{n}"), "admin@x.com", "mala-clave1").status_code == 401
    assert _login(_desde("10.0.1.1"), "admin@x.com", CLAVE).status_code == 429
    _otro_usuario()
    assert _login(_desde("10.0.1.2"), "otro@x.com", CLAVE).status_code == 200


def test_un_login_correcto_limpia_los_intentos(datos, limiter_activo):
    for n in range(intentos_login.MAXIMO - 1):
        _login(_desde(f"10.0.2.{n}"), "admin@x.com", "mala-clave1")
    assert _login(_desde("10.0.3.1"), "admin@x.com", CLAVE).status_code == 200
    for n in range(intentos_login.MAXIMO - 1):
        assert _login(_desde(f"10.0.4.{n}"), "admin@x.com", "mala-clave1").status_code == 401


def test_un_correo_inexistente_tambien_se_frena(datos, limiter_activo):
    # Si no se frenara, el 429 delataría qué correos existen.
    for n in range(intentos_login.MAXIMO_POR_CUENTA):
        _login(_desde(f"10.0.5.{n}"), "nadie@x.com", "mala-clave1")
    assert _login(_desde("10.0.6.1"), "nadie@x.com", "mala-clave1").status_code == 429


def test_los_intentos_comparten_el_almacenamiento_del_limiter(datos, limiter_activo):
    # Con REDIS_URL es Redis (compartido entre workers); limiter.reset() limpia ambos.
    for n in range(intentos_login.MAXIMO_POR_CUENTA):
        _login(_desde(f"10.0.7.{n}"), "admin@x.com", "mala-clave1")
    limiter.reset()
    assert _login(_desde("10.0.8.1"), "admin@x.com", CLAVE).status_code == 200


def _cambiar(ip, token, actual, nueva="OtraClave99"):
    return _desde(ip).post(
        "/api/v1/auth/cambiar-password",
        json={"password_actual": actual, "password_nueva": nueva},
        headers={"Authorization": "Bearer " + token},
    )


def test_cambiar_password_se_frena_por_usuario_aunque_cambie_la_ip(datos, limiter_activo):
    token = create_access_token(datos["admin"])
    for n in range(intentos_cambio_password.maximo):
        assert _cambiar(f"10.1.0.{n}", token, "mala-clave1").status_code == 400
    r = _cambiar("10.1.1.1", token, CLAVE)
    assert r.status_code == 429
    assert "contraseña actual" in r.json()["detail"]
    assert _login(_desde("10.1.1.2"), "admin@x.com", CLAVE).status_code == 200


def test_un_cambio_correcto_limpia_los_intentos(datos, limiter_activo):
    token = create_access_token(datos["admin"])
    for n in range(intentos_cambio_password.maximo - 1):
        _cambiar(f"10.1.2.{n}", token, "mala-clave1")
    r = _cambiar("10.1.3.1", token, CLAVE)
    assert r.status_code == 200
    token = r.json()["access_token"]
    for n in range(intentos_cambio_password.maximo - 1):
        assert _cambiar(f"10.1.4.{n}", token, "mala-clave1").status_code == 400


def test_pedir_el_cambio_de_correo_comparte_el_contador_de_la_clave_actual(datos, limiter_activo):
    # Un token robado no suma intentos probando la clave por cada ruta: cambiar-password
    # y cambiar-email/solicitar cuentan contra el mismo tope por usuario.
    token = create_access_token(datos["admin"])
    headers = {"Authorization": "Bearer " + token}
    for n in range(intentos_cambio_password.maximo):
        assert _cambiar(f"10.1.5.{n}", token, "mala-clave1").status_code == 400
    r = _desde("10.1.6.1").post(
        "/api/v1/auth/cambiar-email/solicitar",
        json={"email_nuevo": "nuevo@x.com", "password_actual": CLAVE},
        headers=headers,
    )
    assert r.status_code == 429
    assert "contraseña actual" in r.json()["detail"]


# --- 5. Scripts -------------------------------------------------------------------


@pytest.fixture
def en_produccion(monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "prod")


def test_seed_demo_no_corre_en_produccion(datos, en_produccion):
    from scripts import seed_demo

    assert seed_demo.main() == 1
    assert _usuario("superadmin@boxly.com") is None


@pytest.mark.parametrize("clave", ["cambiar-esta-clave", "Admin123", "corta12abc", "solamenteletras"])
def test_create_admin_rechaza_claves_debiles_en_produccion(datos, en_produccion, monkeypatch, clave):
    from scripts import create_admin

    monkeypatch.setattr(sys, "argv", ["create_admin"])
    monkeypatch.setenv("BOXLY_ADMIN_EMAIL", "nuevo@x.com")
    monkeypatch.setenv("BOXLY_ADMIN_PASSWORD", clave)
    assert create_admin.main() == 1
    assert _usuario("nuevo@x.com") is None


def test_create_admin_acepta_una_clave_fuerte_en_produccion(datos, en_produccion, monkeypatch):
    from scripts import create_admin

    monkeypatch.setattr(sys, "argv", ["create_admin"])
    monkeypatch.setenv("BOXLY_ADMIN_EMAIL", "nuevo@x.com")
    monkeypatch.setenv("BOXLY_ADMIN_PASSWORD", "UnaClaveLarga2026")
    assert create_admin.main() == 0
    assert _usuario("nuevo@x.com") is not None
