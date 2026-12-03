"""Cupo de turnos (T20): un auto por horario en cada taller, con o sin mecánico.

Antes la regla era asimétrica (un turno con mecánico ignoraba a los sin
asignar del mismo horario, pero uno sin asignar quedaba bloqueado por
cualquiera) y sin mecánico no había índice: dos altas simultáneas ocupaban el
mismo horario. Ahora la regla es una sola y la respalda el índice único
parcial ``uq_turnos_taller_fecha_hora``.
"""
import os
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.turnos import repository as turnos_repository
from app.api.v1.turnos import service as turnos_service
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine, fijar_taller
from app.main import app
from app.models import Cliente, Taller, Turno, Usuario
from app.models.usuario import RolUsuario
from app.schemas.turno import TurnoCreate

HORA = "2030-01-07T08:00:00"


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        otro = Taller(nombre="Taller Norte")
        db.add(otro)
        db.flush()
        admin = Usuario(
            nombre="Admin", apellido="Uno", email="admin@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.administrador,
        )
        admin_otro = Usuario(
            nombre="Admin", apellido="Norte", email="norte@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.administrador, taller_id=otro.id,
        )
        mec = Usuario(
            nombre="Mec", apellido="Uno", email="mec@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.mecanico,
        )
        cliente = Cliente(nombre="Juan", apellido="Perez", dni="1", email="j@x.com")
        cliente_otro = Cliente(
            nombre="Ana", apellido="Norte", dni="2", email="a@x.com", taller_id=otro.id
        )
        db.add_all([admin, admin_otro, mec, cliente, cliente_otro])
        db.commit()
        return {
            "h": {"Authorization": "Bearer " + create_access_token(admin.id)},
            "h_otro": {"Authorization": "Bearer " + create_access_token(admin_otro.id)},
            "admin": admin.id,
            "mec": mec.id,
            "cliente": cliente.id,
            "cliente_otro": cliente_otro.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _post(api, datos, mecanico_id=None, headers="h", cliente="cliente"):
    cuerpo = {"cliente_id": datos[cliente], "fecha_hora": HORA}
    if mecanico_id is not None:
        cuerpo["mecanico_id"] = mecanico_id
    return api.post("/api/v1/turnos", headers=datos[headers], json=cuerpo)


@pytest.mark.parametrize("primero_con_mecanico", [False, True], ids=["sin-luego-con", "con-luego-sin"])
def test_la_regla_es_simetrica(api, datos, primero_con_mecanico):
    primero, segundo = (datos["mec"], None) if primero_con_mecanico else (None, datos["mec"])
    assert _post(api, datos, primero).status_code == 201
    r = _post(api, datos, segundo)
    assert r.status_code == 409
    assert r.json()["detail"] == turnos_service.HORARIO_OCUPADO


def test_otro_taller_tiene_su_propio_cupo(api, datos):
    assert _post(api, datos).status_code == 201
    assert _post(api, datos, headers="h_otro", cliente="cliente_otro").status_code == 201


def test_un_turno_cancelado_libera_el_horario(api, datos):
    turno = _post(api, datos).json()
    r = api.put(f"/api/v1/turnos/{turno['id']}/estado", headers=datos["h"], json={"estado": "cancelado"})
    assert r.status_code == 200
    assert _post(api, datos, datos["mec"]).status_code == 201


def test_si_el_chequeo_no_lo_ve_el_indice_responde_409(api, datos, monkeypatch):
    """La carrera: los dos requests pasan el chequeo previo (como si el otro
    todavía no hubiera commiteado). El índice frena al segundo y la API
    responde el mismo 409, no un 500."""
    assert _post(api, datos).status_code == 201
    original = turnos_repository.horario_ocupado
    llamadas = []

    def chequeo_tardio(*args, **kwargs):
        llamadas.append(1)
        # El chequeo previo no ve al otro; el de después del rollback, sí.
        return False if len(llamadas) == 1 else original(*args, **kwargs)

    monkeypatch.setattr(turnos_repository, "horario_ocupado", chequeo_tardio)
    r = _post(api, datos, datos["mec"])
    assert r.status_code == 409, r.text
    assert r.json()["detail"] == turnos_service.HORARIO_OCUPADO
    with SessionLocal() as db:
        assert len(db.scalars(select(Turno)).all()) == 1


@pytest.mark.solo_postgres
def test_postgres_dos_altas_simultaneas_en_el_mismo_horario(datos, monkeypatch):
    """Dos altas a la vez (una con mecánico y otra sin): las dos pasan el
    chequeo previo antes de que la otra commitee; el índice deja entrar a una
    sola y la otra recibe 409."""
    barrera = threading.Barrier(2, timeout=10)
    original = turnos_repository.horario_ocupado
    hilos_en_chequeo = set()

    def chequeo_y_esperar(*args, **kwargs):
        ocupado = original(*args, **kwargs)
        hilo = threading.get_ident()
        if hilo not in hilos_en_chequeo:
            hilos_en_chequeo.add(hilo)
            barrera.wait()
        return ocupado

    monkeypatch.setattr(turnos_repository, "horario_ocupado", chequeo_y_esperar)
    resultados = []

    def alta(mecanico_id):
        with SessionLocal() as db:
            fijar_taller(db, 1)
            admin = db.get(Usuario, datos["admin"])
            pedido = TurnoCreate(cliente_id=datos["cliente"], fecha_hora=HORA, mecanico_id=mecanico_id)
            try:
                turnos_service.create_turno(db, pedido, admin)
                resultados.append(201)
            except HTTPException as exc:
                resultados.append(exc.status_code)

    hilos = [threading.Thread(target=alta, args=(m,)) for m in (datos["mec"], None)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(20)
    assert sorted(resultados) == [201, 409]
    with SessionLocal() as db:
        assert len(db.scalars(select(Turno)).all()) == 1


def test_migracion_aborta_si_ya_hay_turnos_repetidos(tmp_path):
    """La migración no cancela turnos por su cuenta: con dos vigentes en el
    mismo horario aborta con la lista; resuelto el choque, sube y baja."""
    db_path = tmp_path / "turnos_cupo.db"
    entorno = {**os.environ, "DATABASE_URL": f"sqlite:///{db_path.as_posix()}"}
    backend = Path(__file__).resolve().parents[1]

    def _alembic(*args):
        return subprocess.run(
            [sys.executable, "-m", "alembic", *args],
            cwd=backend, env=entorno, capture_output=True, text=True,
        )

    assert _alembic("upgrade", "c4f8a2d6e913").returncode == 0
    with sqlite3.connect(db_path) as conexion:
        for _ in range(2):
            conexion.execute(
                "INSERT INTO turnos (cliente_id, registrado_por_id, fecha_hora, estado, taller_id) "
                "VALUES (1, 1, '2030-01-07 08:00:00', 'pendiente', 1)"
            )
    resultado = _alembic("upgrade", "head")
    assert resultado.returncode != 0
    assert "mismo horario" in resultado.stderr

    with sqlite3.connect(db_path) as conexion:
        conexion.execute("UPDATE turnos SET estado = 'cancelado' WHERE id = 2")
    assert _alembic("upgrade", "head").returncode == 0
    assert _alembic("downgrade", "-1").returncode == 0
    assert _alembic("upgrade", "head").returncode == 0
