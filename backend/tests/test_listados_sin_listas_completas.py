"""T21: los listados de clientes y vehículos traen lo que las pantallas
necesitaban bajar completo: la cantidad de vehículos de cada cliente, el
nombre del dueño de cada vehículo y la búsqueda de vehículos por dueño."""
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Turno, Usuario, Vehiculo
from app.models.usuario import RolUsuario


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(nombre="A", apellido="B", email="admin@x.com",
                        password_hash=hash_password("x"), rol=RolUsuario.administrador)
        juan = Cliente(nombre="Juan", apellido="Pérez", dni="11111111", telefono="1100000001")
        ana = Cliente(nombre="Ana", apellido="Gómez", dni="22222222", telefono="1100000002")
        db.add_all([admin, juan, ana])
        db.flush()
        mecanico = Usuario(nombre="Mario", apellido="Rossi", email="meca@x.com",
                           password_hash=hash_password("x"), rol=RolUsuario.mecanico)
        focus = Vehiculo(cliente_id=juan.id, patente="AA111AA", marca="Ford", modelo="Focus")
        db.add_all([
            mecanico,
            focus,
            Vehiculo(cliente_id=juan.id, patente="BB222BB", marca="Fiat", modelo="Cronos"),
            Vehiculo(cliente_id=ana.id, patente="CC333CC", marca="VW", modelo="Gol"),
        ])
        db.flush()
        db.add(Turno(cliente_id=juan.id, vehiculo_id=focus.id, mecanico_id=mecanico.id,
                     registrado_por_id=admin.id, fecha_hora=datetime(2030, 1, 7, 10, 0),
                     estado="pendiente"))
        db.commit()
        return {"h": {"Authorization": "Bearer " + create_access_token(admin.id)},
                "juan": juan.id, "ana": ana.id, "mecanico": mecanico.id}


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def test_cada_cliente_trae_su_cantidad_de_vehiculos(api, datos):
    r = api.get("/api/v1/clientes", headers=datos["h"], params={"limit": 20})
    assert r.status_code == 200
    assert {c["nombre"]: c["cantidad_vehiculos"] for c in r.json()} == {"Juan": 2, "Ana": 1}


def test_cada_vehiculo_trae_el_nombre_de_su_duenio(api, datos):
    r = api.get("/api/v1/vehiculos", headers=datos["h"], params={"limit": 20})
    assert {v["patente"]: v["cliente_nombre"] for v in r.json()} == {
        "AA111AA": "Pérez, Juan", "BB222BB": "Pérez, Juan", "CC333CC": "Gómez, Ana",
    }
    r = api.get(f"/api/v1/vehiculos/{r.json()[0]['id']}", headers=datos["h"])
    assert r.json()["cliente_nombre"] == "Pérez, Juan"


def test_la_busqueda_de_vehiculos_encuentra_por_duenio(api, datos):
    r = api.get("/api/v1/vehiculos", headers=datos["h"], params={"q": "gómez", "limit": 5})
    assert [v["patente"] for v in r.json()] == ["CC333CC"]
    assert r.headers["X-Total-Count"] == "1"


def test_un_cliente_con_limit_1_da_el_total(api, datos):
    r = api.get("/api/v1/clientes", headers=datos["h"], params={"limit": 1})
    assert len(r.json()) == 1 and r.headers["X-Total-Count"] == "2"


def test_cada_turno_trae_cliente_vehiculo_y_mecanico(api, datos):
    r = api.get("/api/v1/turnos", headers=datos["h"])
    turno = r.json()[0]
    assert turno["cliente"] == {"id": datos["juan"], "nombre": "Juan", "apellido": "Pérez",
                                "telefono": "1100000001"}
    assert (turno["vehiculo"]["patente"], turno["vehiculo"]["modelo"]) == ("AA111AA", "Focus")
    assert turno["mecanico"] == {"id": datos["mecanico"], "nombre": "Mario", "apellido": "Rossi"}


def test_el_calendario_del_mecanico_trae_el_nombre_del_cliente(api, datos):
    r = api.get(f"/api/v1/mecanicos/{datos['mecanico']}/calendario", headers=datos["h"],
                params={"desde": "2030-01-07", "hasta": "2030-01-13"})
    assert r.status_code == 200
    assert r.json()["turnos"][0]["cliente"] == {"id": datos["juan"], "nombre": "Juan", "apellido": "Pérez"}
