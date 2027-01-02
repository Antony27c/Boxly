"""Recordatorio por Telegram o correo del turno de mañana (scripts/recordar_turnos.py)."""
from datetime import datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.api.v1.telegram import recordatorios
from app.api.v1.telegram.recordatorios import en_horario, recordar_turnos_de_manana
from app.core import telegram
from app.core.config import get_settings
from app.core.email import ResultadoEnvio
from app.core.security import create_access_token, hash_password
from app.core.suscripcion import hoy
from app.core.telegram import ResultadoTelegram
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Taller, Turno, Usuario, VinculoTelegram
from app.models.usuario import RolUsuario


def _fecha(dias=1, hora=10):
    return datetime.combine(hoy() + timedelta(days=dias), time(hora))


@pytest.fixture
def mensajes(monkeypatch):
    class Salida(list):
        respuesta = ResultadoTelegram("enviado")

    lista = Salida()

    def falso(chat_id, texto):
        lista.append((chat_id, texto))
        return lista.respuesta

    monkeypatch.setattr(telegram, "enviar", falso)
    monkeypatch.setattr(get_settings(), "telegram_bot_token", "1:x")
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "BoxlyBot")
    return lista


@pytest.fixture
def ids(mensajes):
    """Un cliente con Telegram en cada taller, y un turno mañana en el taller 1."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.get(Taller, 1).plan_codigo = "pro"
        db.get(Taller, 1).nombre = "El Pistón"
        db.add(Taller(id=2, nombre="Taller Norte", plan_codigo="pro", estado="activo"))
        db.flush()
        admin = Usuario(
            nombre="A", apellido="B", email="a@x.com", password_hash=hash_password("x"),
            rol=RolUsuario.administrador, taller_id=1,
        )
        ana = Cliente(nombre="Ana", apellido="Paz", dni="1", taller_id=1)
        sur = Cliente(nombre="Caro", apellido="Sur", dni="2", taller_id=2)
        db.add_all([admin, ana, sur])
        db.flush()
        db.add_all([
            VinculoTelegram(cliente_id=ana.id, taller_id=1, chat_id=101),
            VinculoTelegram(cliente_id=sur.id, taller_id=2, chat_id=202),
        ])
        turno = Turno(cliente_id=ana.id, registrado_por_id=admin.id, fecha_hora=_fecha(),
                      estado="pendiente", taller_id=1)
        db.add(turno)
        db.commit()
        return {"turno": turno.id, "ana": ana.id, "sur": sur.id, "admin": admin.id}


def _cambiar(modelo, id_, **valores):
    with SessionLocal() as db:
        fila = db.get(modelo, id_)
        for campo, valor in valores.items():
            setattr(fila, campo, valor)
        db.commit()


def test_recuerda_el_turno_de_manana_una_sola_vez(ids, mensajes):
    assert recordar_turnos_de_manana() == (1, 0)
    [(chat, texto)] = mensajes
    assert chat == 101
    assert "El Pistón" in texto and "Te esperamos mañana" in texto
    assert f"{_fecha():%d/%m} a las 10:00" in texto
    assert recordar_turnos_de_manana() == (0, 0) and len(mensajes) == 1


def test_cada_taller_avisa_a_su_cliente(ids, mensajes):
    with SessionLocal() as db:
        db.add(Turno(cliente_id=ids["sur"], registrado_por_id=ids["admin"], fecha_hora=_fecha(hora=8),
                     estado="confirmado", taller_id=2))
        db.commit()
    assert recordar_turnos_de_manana() == (2, 0)
    assert {chat: texto.split("\n")[0] for chat, texto in mensajes} == {
        101: "🔧 El Pistón", 202: "🔧 Taller Norte",
    }


@pytest.mark.parametrize("cambio", [
    {"fecha_hora": _fecha(0, 16)}, {"fecha_hora": _fecha(2, 8)},
    {"estado": "cancelado"}, {"estado": "completado"},
])
def test_turnos_que_no_se_recuerdan(ids, mensajes, cambio):
    _cambiar(Turno, ids["turno"], **cambio)
    assert recordar_turnos_de_manana() == (0, 0) and mensajes == []


@pytest.mark.parametrize("cambio", [
    {"estado": "suspendido"}, {"plan_codigo": "esencial"},
    {"suscripcion_vence_en": hoy() - timedelta(days=60)},
])
def test_talleres_que_no_avisan(ids, mensajes, cambio):
    _cambiar(Taller, 1, **cambio)
    assert recordar_turnos_de_manana() == (0, 0) and mensajes == []


def test_si_telegram_falla_se_reintenta(ids, mensajes):
    mensajes.respuesta = ResultadoTelegram("fallido", "sin conexión")
    assert recordar_turnos_de_manana() == (0, 1)
    mensajes.respuesta = ResultadoTelegram("enviado")
    assert recordar_turnos_de_manana() == (1, 0)


def test_mover_el_turno_habilita_otro_recordatorio(ids, mensajes):
    recordar_turnos_de_manana()
    with TestClient(app) as api:
        r = api.put(
            f"/api/v1/turnos/{ids['turno']}", json={"fecha_hora": _fecha(hora=14).isoformat()},
            headers={"Authorization": "Bearer " + create_access_token(ids["admin"])},
        )
        assert r.status_code == 200, r.text
    mensajes.clear()
    assert recordar_turnos_de_manana() == (1, 0)
    assert "14:00" in mensajes[0][1]


@pytest.mark.parametrize("hora_utc,esperado", [(20, False), (21, True), (23, True), (0, False), (12, False)])
def test_el_horario_es_el_argentino(hora_utc, esperado):
    assert en_horario(datetime(2026, 12, 23, hora_utc, 30, tzinfo=timezone.utc)) is esperado


@pytest.fixture
def correos(monkeypatch):
    enviados = []

    async def falso(**datos):
        enviados.append(datos)
        return ResultadoEnvio("enviado", "Turno")

    monkeypatch.setattr(recordatorios, "enviar_aviso_turno", falso)
    return enviados


def _sin_telegram(ids):
    with SessionLocal() as db:
        db.delete(db.get(VinculoTelegram, ids["ana"]))
        db.commit()


def test_sin_telegram_va_por_correo_una_sola_vez(ids, mensajes, correos):
    _cambiar(Cliente, ids["ana"], email="ana@x.com")
    _sin_telegram(ids)
    assert recordar_turnos_de_manana() == (1, 0)
    assert recordar_turnos_de_manana() == (0, 0)
    [correo] = correos
    assert mensajes == [] and correo["email"] == "ana@x.com"
    assert correo["evento"] == "recordatorio" and correo["taller"] == "El Pistón"


def test_con_telegram_no_duplica_y_si_falla_va_el_correo(ids, mensajes, correos):
    _cambiar(Cliente, ids["ana"], email="ana@x.com")
    assert recordar_turnos_de_manana() == (1, 0)
    assert len(mensajes) == 1 and correos == []
    _cambiar(Turno, ids["turno"], recordatorio_en=None)
    mensajes.respuesta = ResultadoTelegram("fallido", "sin conexión")
    assert recordar_turnos_de_manana() == (1, 0) and len(correos) == 1


def test_el_bot_apagado_no_frena_los_correos(ids, mensajes, correos, monkeypatch):
    _cambiar(Cliente, ids["ana"], email="ana@x.com")
    monkeypatch.setattr(get_settings(), "telegram_bot_token", "")
    assert recordar_turnos_de_manana() == (1, 0) and len(correos) == 1 and mensajes == []


def test_box_no_recuerda_por_correo(ids, correos):
    _cambiar(Cliente, ids["ana"], email="ana@x.com")
    _cambiar(Taller, 1, plan_codigo="esencial")
    _sin_telegram(ids)
    assert recordar_turnos_de_manana() == (0, 0) and correos == []
