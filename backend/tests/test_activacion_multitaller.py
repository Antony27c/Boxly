"""La cuenta del cliente se crea en SU taller, aunque /auth/activacion y el
login corran sin contexto de taller (antes caía siempre en el taller principal:
el admin del taller 1 la veía y el cliente veía su portal vacío)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import create_access_token, create_invitation_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, TallerAjenoError, engine
from app.main import app
from app.models import Cliente, Taller, Usuario, Vehiculo
from app.models.taller import TALLER_PRINCIPAL_ID
from app.models.usuario import RolUsuario

CLAVE = "Clave1234"


def _admin(email: str, taller_id: int) -> Usuario:
    return Usuario(nombre="Admin", apellido="Taller", email=email, password_hash=hash_password("x"),
                   rol=RolUsuario.administrador, taller_id=taller_id)


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        taller_2 = Taller(nombre="Taller Dos", estado="activo")
        db.add(taller_2)
        db.flush()
        admin_1 = _admin("admin1@x.com", TALLER_PRINCIPAL_ID)
        admin_2 = _admin("admin2@x.com", taller_2.id)
        juan = Cliente(nombre="Juan", apellido="Perez", dni="12345678", email="juan@x.com",
                       taller_id=taller_2.id)
        db.add_all([admin_1, admin_2, juan])
        db.flush()
        db.add(Vehiculo(cliente_id=juan.id, patente="AB123CD", marca="Fiat", modelo="Uno",
                        taller_id=taller_2.id))
        db.commit()
        return {
            "taller_2": taller_2.id,
            "juan": juan.id,
            "admin_1": {"Authorization": "Bearer " + create_access_token(admin_1.id)},
            "admin_2": {"Authorization": "Bearer " + create_access_token(admin_2.id)},
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _usuario(email: str) -> Usuario | None:
    with SessionLocal() as db:
        return db.scalar(select(Usuario).where(Usuario.email == email))


def _emails_de_users(api, headers) -> set[str]:
    r = api.get("/api/v1/users", headers=headers)
    assert r.status_code == 200
    return {u["email"] for u in r.json()}


def _verificar_cuenta_en_taller_2(api, datos, token_cliente: str) -> None:
    assert _usuario("juan@x.com").taller_id == datos["taller_2"]
    assert "juan@x.com" not in _emails_de_users(api, datos["admin_1"])
    assert "juan@x.com" in _emails_de_users(api, datos["admin_2"])
    portal = api.get("/api/v1/mis-vehiculos", headers={"Authorization": f"Bearer {token_cliente}"})
    assert portal.status_code == 200
    assert [v["patente"] for v in portal.json()] == ["AB123CD"]


def test_activar_la_invitacion_crea_la_cuenta_en_el_taller_del_cliente(api, datos):
    token = create_invitation_token(datos["juan"], "juan@x.com")
    r = api.post("/api/v1/auth/activacion",
                 json={"token": token, "password": CLAVE, "confirmo_datos": True})
    assert r.status_code == 201
    _verificar_cuenta_en_taller_2(api, datos, r.json()["access_token"])


def test_entrar_con_el_dni_crea_la_cuenta_en_el_taller_del_cliente(api, datos, monkeypatch):
    monkeypatch.setattr(get_settings(), "cliente_password_dni", True)
    r = api.post("/api/v1/auth/login", json={"email": "juan@x.com", "password": "12345678"})
    assert r.status_code == 200
    _verificar_cuenta_en_taller_2(api, datos, r.json()["access_token"])


def _cliente(db, taller_id: int, dni: str, email: str = "dup@x.com") -> None:
    db.add(Cliente(nombre="Dup", apellido="Licado", dni=dni, email=email, taller_id=taller_id))


def test_mismo_correo_en_dos_talleres_el_dni_decide_el_taller(api, datos, monkeypatch):
    monkeypatch.setattr(get_settings(), "cliente_password_dni", True)
    with SessionLocal() as db:
        _cliente(db, TALLER_PRINCIPAL_ID, "11111111")
        _cliente(db, datos["taller_2"], "22222222")
        db.commit()
    r = api.post("/api/v1/auth/login", json={"email": "dup@x.com", "password": "22222222"})
    assert r.status_code == 200
    assert _usuario("dup@x.com").taller_id == datos["taller_2"]


def test_mismo_correo_y_dni_en_dos_talleres_no_crea_ninguna_cuenta(api, datos, monkeypatch):
    # No hay forma de saber de qué taller es: antes se tomaba el primero que apareciera.
    monkeypatch.setattr(get_settings(), "cliente_password_dni", True)
    with SessionLocal() as db:
        _cliente(db, TALLER_PRINCIPAL_ID, "33333333")
        _cliente(db, datos["taller_2"], "33333333")
        db.commit()
    r = api.post("/api/v1/auth/login", json={"email": "dup@x.com", "password": "33333333"})
    assert r.status_code == 401
    assert _usuario("dup@x.com") is None


def test_la_guardia_no_deja_vincular_un_usuario_a_un_cliente_de_otro_taller(datos):
    with SessionLocal() as db:
        db.add(Usuario(nombre="Juan", apellido="Perez", email="juan@x.com", password_hash="x",
                       rol=RolUsuario.cliente, cliente_id=datos["juan"],
                       taller_id=TALLER_PRINCIPAL_ID))
        with pytest.raises(TallerAjenoError):
            db.commit()


def test_sin_contexto_el_usuario_del_cliente_toma_el_taller_del_cliente(datos):
    with SessionLocal() as db:
        db.add(Usuario(nombre="Juan", apellido="Perez", email="juan@x.com", password_hash="x",
                       rol=RolUsuario.cliente, cliente_id=datos["juan"]))
        db.commit()
    assert _usuario("juan@x.com").taller_id == datos["taller_2"]
