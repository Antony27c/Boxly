"""T21: los listados de clientes y vehículos traen lo que las pantallas
necesitaban bajar completo: la cantidad de vehículos de cada cliente, el
nombre del dueño de cada vehículo y la búsqueda de vehículos por dueño."""
import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Usuario, Vehiculo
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
        db.add_all([
            Vehiculo(cliente_id=juan.id, patente="AA111AA", marca="Ford", modelo="Focus"),
            Vehiculo(cliente_id=juan.id, patente="BB222BB", marca="Fiat", modelo="Cronos"),
            Vehiculo(cliente_id=ana.id, patente="CC333CC", marca="VW", modelo="Gol"),
        ])
        db.commit()
        return {"h": {"Authorization": "Bearer " + create_access_token(admin.id)},
                "juan": juan.id, "ana": ana.id}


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
