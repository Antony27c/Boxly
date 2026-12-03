"""Secuencias de Postgres y FK de SQLite (T06).

El taller principal se inserta con ``id = 1`` explícito (migración
e9a4b2c6d801 y el after_create de create_all). En Postgres eso no avanza
``talleres_id_seq``: el primer alta de taller pedía ``nextval = 1`` y chocaba
con la PK. Los tests ``solo_postgres`` corren con TEST_DATABASE_URL (la CI).
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Taller, Usuario, Vehiculo
from app.models.usuario import RolUsuario


@pytest.fixture
def superadmin():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        usuario = Usuario(
            nombre="Super", apellido="Admin", email="super@x.com",
            password_hash=hash_password("Clave1234"), rol=RolUsuario.superadmin,
        )
        db.add(usuario)
        db.commit()
        return {"Authorization": "Bearer " + create_access_token(usuario.id)}


@pytest.mark.solo_postgres
def test_alta_de_taller_con_create_all(superadmin):
    with TestClient(app) as api:
        r = api.post(
            "/api/v1/plataforma/talleres",
            headers=superadmin,
            json={
                "nombre": "Taller Sur",
                "admin": {"nombre": "Admin", "apellido": "Sur", "email": "sur@x.com"},
            },
        )
    assert r.status_code == 201, r.text
    assert r.json()["taller"]["id"] == 2


def test_sqlite_valida_las_fk(superadmin):
    """Con FK activas, una fila que apunta a un cliente inexistente falla
    igual que en Postgres."""
    with SessionLocal() as db:
        db.add(Vehiculo(cliente_id=999_999, patente="ZZZ999", marca="Ford", modelo="Ka"))
        with pytest.raises(IntegrityError):
            db.commit()


@pytest.fixture
def base_migraciones():
    """Base de Postgres vacía para correr alembic de punta a punta."""
    url = make_url(engine.url.render_as_string(hide_password=False))
    nombre = f"{url.database}_mig"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conexion:
        conexion.exec_driver_sql(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')
        conexion.exec_driver_sql(f'CREATE DATABASE "{nombre}"')
    url_mig = url.set(database=nombre).render_as_string(hide_password=False)
    yield url_mig
    with admin.connect() as conexion:
        conexion.exec_driver_sql(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')
    admin.dispose()


@pytest.mark.solo_postgres
def test_migraciones_dejan_la_secuencia_de_talleres_al_dia(base_migraciones):
    backend = Path(__file__).resolve().parents[1]
    entorno = {**os.environ, "DATABASE_URL": base_migraciones}

    def _alembic(*args):
        resultado = subprocess.run(
            [sys.executable, "-m", "alembic", *args],
            cwd=backend, env=entorno, capture_output=True, text=True,
        )
        assert resultado.returncode == 0, resultado.stderr
        return resultado

    _alembic("upgrade", "head")
    _alembic("downgrade", "-1")
    _alembic("upgrade", "head")

    motor = create_engine(base_migraciones)
    try:
        with motor.begin() as conexion:
            conexion.execute(
                Taller.__table__.insert().values(nombre="Taller Sur", estado="activo")
            )
            ids = conexion.scalars(text("SELECT id FROM talleres ORDER BY id")).all()
    finally:
        motor.dispose()
    assert ids == [1, 2]
