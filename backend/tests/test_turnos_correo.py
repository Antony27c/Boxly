"""Los avisos de turnos llegan por correo, en cualquier plan y sin Telegram."""
import asyncio
from datetime import datetime, time, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.v1.turnos import avisos
from app.core import email
from app.core.email import ResultadoEnvio
from app.core.security import create_access_token, hash_password
from app.core.suscripcion import hoy
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Usuario, Vehiculo
from app.models.usuario import RolUsuario


def _fecha(dias=3, hora=10):
    return datetime.combine(hoy() + timedelta(days=dias), time(hora)).isoformat()


@pytest.fixture
def correos(monkeypatch):
    enviados = []

    async def falso(**datos):
        enviados.append(datos)
        return ResultadoEnvio("enviado", "Turno")

    monkeypatch.setattr(avisos, "enviar_aviso_turno", falso)
    return enviados


@pytest.fixture
def api(correos):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        recepcion = Usuario(
            nombre="R", apellido="X", email="r@x.com", password_hash=hash_password("x"),
            rol=RolUsuario.recepcion,
        )
        ana = Cliente(nombre="Ana", apellido="Paz", dni="1", email="ana@x.com")
        leo = Cliente(nombre="Leo", apellido="Gil", dni="2")
        db.add_all([recepcion, ana, leo])
        db.flush()
        db.add(Vehiculo(cliente_id=ana.id, patente="AA1", marca="Ford", modelo="Focus"))
        db.commit()
        cabecera = {"Authorization": "Bearer " + create_access_token(recepcion.id)}
        assert (ana.id, leo.id) == (1, 2)
    with TestClient(app, headers=cabecera) as cliente:
        yield cliente


def _crear(api, **extra):
    r = api.post("/api/v1/turnos", json={"cliente_id": 1, "vehiculo_id": 1, "fecha_hora": _fecha(), **extra})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_ciclo_de_un_turno(api, correos):
    ruta = f"/api/v1/turnos/{_crear(api)}"
    assert api.put(ruta, json={"fecha_hora": _fecha(hora=14)}).status_code == 200
    assert api.put(ruta, json={"estado": "confirmado"}).status_code == 200
    assert api.put(ruta, json={"notas": "nada que avisar"}).status_code == 200
    assert api.delete(ruta).status_code in (200, 204)
    assert [c["evento"] for c in correos] == ["nuevo", "movido", "confirmado", "cancelado"]
    assert {c["email"] for c in correos} == {"ana@x.com"}
    assert "10:00" in correos[0]["cuando"] and "14:00" in correos[-1]["cuando"]
    assert correos[0]["auto"] == "Ford Focus (AA1)"


def test_sin_correo_o_con_el_turno_pasado_no_se_manda(api, correos):
    _crear(api, cliente_id=2, vehiculo_id=None)
    _crear(api, fecha_hora=_fecha(dias=-3))
    assert correos == []


@pytest.mark.parametrize("evento", ["nuevo", "movido", "confirmado", "cancelado", "recordatorio"])
def test_texto_del_correo(monkeypatch, evento):
    salida = {}

    async def falso(destino, asunto, html, motivo, **extra):
        salida.update(asunto=asunto, html=html)
        return ResultadoEnvio("enviado", asunto)

    monkeypatch.setattr(email, "_enviar", falso)
    asyncio.run(
        email.enviar_aviso_turno(
            "a@x.com", "Ana <b>", "El Pistón", evento, "martes 05/01 a las 10:00", None, "11 5555"
        )
    )
    assert salida["asunto"].startswith("El Pistón: ") and "martes 05/01" in salida["asunto"]
    assert "Ana &lt;b&gt;" in salida["html"] and "11 5555" in salida["html"]
    assert "Vehículo" not in salida["html"]
