"""Middleware de auditoría (T13): no bloquea el event loop, audita las
requests que terminan en error y guarda el estado que recibe el cliente.
"""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.auditoria import AuditoriaMiddleware
from app.core.enmascarado import SOPORTE_SIN_DESCARGAS
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import AccesoSoporte, Auditoria, Usuario
from app.models.usuario import RolUsuario

RUTA_500 = "/api/v1/prueba-auditoria/explota"


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(
            nombre="Admin", apellido="Uno", email="admin1@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.administrador, taller_id=1,
        )
        superadmin = Usuario(
            nombre="Super", apellido="Admin", email="super@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.superadmin,
        )
        db.add_all([admin, superadmin])
        db.add(AccesoSoporte(
            taller_id=1,
            desde=datetime.now(timezone.utc) - timedelta(minutes=1),
            hasta=datetime.now(timezone.utc) + timedelta(hours=4),
        ))
        db.commit()
        return {
            "admin": {"Authorization": "Bearer " + create_access_token(admin.id)},
            "soporte": {
                "Authorization": "Bearer " + create_access_token(superadmin.id),
                "X-Taller-Soporte": "1",
            },
        }


@pytest.fixture
def api():
    with TestClient(app, raise_server_exceptions=False) as cliente:
        yield cliente


@pytest.fixture
def ruta_que_explota():
    def explota():
        raise RuntimeError("falla inesperada")

    app.router.add_api_route(RUTA_500, explota, methods=["POST"])
    yield RUTA_500
    app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", None) != RUTA_500]


def _filas(**filtros) -> list[Auditoria]:
    with SessionLocal() as db:
        stmt = select(Auditoria)
        for campo, valor in filtros.items():
            stmt = stmt.where(getattr(Auditoria, campo) == valor)
        return list(db.scalars(stmt.order_by(Auditoria.id)).all())


def test_una_request_que_explota_queda_auditada_con_500(api, datos, ruta_que_explota):
    r = api.post(ruta_que_explota, headers=datos["admin"])
    assert r.status_code == 500
    filas = _filas(ruta=ruta_que_explota)
    assert len(filas) == 1
    assert filas[0].estado_http == 500
    assert filas[0].usuario_email is None or filas[0].usuario_email == "admin1@x.com"
    assert filas[0].taller_id == 1


def test_la_descarga_bloqueada_en_soporte_se_audita_con_403(api, datos):
    r = api.get("/api/v1/taller/respaldo", headers=datos["soporte"])
    assert r.status_code == 403
    assert r.json()["codigo"] == SOPORTE_SIN_DESCARGAS
    filas = _filas(ruta="/api/v1/taller/respaldo")
    assert len(filas) == 1
    assert filas[0].estado_http == 403
    assert filas[0].soporte is True
    assert filas[0].taller_id == 1


def test_una_lectura_de_soporte_normal_sigue_con_200(api, datos):
    assert api.get("/api/v1/clientes", headers=datos["soporte"]).status_code == 200
    filas = _filas(ruta="/api/v1/clientes", soporte=True)
    assert [f.estado_http for f in filas] == [200]


def test_la_auditoria_no_corre_en_el_hilo_del_event_loop(api, datos, monkeypatch):
    hilos = []
    original = AuditoriaMiddleware._registrar

    def espiar(self, *args, **kwargs):
        try:
            asyncio.get_running_loop()
            hilos.append("event loop")
        except RuntimeError:
            hilos.append("worker")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(AuditoriaMiddleware, "_registrar", espiar)
    r = api.post(
        "/api/v1/clientes", headers=datos["admin"],
        json={"nombre": "Ana", "apellido": "Uno", "dni": "30111222"},
    )
    assert r.status_code == 201, r.text
    assert hilos == ["worker"]
    assert [f.estado_http for f in _filas(ruta="/api/v1/clientes")] == [201]


def test_si_falla_el_registro_la_respuesta_no_cambia(api, datos, monkeypatch):
    def roto(*_a, **_k):
        raise RuntimeError("base caída")

    monkeypatch.setattr("app.core.auditoria.SessionLocal", roto)
    r = api.post(
        "/api/v1/clientes", headers=datos["admin"],
        json={"nombre": "Ana", "apellido": "Uno", "dni": "30111222"},
    )
    assert r.status_code == 201
