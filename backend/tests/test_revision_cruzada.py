"""Hallazgos de la revisión cruzada de la auditoría (T22)."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Auditoria, Usuario
from app.models.usuario import RolUsuario


@pytest.fixture
def superadmin():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        usuario = Usuario(
            nombre="Super", apellido="Admin", email="super@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.superadmin,
        )
        db.add(usuario)
        db.commit()
        return {"Authorization": "Bearer " + create_access_token(usuario.id)}


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _fila(creado_en: datetime) -> int:
    with SessionLocal() as db:
        fila = Auditoria(metodo="POST", ruta="/api/v1/clientes", estado_http=201,
                         taller_id=1, creado_en=creado_en)
        db.add(fila)
        db.commit()
        return fila.id


def test_filtro_de_auditoria_por_dia_argentino(api, superadmin):
    """creado_en está en UTC: el 3/12 a las 22:30 en Argentina (01:30 UTC del
    4/12) es del día 3, y el 2/12 a las 22:00 (01:00 UTC del 3/12) no."""
    del_3_a_la_noche = _fila(datetime(2026, 12, 4, 1, 30, tzinfo=timezone.utc))
    del_2_a_la_noche = _fila(datetime(2026, 12, 3, 1, 0, tzinfo=timezone.utc))
    r = api.get(
        "/api/v1/plataforma/auditoria", headers=superadmin,
        params={"desde": "2026-12-03", "hasta": "2026-12-03"},
    )
    assert r.status_code == 200, r.text
    ids = [f["id"] for f in r.json()]
    assert del_3_a_la_noche in ids
    assert del_2_a_la_noche not in ids


def test_url_firmada_con_vencimiento_enorme_da_404(api):
    r = api.get("/uploads/s/" + "9" * 5000 + "/abc/ordenes/1/x.jpg")
    assert r.status_code == 404


def test_url_firmada_con_firma_no_ascii_da_404(api):
    # hmac.compare_digest con un str no ASCII levanta TypeError: daba 500.
    r = api.get("/uploads/s/9999999999/%C3%A9%C3%A9/ordenes/1/x.jpg")
    assert r.status_code == 404
