"""Recordatorios de service: programarlos en el vehículo y avisarle al dueño."""
from datetime import datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.api.v1.recordatorios_service.envio import en_horario, enviar_pendientes
from app.core import email as correo
from app.core import telegram
from app.core.config import get_settings
from app.core.email import ResultadoEnvio
from app.core.security import create_access_token, hash_password
from app.core.suscripcion import hoy
from app.core.telegram import ResultadoTelegram
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import (
    Cliente,
    ConfiguracionTaller,
    Orden,
    RecordatorioService,
    Taller,
    Turno,
    Usuario,
    Vehiculo,
    VinculoTelegram,
)
from app.models.usuario import RolUsuario


def _en(dias):
    return hoy() + timedelta(days=dias)


@pytest.fixture
def salidas(monkeypatch):
    """Lo que saldría: (canal, destino, texto). ``falla`` hace fallar los dos canales."""
    class Salidas(list):
        falla = False

    lista = Salidas()

    def por_telegram(chat_id, texto):
        lista.append(("telegram", chat_id, texto))
        return ResultadoTelegram("fallido" if lista.falla else "enviado")

    async def por_correo(email, asunto, html, motivo):
        lista.append(("email", email, f"{asunto}\n{html}"))
        return ResultadoEnvio("fallido" if lista.falla else "enviado", asunto)

    monkeypatch.setattr(telegram, "enviar", por_telegram)
    monkeypatch.setattr(correo, "_enviar", por_correo)
    monkeypatch.setattr(get_settings(), "telegram_bot_token", "1:x")
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "BoxlyBot")
    return lista


@pytest.fixture
def datos(salidas):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.get(Taller, 1).plan_codigo = "profesional"
        db.add(ConfiguracionTaller(taller_id=1, nombre="El Pistón", telefono="11 5555-1234"))
        cliente = Cliente(nombre="Ana", apellido="Paz", dni="1", email="ana@x.com", taller_id=1)
        db.add(cliente)
        db.flush()
        auto = Vehiculo(cliente_id=cliente.id, patente="AA111BB", marca="Ford", modelo="Focus", taller_id=1)
        personal = {
            rol: Usuario(nombre="U", apellido="P", email=f"{rol}@x.com", password_hash=hash_password("x"),
                         rol=RolUsuario(rol), taller_id=1)
            for rol in ("administrador", "recepcion", "mecanico")
        }
        db.add_all([auto, *personal.values()])
        db.commit()
        return {
            "auto": auto.id, "cliente": cliente.id, "admin_id": personal["administrador"].id,
            "ruta": f"/api/v1/vehiculos/{auto.id}/recordatorios",
            **{r: {"Authorization": "Bearer " + create_access_token(u.id)} for r, u in personal.items()},
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _guardar(*filas):
    with SessionLocal() as db:
        db.add_all(filas)
        db.commit()
        return [f.id for f in filas]


def _programar(datos, dias=5, **extra):
    [id_] = _guardar(RecordatorioService(
        vehiculo_id=datos["auto"], trabajo="Cambio de aceite", fecha=_en(dias), taller_id=1, **extra
    ))
    return id_


def _cambiar(modelo, id_, **valores):
    with SessionLocal() as db:
        fila = db.get(modelo, id_)
        for campo, valor in valores.items():
            setattr(fila, campo, valor)
        db.commit()


# --- Programar -------------------------------------------------------------------


def test_programar_listar_y_quitar(api, datos):
    cuerpo = {"trabajo": "  Correa de distribución ", "fecha": _en(180).isoformat(), "km": 60000}
    r = api.post(datos["ruta"], json=cuerpo, headers=datos["recepcion"])
    assert r.status_code == 201, r.text
    lista = api.get(datos["ruta"], headers=datos["administrador"]).json()
    assert (lista["disponible"], lista["contacto"]) == (True, "email")
    [item] = lista["items"]
    assert (item["trabajo"], item["km"], item["avisado_en"]) == ("Correa de distribución", 60000, None)

    assert api.post(datos["ruta"], json=cuerpo, headers=datos["recepcion"]).status_code == 409
    assert api.delete(f"{datos['ruta']}/{item['id']}", headers=datos["recepcion"]).status_code == 200
    assert api.get(datos["ruta"], headers=datos["recepcion"]).json()["items"] == []


@pytest.mark.parametrize("cambio", [
    {"trabajo": " "}, {"fecha": hoy().isoformat()}, {"fecha": _en(4000).isoformat()}, {"km": 0},
])
def test_datos_invalidos(api, datos, cambio):
    cuerpo = {"trabajo": "Aceite", "fecha": _en(30).isoformat(), **cambio}
    assert api.post(datos["ruta"], json=cuerpo, headers=datos["administrador"]).status_code == 422


def test_sin_la_funcion_en_el_plan(api, datos):
    _cambiar(Taller, 1, plan_codigo="pro")
    assert api.get(datos["ruta"], headers=datos["administrador"]).json()["disponible"] is False
    cuerpo = {"trabajo": "Aceite", "fecha": _en(30).isoformat()}
    assert api.post(datos["ruta"], json=cuerpo, headers=datos["administrador"]).status_code == 409


def test_el_mecanico_no_programa(api, datos):
    cuerpo = {"trabajo": "Aceite", "fecha": _en(30).isoformat()}
    assert api.post(datos["ruta"], json=cuerpo, headers=datos["mecanico"]).status_code == 403


def test_borrar_el_vehiculo_borra_sus_recordatorios(api, datos):
    _programar(datos)
    r = api.delete(f"/api/v1/vehiculos/{datos['auto']}", headers=datos["administrador"])
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        assert db.query(RecordatorioService).count() == 0


# --- Avisar ----------------------------------------------------------------------


def test_avisa_por_correo_una_sola_vez(api, datos, salidas):
    _programar(datos, km=60000)
    assert enviar_pendientes() == (1, 0)
    [(canal, destino, texto)] = salidas
    assert (canal, destino) == ("email", "ana@x.com")
    for parte in ("El Pistón", "Ford Focus (AA111BB)", "Cambio de aceite", "60.000 km", "11 5555-1234",
                  f"{_en(5):%d/%m/%Y}"):
        assert parte in texto
    assert enviar_pendientes() == (0, 0)
    [item] = api.get(datos["ruta"], headers=datos["administrador"]).json()["items"]
    assert item["canal"] == "email" and item["avisado_en"]


def test_con_telegram_no_manda_ademas_el_correo(datos, salidas):
    _guardar(VinculoTelegram(cliente_id=datos["cliente"], taller_id=1, chat_id=7))
    _programar(datos)
    assert enviar_pendientes() == (1, 0)
    assert [(canal, destino) for canal, destino, _ in salidas] == [("telegram", 7)]


@pytest.mark.parametrize("dias,sale", [(8, False), (7, True), (0, True), (-7, True), (-8, False)])
def test_ventana_de_aviso(datos, salidas, dias, sale):
    _programar(datos, dias)
    assert enviar_pendientes() == (int(sale), 0)


@pytest.mark.parametrize("cambio", [
    {"plan_codigo": "pro"}, {"estado": "suspendido"}, {"suscripcion_vence_en": _en(-60)},
])
def test_talleres_que_no_avisan(datos, salidas, cambio):
    _programar(datos)
    _cambiar(Taller, 1, **cambio)
    assert enviar_pendientes() == (0, 0) and salidas == []


def test_sin_contacto_queda_pendiente(api, datos, salidas):
    _programar(datos)
    _cambiar(Cliente, datos["cliente"], email=None)
    assert enviar_pendientes() == (0, 0)
    assert api.get(datos["ruta"], headers=datos["administrador"]).json()["contacto"] is None
    _cambiar(Cliente, datos["cliente"], email="ana@x.com")
    assert enviar_pendientes() == (1, 0)


def test_si_ya_tiene_turno_no_molesta(datos, salidas):
    _programar(datos)
    _guardar(Turno(
        cliente_id=datos["cliente"], vehiculo_id=datos["auto"], registrado_por_id=datos["admin_id"],
        fecha_hora=datetime.combine(_en(3), time(10)), estado="pendiente", taller_id=1,
    ))
    assert enviar_pendientes() == (0, 0)


@pytest.mark.parametrize("hace_dias,sale", [(3, False), (90, True)])
def test_si_el_auto_paso_hace_poco_no_molesta(datos, salidas, hace_dias, sale):
    ahora = datetime.now(timezone.utc)
    _programar(datos, creado_en=ahora - timedelta(days=180))
    _guardar(Orden(
        cliente_id=datos["cliente"], vehiculo_id=datos["auto"], creado_por_id=datos["admin_id"],
        codigo="OT-1", estado="entregado", descripcion_ingreso="Aceite", taller_id=1,
        fecha_ingreso=ahora - timedelta(days=hace_dias),
    ))
    assert enviar_pendientes() == (int(sale), 0)


def test_si_falla_se_reintenta(datos, salidas):
    _programar(datos)
    salidas.falla = True
    assert enviar_pendientes() == (0, 1)
    salidas.falla = False
    assert enviar_pendientes() == (1, 0)


@pytest.mark.parametrize("hora_utc,esperado", [(12, False), (13, True), (15, True), (16, False)])
def test_el_horario_es_el_argentino(hora_utc, esperado):
    assert en_horario(datetime(2026, 12, 23, hora_utc, 30, tzinfo=timezone.utc)) is esperado
