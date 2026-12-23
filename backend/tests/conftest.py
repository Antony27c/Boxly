import os
import sqlite3
import tempfile
import time

# La app calcula "hoy" en hora argentina; los tests también, aunque la máquina esté en UTC.
# Windows no entiende estos nombres de zona y pasaría a UTC: ahí queda la de la máquina.
if hasattr(time, "tzset"):
    os.environ["TZ"] = "America/Argentina/Buenos_Aires"
    time.tzset()

import bcrypt
import pytest
from sqlalchemy import Engine, create_engine, event, make_url

# Antes de importar la app: base descartable y sin credenciales SMTP reales.
# Con pytest-xdist cada worker (gw0, gw1, ...) tiene su propia base y no
# comparten datos; el id del worker va en el nombre para reconocerla al depurar.
_WORKER = os.environ.get("PYTEST_XDIST_WORKER", "main")
# TEST_DATABASE_URL (postgresql+psycopg2://...) corre la suite contra Postgres,
# como en la CI. Sin ella, SQLite en un archivo temporal (lo de siempre).
_URL_POSTGRES = os.environ.get("TEST_DATABASE_URL")


def _base_postgres_del_worker(url_base: str) -> str:
    """Crea de cero ``<base>_test_<worker>`` y devuelve su URL.

    La base de la URL solo se usa para conectarse y crear la del worker: nunca
    se tocan sus tablas. Cada test sigue haciendo drop_all/create_all sobre la
    base del worker, igual que en SQLite.
    """
    url = make_url(url_base)
    nombre = f"{url.database}_test_{_WORKER}"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conexion:
            conexion.exec_driver_sql(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')
            conexion.exec_driver_sql(f'CREATE DATABASE "{nombre}"')
    finally:
        admin.dispose()
    # lock_timeout: un test que simula concurrencia en un solo hilo (dos
    # sesiones donde la segunda espera un lock de la primera) se bloquea para
    # siempre en Postgres. Así falla con LockNotAvailable en vez de colgar la
    # suite; ningún test legítimo espera un lock tanto tiempo.
    return url.set(
        database=nombre, query={**url.query, "options": "-c lock_timeout=15000"}
    ).render_as_string(hide_password=False)


if _URL_POSTGRES:
    os.environ["DATABASE_URL"] = _base_postgres_del_worker(_URL_POSTGRES)
else:
    _DB = os.path.join(tempfile.mkdtemp(prefix=f"boxly-tests-{_WORKER}-"), "test.db")
    os.environ["DATABASE_URL"] = f"sqlite:///{_DB}"
for _clave in (
    "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM_EMAIL", "TELEGRAM_BOT_TOKEN", "TELEGRAM_BOT_USERNAME",
):
    os.environ[_clave] = ""
# Rate limit apagado por defecto en tests; los tests que lo ejercitan lo
# activan explícitamente (ver tests/test_auth_seguridad.py).
os.environ["RATE_LIMIT_ENABLED"] = "false"
# Como en CI: sin ENVIRONMENT=dev explícito la temporal no va al log y el alta da 502.
os.environ["ENVIRONMENT"] = "dev"

# bcrypt con el costo por defecto (12 rondas) tarda ~0,4 s por hash y casi
# todas las fixtures crean usuarios: era la mayor parte del tiempo de la suite.
# En tests se baja al mínimo (4 rondas). El hash sigue siendo bcrypt $2b$ real
# y checkpw lee las rondas del propio hash, así que los hashes de 12 rondas
# fijos en el código o en los tests se siguen verificando igual. Solo afecta
# a este proceso de pytest, nunca a la app en ejecución.
_gensalt_original = bcrypt.gensalt


def _gensalt_rapido(rounds: int = 4, prefix: bytes = b"2b") -> bytes:
    return _gensalt_original(rounds, prefix)


bcrypt.gensalt = _gensalt_rapido


# Casi todas las fixtures hacen drop_all/create_all por test sobre el archivo
# SQLite. Con el journal por defecto cada transacción crea y borra un archivo
# -journal en disco (lento en Windows, sobre todo con antivirus): en memoria
# el drop_all/create_all baja de ~0,23 s a ~0,09 s. Transacciones, rollback y
# bloqueos entre conexiones se comportan igual (el bloqueo sigue siendo sobre el
# archivo de la base); solo se pierde la recuperación ante un corte de luz, que
# en una base descartable no importa. Por lo mismo se omite el fsync.
@event.listens_for(Engine, "connect")
def _sqlite_journal_en_memoria(conexion_dbapi, _registro) -> None:
    if isinstance(conexion_dbapi, sqlite3.Connection):
        conexion_dbapi.execute("PRAGMA journal_mode=MEMORY")
        conexion_dbapi.execute("PRAGMA synchronous=OFF")


def pytest_collection_modifyitems(config, items) -> None:
    """``solo_postgres`` (FOR UPDATE con threads, secuencias) se saltea en
    SQLite, donde no prueba nada. ``solo_sqlite`` es la variante de una carrera
    simulada en un solo hilo: en Postgres la segunda sesión esperaría el lock
    de la primera para siempre (ahí la cubre su par ``solo_postgres``)."""
    if _URL_POSTGRES:
        marca, saltear = "solo_sqlite", pytest.mark.skip(
            reason="carrera simulada en un solo hilo: en Postgres la cubre su variante con threads"
        )
    else:
        marca, saltear = "solo_postgres", pytest.mark.skip(
            reason="solo corre contra Postgres (TEST_DATABASE_URL)"
        )
    for item in items:
        if marca in item.keywords:
            item.add_marker(saltear)
