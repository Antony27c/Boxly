"""Modelo de fechas único (T13, regla en app.db.tipos).

- Todo instante es ``FechaHoraUTC``: se guarda en UTC y se lee con zona UTC,
  venga con la zona que venga.
- La hora de un turno es ``FechaHoraTaller``: hora de pared argentina sin
  zona; un turno a las 10:00 se lee a las 10:00.
- En Postgres la sesión queda en UTC (``solo_postgres``).
"""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import DateTime, text

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.db.tipos import FechaHoraTaller, FechaHoraUTC
from app.main import app
from app.models import Cliente, Orden, Pago, Turno, Usuario, Vehiculo
from app.models.usuario import RolUsuario

ARGENTINA = timezone(timedelta(hours=-3))


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(
            nombre="Admin", apellido="Uno", email="admin1@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.administrador, taller_id=1,
        )
        cliente = Cliente(nombre="Juan", apellido="Perez", dni="30111222", taller_id=1)
        db.add_all([admin, cliente])
        db.flush()
        vehiculo = Vehiculo(cliente_id=cliente.id, patente="AB123CD", marca="VW",
                            modelo="Gol", taller_id=1)
        db.add(vehiculo)
        db.flush()
        orden = Orden(
            cliente_id=cliente.id, vehiculo_id=vehiculo.id, creado_por_id=admin.id,
            codigo="OT-1", estado="pendiente", descripcion_ingreso="Cambio de aceite",
            taller_id=1,
        )
        db.add(orden)
        db.commit()
        return {
            "h": {"Authorization": "Bearer " + create_access_token(admin.id)},
            "orden": orden.id,
            "cliente": cliente.id,
            "vehiculo": vehiculo.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def test_todas_las_fechas_siguen_la_regla():
    """Ninguna columna de fecha queda con un DateTime suelto: o es un
    instante en UTC o es la hora del turno."""
    sueltas = []
    for tabla in Base.metadata.sorted_tables:
        for columna in tabla.columns:
            tipo = columna.type
            if isinstance(tipo, FechaHoraTaller):
                assert (tabla.name, columna.name) == ("turnos", "fecha_hora")
            elif isinstance(tipo, DateTime) and not isinstance(tipo, FechaHoraUTC):
                sueltas.append(f"{tabla.name}.{columna.name}")
    assert sueltas == []


def test_un_instante_con_zona_se_lee_en_utc(datos):
    entregada = datetime(2026, 12, 3, 22, 30, tzinfo=ARGENTINA)
    with SessionLocal() as db:
        orden = db.get(Orden, datos["orden"])
        orden.fecha_entrega = entregada
        orden.cobro_aprobado_en = datetime(2026, 12, 3, 20, 0)  # naive = UTC
        db.add(Pago(orden_id=orden.id, monto=100, estado="aprobado",
                    fecha_pago=entregada, taller_id=1))
        db.commit()
    with SessionLocal() as db:
        orden = db.get(Orden, datos["orden"])
        assert orden.fecha_entrega == entregada
        assert orden.fecha_entrega.utcoffset() == timedelta(0)
        assert orden.fecha_entrega.hour == 1  # 22:30 en Argentina = 01:30 UTC
        assert orden.cobro_aprobado_en == datetime(2026, 12, 3, 20, 0, tzinfo=timezone.utc)
        assert orden.pagos[0].fecha_pago == entregada


def test_los_defaults_del_servidor_quedan_en_utc(datos):
    ahora = datetime.now(timezone.utc)
    with SessionLocal() as db:
        ingreso = db.get(Orden, datos["orden"]).fecha_ingreso
    assert ingreso.utcoffset() == timedelta(0)
    assert abs(ingreso - ahora) < timedelta(minutes=5)


def test_la_api_entrega_los_instantes_con_zona(api, datos):
    r = api.get(f"/api/v1/ordenes/{datos['orden']}", headers=datos["h"])
    assert r.status_code == 200
    ingreso = datetime.fromisoformat(r.json()["fecha_ingreso"].replace("Z", "+00:00"))
    assert ingreso.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "enviada", ["2027-03-11T10:00:00", "2027-03-11T13:00:00Z", "2027-03-11T10:00:00-03:00"]
)
def test_un_turno_a_las_10_se_lee_a_las_10(api, datos, enviada):
    r = api.post(
        "/api/v1/turnos", headers=datos["h"],
        json={"cliente_id": datos["cliente"], "vehiculo_id": datos["vehiculo"],
              "fecha_hora": enviada, "motivo": "Service"},
    )
    assert r.status_code == 201, r.text
    assert r.json()["fecha_hora"] == "2027-03-11T10:00:00"
    r = api.get(f"/api/v1/turnos/{r.json()['id']}", headers=datos["h"])
    assert r.json()["fecha_hora"] == "2027-03-11T10:00:00"
    with SessionLocal() as db:
        assert db.get(Turno, r.json()["id"]).fecha_hora == datetime(2027, 3, 11, 10, 0)


def test_hora_del_taller_desde_un_instante():
    tipo = FechaHoraTaller()
    instante = datetime(2027, 3, 11, 13, 0, tzinfo=timezone.utc)
    assert tipo.process_bind_param(instante, None) == datetime(2027, 3, 11, 10, 0)
    assert tipo.process_bind_param(datetime(2027, 3, 11, 10, 0), None) == datetime(2027, 3, 11, 10, 0)
    assert tipo.process_result_value(instante, None) == datetime(2027, 3, 11, 10, 0)


@pytest.mark.solo_postgres
def test_la_sesion_de_postgres_esta_en_utc():
    with engine.connect() as conexion:
        assert conexion.execute(text("SHOW timezone")).scalar().upper() == "UTC"
