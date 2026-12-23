"""Migración e5b1c9d7a304: los planes pasan a llamarse Box, Box Plus y Box Total."""
from sqlalchemy import create_engine, text

from app.models.suscripcion import PLANES_INICIALES
from tests.test_funciones_plan import _aplicar, _revisiones_hasta

REV_ANTERIOR = "c4f8a1d2e6b9"
REV_NUEVA = "e5b1c9d7a304"


def _nombres(engine_mig):
    with engine_mig.connect() as conn:
        return dict(conn.execute(text("SELECT codigo, nombre FROM planes")).all())


def test_migracion_renombra_sin_pisar_ediciones_y_vuelve(tmp_path):
    engine_mig = create_engine(f"sqlite:///{tmp_path / 'boxly.db'}")
    try:
        for revision in _revisiones_hasta(REV_ANTERIOR):
            _aplicar(engine_mig, revision, "upgrade")
        assert _nombres(engine_mig) == {"esencial": "Esencial", "pro": "Pro", "profesional": "Profesional"}

        # El superadmin ya le había puesto otro nombre a Box Total: no se toca.
        with engine_mig.begin() as conn:
            conn.execute(text("UPDATE planes SET nombre = 'Flota' WHERE codigo = 'profesional'"))

        _aplicar(engine_mig, REV_NUEVA, "upgrade")
        assert _nombres(engine_mig) == {"esencial": "Box", "pro": "Box Plus", "profesional": "Flota"}

        _aplicar(engine_mig, REV_NUEVA, "downgrade")
        assert _nombres(engine_mig) == {"esencial": "Esencial", "pro": "Pro", "profesional": "Flota"}
    finally:
        engine_mig.dispose()


def test_semilla_usa_los_nombres_nuevos():
    """Una base nueva (create_all + semilla del modelo) nace con los mismos nombres."""
    assert {codigo: nombre for codigo, nombre, *_ in PLANES_INICIALES} == {
        "esencial": "Box",
        "pro": "Box Plus",
        "profesional": "Box Total",
    }
