"""Perfil propio: editar nombre y apellido (PATCH /auth/me) y cambiar el correo
con confirmación (POST /auth/cambiar-email/solicitar y /confirmar)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.email import ResultadoEnvio
from app.core.rate_limit import configurar_rate_limit, limiter
from app.core.security import create_access_token, create_email_change_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import AccesoSoporte, Auditoria, Cliente, Taller, Usuario
from app.models.usuario import RolUsuario

CLAVE = "Clave1234"
ME = "/api/v1/auth/me"
SOLICITAR = "/api/v1/auth/cambiar-email/solicitar"
CONFIRMAR = "/api/v1/auth/cambiar-email/confirmar"
ROLES = ("admin", "recep", "mec", "cliente", "super")


def _usuario(email: str) -> Usuario:
    with SessionLocal() as db:
        return db.scalar(select(Usuario).where(Usuario.email == email))


def _usuario_id(uid: int) -> Usuario:
    with SessionLocal() as db:
        return db.get(Usuario, uid)


def _cliente_email(cliente_id: int) -> str | None:
    with SessionLocal() as db:
        return db.get(Cliente, cliente_id).email


def _headers(uid: int, tv: int = 0) -> dict:
    return {"Authorization": "Bearer " + create_access_token(uid, token_version=tv)}


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        norte = Taller(nombre="Taller Norte")
        db.add(norte)
        db.flush()
        juan = Cliente(nombre="Juan", apellido="Perez", dni="12345678", email="juan@x.com")
        ajeno = Cliente(nombre="Ana", apellido="Norte", dni="87654321", email="ana@n.com",
                        taller_id=norte.id)
        db.add_all([juan, ajeno])
        db.flush()
        usuarios = {
            "admin": Usuario(nombre="Admin", apellido="Taller", email="admin@x.com",
                             password_hash=hash_password(CLAVE), rol=RolUsuario.administrador),
            "recep": Usuario(nombre="Rosa", apellido="Recep", email="recep@x.com",
                             password_hash=hash_password(CLAVE), rol=RolUsuario.recepcion),
            "mec": Usuario(nombre="Mario", apellido="Mec", email="mec@x.com",
                           password_hash=hash_password(CLAVE), rol=RolUsuario.mecanico),
            "cliente": Usuario(nombre="Juan", apellido="Perez", email="juan@x.com",
                               password_hash=hash_password(CLAVE), rol=RolUsuario.cliente,
                               cliente_id=juan.id),
            "super": Usuario(nombre="Super", apellido="Admin", email="super@x.com",
                             password_hash=hash_password(CLAVE), rol=RolUsuario.superadmin,
                             taller_id=None),
            "norte": Usuario(nombre="Nora", apellido="Norte", email="nora@n.com",
                             password_hash=hash_password(CLAVE), rol=RolUsuario.administrador,
                             taller_id=norte.id),
        }
        db.add_all(usuarios.values())
        db.add(AccesoSoporte(
            taller_id=1, motivo="Revisión", desde=datetime.now(timezone.utc) - timedelta(hours=1),
            hasta=datetime.now(timezone.utc) + timedelta(hours=1),
        ))
        db.commit()
        return {
            "ids": {k: u.id for k, u in usuarios.items()},
            "h": {k: _headers(u.id) for k, u in usuarios.items()},
            "juan": juan.id,
            "ajeno": ajeno.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def correo(monkeypatch):
    """Los tres correos del cambio de email, simulados: devuelve sus mocks."""
    ok = ResultadoEnvio("enviado", "Asunto")
    mocks = {
        "confirmacion": AsyncMock(return_value=ok),
        "aviso_viejo": AsyncMock(return_value=ok),
        "en_uso": AsyncMock(return_value=ok),
    }
    base = "app.api.v1.users.service."
    monkeypatch.setattr(base + "enviar_confirmacion_cambio_email", mocks["confirmacion"])
    monkeypatch.setattr(base + "enviar_aviso_cambio_email", mocks["aviso_viejo"])
    monkeypatch.setattr(base + "enviar_aviso_email_en_uso", mocks["en_uso"])
    return mocks


def _token_enviado(correo) -> str:
    enlace = correo["confirmacion"].await_args.args[2]
    return enlace.split("#token=", 1)[1]


def _solicitar(api, headers, email="nuevo@x.com", password=CLAVE):
    return api.post(SOLICITAR, headers=headers, json={"email_nuevo": email, "password_actual": password})


# --- PATCH /auth/me -----------------------------------------------------------------


@pytest.mark.parametrize("rol", ROLES)
def test_cada_rol_edita_su_nombre_y_apellido(api, datos, rol):
    r = api.patch(ME, headers=datos["h"][rol], json={"nombre": "  Nuevo ", "apellido": "Apellido"})
    assert r.status_code == 200, r.text
    assert (r.json()["nombre"], r.json()["apellido"]) == ("Nuevo", "Apellido")
    guardado = _usuario_id(datos["ids"][rol])
    assert (guardado.nombre, guardado.apellido) == ("Nuevo", "Apellido")
    assert api.get(ME, headers=datos["h"][rol]).json()["nombre"] == "Nuevo"


def test_editar_el_perfil_no_cierra_la_sesion(api, datos):
    api.patch(ME, headers=datos["h"]["admin"], json={"nombre": "Otro"})
    assert _usuario_id(datos["ids"]["admin"]).token_version == 0
    assert api.get(ME, headers=datos["h"]["admin"]).status_code == 200


def test_se_puede_editar_solo_uno_de_los_dos(api, datos):
    r = api.patch(ME, headers=datos["h"]["admin"], json={"apellido": "Solo apellido"})
    assert r.status_code == 200
    assert (r.json()["nombre"], r.json()["apellido"]) == ("Admin", "Solo apellido")


@pytest.mark.parametrize("cuerpo", [
    {},
    {"nombre": ""},
    {"nombre": "   "},
    {"apellido": "x" * 81},
    {"nombre": None},
])
def test_nombre_y_apellido_se_validan(api, datos, cuerpo):
    assert api.patch(ME, headers=datos["h"]["admin"], json=cuerpo).status_code == 422
    assert _usuario_id(datos["ids"]["admin"]).nombre == "Admin"


def test_el_limite_de_80_caracteres_es_inclusivo(api, datos):
    assert api.patch(ME, headers=datos["h"]["admin"], json={"nombre": "x" * 80}).status_code == 200


@pytest.mark.parametrize("campo,valor", [
    ("email", "otro@x.com"),
    ("rol", "superadmin"),
    ("activo", False),
    ("id", 999),
    ("cliente_id", 1),
    ("password", "Hackeada123"),
    ("token_version", 50),
    ("taller_id", 2),
])
def test_no_se_pueden_tocar_otros_campos(api, datos, campo, valor):
    r = api.patch(ME, headers=datos["h"]["recep"], json={"nombre": "Rosa", campo: valor})
    assert r.status_code == 422
    antes = _usuario_id(datos["ids"]["recep"])
    assert (antes.email, antes.rol, antes.activo, antes.token_version) == (
        "recep@x.com", RolUsuario.recepcion, True, 0)


def test_solo_modifica_al_usuario_autenticado(api, datos):
    # Aunque se mande un id, el esquema lo rechaza; y el cambio cae en quien tiene el token.
    api.patch(ME, headers=datos["h"]["recep"], json={"nombre": "Cambiada"})
    assert _usuario_id(datos["ids"]["admin"]).nombre == "Admin"
    assert _usuario_id(datos["ids"]["norte"]).nombre == "Nora"
    assert _usuario_id(datos["ids"]["recep"]).nombre == "Cambiada"


def test_sin_token_no_edita(api, datos):
    assert api.patch(ME, json={"nombre": "X"}).status_code in (401, 403)


def test_el_cambio_de_perfil_queda_en_la_auditoria(api, datos):
    api.patch(ME, headers=datos["h"]["recep"], json={"nombre": "Auditada"})
    with SessionLocal() as db:
        fila = db.scalar(select(Auditoria).where(Auditoria.metodo == "PATCH", Auditoria.ruta == ME))
    assert fila is not None
    assert (fila.usuario_id, fila.estado_http, fila.entidad) == (datos["ids"]["recep"], 200, "auth")


def test_en_modo_soporte_no_se_edita_el_perfil(api, datos):
    # El superadmin con el header de soporte es de solo lectura: política existente.
    r = api.patch(ME, headers={**datos["h"]["super"], "X-Taller-Soporte": "1"}, json={"nombre": "Soporte"})
    assert r.status_code == 403
    assert r.json()["codigo"] == "soporte_solo_lectura"
    assert _usuario_id(datos["ids"]["super"]).nombre == "Super"


def test_con_clave_temporal_no_se_edita_el_perfil(api, datos):
    with SessionLocal() as db:
        db.get(Usuario, datos["ids"]["recep"]).debe_cambiar_password = True
        db.commit()
    assert api.patch(ME, headers=datos["h"]["recep"], json={"nombre": "X"}).status_code == 403


# --- Cambio de correo: paso 1 -------------------------------------------------------


@pytest.mark.parametrize("rol", ROLES)
def test_solicitar_manda_el_enlace_al_correo_nuevo_y_avisa_al_viejo(api, datos, correo, rol):
    r = _solicitar(api, datos["h"][rol])
    assert r.status_code == 200, r.text
    correo["confirmacion"].assert_awaited_once()
    destino, _nombre, enlace, minutos = correo["confirmacion"].await_args.args
    assert destino == "nuevo@x.com" and minutos == 60
    # Token en el fragmento (#), no en la query: no llega al servidor.
    assert "/confirmar-email#token=" in enlace and "?" not in enlace
    correo["aviso_viejo"].assert_awaited_once()
    viejo, _n, nuevo = correo["aviso_viejo"].await_args.args
    assert nuevo == "nuevo@x.com" and viejo == _usuario_id(datos["ids"][rol]).email
    correo["en_uso"].assert_not_awaited()


def test_antes_de_confirmar_el_correo_viejo_sigue_valido(api, datos, correo):
    _solicitar(api, datos["h"]["recep"])
    assert _usuario_id(datos["ids"]["recep"]).email == "recep@x.com"
    assert api.post("/api/v1/auth/login", json={"email": "recep@x.com", "password": CLAVE}).status_code == 200
    assert api.post("/api/v1/auth/login", json={"email": "nuevo@x.com", "password": CLAVE}).status_code == 401


def test_solicitar_pide_la_contrasena_actual(api, datos, correo):
    r = _solicitar(api, datos["h"]["recep"], password="Equivocada1")
    assert r.status_code == 400
    correo["confirmacion"].assert_not_awaited()
    correo["aviso_viejo"].assert_not_awaited()


def test_solicitar_el_mismo_correo_se_rechaza(api, datos, correo):
    assert _solicitar(api, datos["h"]["recep"], email="RECEP@x.com").status_code == 400
    correo["confirmacion"].assert_not_awaited()


def test_correo_tomado_responde_igual_y_avisa_a_su_dueno(api, datos, correo):
    libre = _solicitar(api, datos["h"]["recep"], email="libre@x.com")
    tomado = _solicitar(api, datos["h"]["recep"], email="admin@x.com")
    # Misma respuesta: no delata qué cuentas existen. También con otro taller.
    assert (tomado.status_code, tomado.json()) == (libre.status_code, libre.json())
    assert _solicitar(api, datos["h"]["recep"], email="nora@n.com").json() == libre.json()
    # Al correo ocupado va el aviso, nunca un enlace de confirmación.
    assert correo["en_uso"].await_args_list[0].args == ("admin@x.com",)
    assert correo["confirmacion"].await_count == 1
    # Y el correo del usuario sigue avisándose en ambos casos (misma cantidad de envíos).
    assert correo["aviso_viejo"].await_count == 3


def test_solicitar_sin_proveedor_en_produccion_da_502(api, datos, monkeypatch):
    monkeypatch.setattr(get_settings(), "environment", "prod")
    r = _solicitar(api, datos["h"]["recep"])
    assert r.status_code == 502
    assert _usuario_id(datos["ids"]["recep"]).email == "recep@x.com"


def test_solicitar_sin_proveedor_en_desarrollo_loguea_el_enlace(api, datos, caplog, monkeypatch):
    monkeypatch.setattr(type(get_settings()), "es_dev_explicito", property(lambda _: True))
    with caplog.at_level("WARNING"):
        r = _solicitar(api, datos["h"]["recep"])
    assert r.status_code == 200
    assert "/confirmar-email#token=" in caplog.text


def test_sin_environment_explicito_el_enlace_no_va_al_log(api, datos, caplog, monkeypatch):
    # Un staging sin ENVIRONMENT cae en el "dev" por defecto: no alcanza para loguear el enlace.
    monkeypatch.setattr(type(get_settings()), "es_dev_explicito", property(lambda _: False))
    with caplog.at_level("WARNING"):
        r = _solicitar(api, datos["h"]["recep"])
    assert r.status_code == 502
    assert "#token=" not in caplog.text


def test_si_falla_el_envio_al_correo_nuevo_da_502_sin_cambios(api, datos, correo):
    correo["confirmacion"].return_value = ResultadoEnvio("fallido", "Asunto", "SMTP caído")
    assert _solicitar(api, datos["h"]["recep"]).status_code == 502
    correo["aviso_viejo"].assert_not_awaited()


def test_si_falla_el_aviso_al_correo_viejo_el_tramite_sigue(api, datos, correo):
    correo["aviso_viejo"].return_value = ResultadoEnvio("fallido", "Asunto", "SMTP caído")
    assert _solicitar(api, datos["h"]["recep"]).status_code == 200


def test_solicitar_requiere_sesion_y_no_anda_en_modo_soporte(api, datos, correo):
    sin_sesion = api.post(SOLICITAR, json={"email_nuevo": "n@x.com", "password_actual": CLAVE})
    assert sin_sesion.status_code in (401, 403)
    r = _solicitar(api, {**datos["h"]["super"], "X-Taller-Soporte": "1"})
    assert r.status_code == 403
    correo["confirmacion"].assert_not_awaited()


# --- Cambio de correo: paso 2 -------------------------------------------------------


def _confirmar(api, token):
    return api.post(CONFIRMAR, json={"token": token})


@pytest.mark.parametrize("rol", ROLES)
def test_confirmar_cambia_el_correo_y_cierra_las_sesiones(api, datos, correo, rol):
    _solicitar(api, datos["h"][rol])
    r = _confirmar(api, _token_enviado(correo))
    assert r.status_code == 200, r.text
    user = _usuario_id(datos["ids"][rol])
    assert user.email == "nuevo@x.com" and user.token_version == 1
    # La sesión anterior ya no sirve y el login anda con el correo nuevo.
    assert api.get(ME, headers=datos["h"][rol]).status_code == 401
    assert api.post("/api/v1/auth/login", json={"email": "nuevo@x.com", "password": CLAVE}).status_code == 200


def test_confirmar_queda_en_la_auditoria(api, datos, correo):
    _solicitar(api, datos["h"]["recep"])
    _confirmar(api, _token_enviado(correo))
    with SessionLocal() as db:
        fila = db.scalar(select(Auditoria).where(Auditoria.ruta == CONFIRMAR))
    assert fila is not None and fila.estado_http == 200


def test_el_enlace_se_usa_una_sola_vez(api, datos, correo):
    _solicitar(api, datos["h"]["recep"])
    token = _token_enviado(correo)
    assert _confirmar(api, token).status_code == 200
    segunda = _confirmar(api, token)
    assert segunda.status_code == 400
    assert _usuario_id(datos["ids"]["recep"]).token_version == 1


def test_un_enlace_anterior_muere_al_confirmar_otro(api, datos, correo):
    _solicitar(api, datos["h"]["recep"], email="uno@x.com")
    primero = _token_enviado(correo)
    _solicitar(api, datos["h"]["recep"], email="dos@x.com")
    segundo = _token_enviado(correo)
    assert _confirmar(api, segundo).status_code == 200
    assert _confirmar(api, primero).status_code == 400
    assert _usuario_id(datos["ids"]["recep"]).email == "dos@x.com"


def test_el_enlace_vencido_no_sirve(api, datos):
    vencido = jwt.encode(
        {"sub": str(datos["ids"]["recep"]), "email_nuevo": "nuevo@x.com", "tv": 0,
         "proposito": "cambiar_email", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        get_settings().jwt_secret_key, algorithm=get_settings().jwt_algorithm,
    )
    assert _confirmar(api, vencido).status_code == 400
    assert _usuario_id(datos["ids"]["recep"]).email == "recep@x.com"


def test_tokens_de_otro_proposito_no_sirven(api, datos):
    sesion = create_access_token(datos["ids"]["recep"])
    assert _confirmar(api, sesion).status_code == 400
    assert _confirmar(api, "basura" * 5).status_code == 400
    # Y el token del cambio de correo no sirve como sesión.
    token = create_email_change_token(datos["ids"]["recep"], "nuevo@x.com", 0)
    assert api.get(ME, headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_el_enlace_es_del_usuario_que_lo_pidio(api, datos, correo):
    # Un token con el sub de otro usuario cambia a ESE usuario, nunca al que lo usa; y
    # uno firmado para el usuario A no se puede reaprovechar con la versión de B.
    _solicitar(api, datos["h"]["recep"])
    token = _token_enviado(correo)
    assert _confirmar(api, token).status_code == 200
    assert _usuario_id(datos["ids"]["admin"]).email == "admin@x.com"
    assert _usuario_id(datos["ids"]["mec"]).email == "mec@x.com"
    # Token de otro usuario con una versión que no es la suya: inválido.
    ajeno = create_email_change_token(datos["ids"]["admin"], "robado@x.com", 7)
    assert _confirmar(api, ajeno).status_code == 400
    assert _usuario_id(datos["ids"]["admin"]).email == "admin@x.com"


def test_correo_tomado_entre_la_solicitud_y_la_confirmacion(api, datos, correo):
    _solicitar(api, datos["h"]["recep"], email="carrera@x.com")
    token = _token_enviado(correo)
    with SessionLocal() as db:
        db.add(Usuario(nombre="Otro", apellido="Usuario", email="carrera@x.com",
                       password_hash=hash_password(CLAVE), rol=RolUsuario.mecanico))
        db.commit()
    r = _confirmar(api, token)
    assert r.status_code == 409
    user = _usuario_id(datos["ids"]["recep"])
    assert user.email == "recep@x.com" and user.token_version == 0


def test_usuario_deshabilitado_no_confirma(api, datos, correo):
    _solicitar(api, datos["h"]["recep"])
    token = _token_enviado(correo)
    with SessionLocal() as db:
        db.get(Usuario, datos["ids"]["recep"]).activo = False
        db.commit()
    assert _confirmar(api, token).status_code == 400


# --- Cliente del portal -------------------------------------------------------------


def test_el_cliente_del_portal_mantiene_su_ficha_con_el_mismo_correo(api, datos, correo):
    assert _cliente_email(datos["juan"]) == "juan@x.com"
    _solicitar(api, datos["h"]["cliente"], email="juan.nuevo@x.com")
    # Antes de confirmar, la ficha no cambia.
    assert _cliente_email(datos["juan"]) == "juan@x.com"
    assert _confirmar(api, _token_enviado(correo)).status_code == 200
    assert _cliente_email(datos["juan"]) == "juan.nuevo@x.com"
    assert _usuario_id(datos["ids"]["cliente"]).email == "juan.nuevo@x.com"


def test_el_cambio_del_cliente_no_toca_fichas_de_otro_taller(api, datos, correo):
    _solicitar(api, datos["h"]["cliente"], email="juan.nuevo@x.com")
    _confirmar(api, _token_enviado(correo))
    assert _cliente_email(datos["ajeno"]) == "ana@n.com"


def test_ficha_de_otro_taller_no_se_toca_aunque_el_usuario_apunte_a_ella(api, datos, correo):
    # Dato inconsistente: un usuario del taller 1 apuntando a la ficha del taller Norte.
    with SessionLocal() as db:
        db.query(Usuario).filter(Usuario.id == datos["ids"]["cliente"]).update(
            {"cliente_id": datos["ajeno"]}
        )
        db.commit()
    token = create_email_change_token(datos["ids"]["cliente"], "x@x.com", 0)
    assert _confirmar(api, token).status_code == 200
    assert _cliente_email(datos["ajeno"]) == "ana@n.com"


def test_el_personal_no_toca_ninguna_ficha_de_cliente(api, datos, correo):
    _solicitar(api, datos["h"]["admin"], email="admin.nuevo@x.com")
    _confirmar(api, _token_enviado(correo))
    assert _cliente_email(datos["juan"]) == "juan@x.com"


# --- Rate limit ---------------------------------------------------------------------


@pytest.fixture
def limiter_activo(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    estado_previo = limiter.enabled
    configurar_rate_limit(app)
    limiter.reset()
    yield
    limiter.reset()
    limiter.enabled = estado_previo


def test_solicitar_tiene_limite_por_usuario(api, datos, correo, limiter_activo):
    codigos = [_solicitar(api, datos["h"]["recep"], email=f"n{i}@x.com").status_code for i in range(4)]
    assert codigos == [200, 200, 200, 429]
    # Otro usuario desde la misma IP no queda frenado por el de recep (el de IP es más alto).
    assert _solicitar(api, datos["h"]["mec"], email="m@x.com").status_code == 200


def test_solicitar_tiene_limite_por_ip(api, datos, correo, limiter_activo):
    # Un usuario distinto por pedido: no salta el límite por usuario pero sí el de la IP.
    pedidos = ["recep", "mec", "admin", "cliente", "super", "norte"]
    codigos = []
    for i in range(11):
        rol = pedidos[i % len(pedidos)]
        # token_version 0 y límites por usuario de 3/hora: nunca más de 2 por usuario.
        codigos.append(_solicitar(api, datos["h"][rol], email=f"ip{i}@x.com").status_code)
    assert codigos[:10] == [200] * 10
    assert codigos[10] == 429


def test_confirmar_tiene_limite_por_ip(api, datos, limiter_activo):
    codigos = [_confirmar(api, "token-invalido-" + str(i)).status_code for i in range(11)]
    assert codigos[:10] == [400] * 10 and codigos[10] == 429


# --- Sesiones: cerrar en todos los dispositivos -------------------------------------


def test_logout_invalida_todas_las_sesiones_del_usuario(api, datos):
    # Dos "dispositivos": dos JWT del mismo usuario con la misma versión.
    otro_dispositivo = _headers(datos["ids"]["recep"])
    assert api.post("/api/v1/auth/logout", headers=datos["h"]["recep"]).status_code == 200
    assert api.get(ME, headers=datos["h"]["recep"]).status_code == 401
    assert api.get(ME, headers=otro_dispositivo).status_code == 401
    # Las sesiones de otras personas no se tocan.
    assert api.get(ME, headers=datos["h"]["admin"]).status_code == 200
