"""Calendario del mecánico: las órdenes se ubican en su día argentino.

``fecha_ingreso`` y ``fecha_entrega`` se guardan en UTC. Una orden entregada
el 10/03 a las 22:00 en Argentina queda guardada como 11/03 01:00 UTC y tiene
que aparecer el 10, no el 11. Los turnos guardan la hora del taller y siguen
filtrándose con límites locales.
"""

from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.fechas import inicio_del_dia_utc, limites_dias_utc
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Orden, Turno, Usuario, Vehiculo
from app.models.usuario import RolUsuario

# 22:00 del 10/03 en Argentina (UTC-3), guardado como UTC naive.
ENTREGA_22HS_UTC = datetime(2026, 3, 11, 1, 0)
INGRESO_2230HS_UTC = datetime(2026, 3, 11, 1, 30)


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(nombre="Ada", apellido="Min", email="admin@x.com",
                        password_hash=hash_password("x"), rol=RolUsuario.administrador)
        mecanico = Usuario(nombre="Meca", apellido="Nico", email="mec@x.com",
                           password_hash=hash_password("x"), rol=RolUsuario.mecanico)
        cliente = Cliente(nombre="Juan", apellido="Perez", dni="1", email="j@x.com")
        db.add_all([admin, mecanico, cliente])
        db.flush()
        auto = Vehiculo(cliente_id=cliente.id, patente="AA111AA", marca="Fiat", modelo="Uno")
        db.add(auto)
        db.flush()
        comun = {"cliente_id": cliente.id, "vehiculo_id": auto.id,
                 "creado_por_id": admin.id, "mecanico_id": mecanico.id}
        db.add_all([
            Orden(codigo="OT-1001", estado="entregado", descripcion_ingreso="Entregada de noche",
                  fecha_ingreso=datetime(2026, 3, 9, 12, 0), fecha_entrega=ENTREGA_22HS_UTC,
                  **comun),
            Orden(codigo="OT-1002", estado="ingresado", descripcion_ingreso="Ingresó de noche",
                  fecha_ingreso=INGRESO_2230HS_UTC, **comun),
            # El turno guarda la hora del taller: 10/03 21:00 es del 10.
            Turno(cliente_id=cliente.id, vehiculo_id=auto.id, mecanico_id=mecanico.id,
                  registrado_por_id=admin.id, fecha_hora=datetime(2026, 3, 10, 21, 0),
                  estado="pendiente"),
        ])
        db.commit()
        return {
            "h": {"Authorization": "Bearer " + create_access_token(admin.id)},
            "mecanico": mecanico.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _dia(api, datos, dia: str):
    r = api.get(f"/api/v1/mecanicos/{datos['mecanico']}/calendario",
                headers=datos["h"], params={"desde": dia, "hasta": dia})
    assert r.status_code == 200, r.text
    return r.json()


def test_orden_entregada_a_las_22_aparece_en_su_dia_argentino(api, datos):
    codigos = {o["codigo"] for o in _dia(api, datos, "2026-03-10")["ordenes"]}
    assert "OT-1001" in codigos
    assert "OT-1001" not in {o["codigo"] for o in _dia(api, datos, "2026-03-11")["ordenes"]}


def test_orden_que_ingreso_a_las_2230_ya_esta_abierta_ese_dia(api, datos):
    assert "OT-1002" in {o["codigo"] for o in _dia(api, datos, "2026-03-10")["ordenes"]}
    # El día anterior todavía no había ingresado.
    assert "OT-1002" not in {o["codigo"] for o in _dia(api, datos, "2026-03-09")["ordenes"]}


def test_los_turnos_siguen_con_la_hora_del_taller(api, datos):
    assert len(_dia(api, datos, "2026-03-10")["turnos"]) == 1
    assert _dia(api, datos, "2026-03-11")["turnos"] == []


def test_limites_del_dia_argentino_en_utc():
    assert inicio_del_dia_utc(date(2026, 3, 10)) == datetime(2026, 3, 10, 3, 0)
    assert limites_dias_utc(date(2026, 3, 10), date(2026, 3, 10)) == (
        datetime(2026, 3, 10, 3, 0), datetime(2026, 3, 11, 3, 0),
    )
