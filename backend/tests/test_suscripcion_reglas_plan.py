"""Reglas del cambio de plan (docs/Suscripciones.md): el plan que elige el
taller rige desde el próximo período, con el próximo pago aprobado. Una demo o
un piloto no suben gratis, un taller pago no usa un plan más caro que el que
pagó, un cobro recurrente por otro monto queda para revisión y una demo
vencida con más personal que Esencial tiene salida."""
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.suscripcion_mp import cliente_mp
from app.api.v1.suscripcion_mp import service as mp_service
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Auditoria, PagoSuscripcion, Taller, Usuario
from app.models.usuario import RolUsuario

PRECIOS = {"esencial": "35000.00", "pro": "79000.00", "profesional": "169000.00"}


def _usuario(email, rol, taller_id=None):
    return Usuario(nombre="Nombre", apellido="Prueba", email=email,
                   password_hash=hash_password("Clave1234"), rol=rol,
                   taller_id=taller_id)


def _taller(**campos):
    with SessionLocal() as db:
        taller = db.get(Taller, 1)
        for clave, valor in campos.items():
            setattr(taller, clave, valor)
        db.commit()


@pytest.fixture
def datos():
    """Taller 1 con admin, recepción y dos mecánicos (4 de personal) y un superadmin."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        taller = db.get(Taller, 1)
        taller.plan_codigo = "esencial"
        taller.suscripcion_vence_en = date.today() + timedelta(days=20)
        usuarios = {
            "admin": _usuario("admin@x.com", RolUsuario.administrador),
            "recepcion": _usuario("recep@x.com", RolUsuario.recepcion),
            "mec1": _usuario("mec1@x.com", RolUsuario.mecanico),
            "mec2": _usuario("mec2@x.com", RolUsuario.mecanico),
            "superadmin": _usuario("sa@x.com", RolUsuario.superadmin),
        }
        db.add_all(usuarios.values())
        db.commit()
        return {
            "ids": {k: u.id for k, u in usuarios.items()},
            "h": {k: {"Authorization": "Bearer " + create_access_token(u.id)}
                  for k, u in usuarios.items()},
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def mp(monkeypatch):
    """Webhook de la cuenta de Boxly con un cobro aprobado por ``monto``."""
    fake = SimpleNamespace(
        debug=True, environment="dev", boxly_mp_access_token="tok-boxly",
        boxly_mp_webhook_secret=None, frontend_url="http://front.test",
        backend_public_url=None,
    )
    monkeypatch.setattr(mp_service, "get_settings", lambda: fake)
    monkeypatch.setattr(cliente_mp, "actualizar_preapproval", lambda *a, **k: {})
    _taller(mp_preapproval_id="pre-1", cobro_automatico=True)

    def cobrar(api, monto, pago_id=555001):
        info = {"id": 9001, "preapproval_id": "pre-1", "status": "processed",
                "payment": {"id": pago_id, "status": "approved",
                            "transaction_amount": float(monto)}}
        monkeypatch.setattr(cliente_mp, "obtener_pago_autorizado", lambda *a, **k: info)
        r = api.post("/api/v1/suscripcion/webhook",
                     json={"type": "authorized_payment", "data": {"id": "9001"}})
        assert r.status_code == 200, r.text

    return cobrar


def _elegir(api, datos, plan):
    return api.put("/api/v1/suscripcion/plan", headers=datos["h"]["admin"], json={"plan": plan})


def _estado():
    with SessionLocal() as db:
        taller = db.get(Taller, 1)
        pagos = list(db.scalars(select(PagoSuscripcion).where(PagoSuscripcion.taller_id == 1)))
        return taller.plan_codigo, taller.plan_proximo_codigo, taller.suscripcion_vence_en, pagos


# --- Demo y piloto ---------------------------------------------------------


@pytest.mark.parametrize("tipo, plan", [("demo", "pro"), ("piloto", "esencial")])
def test_demo_y_piloto_no_suben_gratis(api, datos, tipo, plan):
    _taller(tipo_acceso=tipo, plan_codigo=plan)
    r = _elegir(api, datos, "profesional")
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    # Sigue con su plan: el elegido queda para cuando pague.
    assert cuerpo["plan"]["codigo"] == plan
    assert cuerpo["plan_proximo"]["codigo"] == "profesional"
    assert cuerpo["proximo_monto"] == PRECIOS["profesional"]
    assert "marca_propia" not in cuerpo["funciones_efectivas"]
    assert _estado()[:2] == (plan, "profesional")


def test_demo_que_paga_el_plan_elegido_pasa_a_pago_con_ese_plan(api, datos, mp):
    _taller(tipo_acceso="demo", plan_codigo="pro")
    assert _elegir(api, datos, "profesional").status_code == 200
    mp(api, PRECIOS["profesional"])
    with SessionLocal() as db:
        taller = db.get(Taller, 1)
        assert (taller.plan_codigo, taller.plan_proximo_codigo) == ("profesional", None)
        assert taller.tipo_acceso == "pago"


# --- Taller pago -------------------------------------------------------------


def test_subida_en_taller_pago_rige_con_el_proximo_pago(api, datos, mp):
    vence = date.today() + timedelta(days=20)
    r = _elegir(api, datos, "pro")
    assert r.status_code == 200
    assert r.json()["plan"]["codigo"] == "esencial"
    assert r.json()["plan_proximo"]["codigo"] == "pro"
    assert "whatsapp_automatico" not in r.json()["funciones_efectivas"]

    mp(api, PRECIOS["pro"])
    plan, proximo, vence_en, pagos = _estado()
    assert (plan, proximo) == ("pro", None)
    assert vence_en > vence and [p.estado for p in pagos] == ["aprobado"]


def test_bajada_en_taller_pago_rige_con_el_proximo_pago(api, datos):
    _taller(plan_codigo="pro")
    r = _elegir(api, datos, "esencial")
    assert r.status_code == 409  # 4 de personal no entran en Esencial
    api.delete(f"/api/v1/users/{datos['ids']['mec1']}", headers=datos["h"]["admin"])
    api.delete(f"/api/v1/users/{datos['ids']['mec2']}", headers=datos["h"]["admin"])
    r = _elegir(api, datos, "esencial")
    assert r.status_code == 200, r.text
    assert r.json()["plan"]["codigo"] == "pro"
    assert r.json()["proximo_monto"] == PRECIOS["esencial"]


def test_elegir_el_plan_vigente_cancela_el_cambio_pendiente(api, datos):
    assert _elegir(api, datos, "pro").status_code == 200
    r = _elegir(api, datos, "esencial")
    assert r.status_code == 200
    assert r.json()["plan_proximo"] is None
    assert r.json()["proximo_monto"] == PRECIOS["esencial"]


def test_el_cambio_actualiza_la_preapproval_al_plan_elegido(api, datos, mp, monkeypatch):
    montos = []
    monkeypatch.setattr(cliente_mp, "actualizar_preapproval",
                        lambda token, pid, *, monto, reason: montos.append(monto))
    assert _elegir(api, datos, "pro").status_code == 200
    assert _elegir(api, datos, "esencial").status_code == 200
    assert montos == [Decimal(PRECIOS["pro"]), Decimal(PRECIOS["esencial"])]


def test_la_plataforma_cambia_el_plan_al_instante(api, datos):
    assert _elegir(api, datos, "profesional").status_code == 200
    r = api.put("/api/v1/plataforma/talleres/1/plan", headers=datos["h"]["superadmin"],
                json={"plan": "pro"})
    assert r.status_code == 200, r.text
    assert _estado()[:2] == ("pro", None)


# --- Cobro recurrente con otro monto ----------------------------------------


@pytest.mark.parametrize("cobrado", [PRECIOS["esencial"], "1.00"])
def test_cobro_por_otro_monto_no_extiende_el_plan_caro(api, datos, mp, cobrado):
    vence = date.today() + timedelta(days=20)
    assert _elegir(api, datos, "profesional").status_code == 200
    mp(api, cobrado)
    mp(api, cobrado)  # MP repite el aviso: una sola fila de revisión
    plan, proximo, vence_en, pagos = _estado()
    assert (plan, proximo, vence_en) == ("esencial", "profesional", vence)
    assert [p.estado for p in pagos] == ["pendiente"]
    with SessionLocal() as db:
        filas = list(db.scalars(select(Auditoria).where(
            Auditoria.entidad == "pago_suscripcion", Auditoria.entidad_id == pagos[0].id)))
    assert len(filas) == 1
    assert "revisión" in filas[0].detalle and PRECIOS["profesional"] in filas[0].detalle


def test_cobro_por_el_monto_del_plan_extiende(api, datos, mp):
    mp(api, PRECIOS["esencial"])
    plan, _, vence_en, pagos = _estado()
    assert plan == "esencial" and [p.estado for p in pagos] == ["aprobado"]
    assert vence_en > date.today() + timedelta(days=20)


# --- Fin de demo con más personal que Esencial -------------------------------


@pytest.mark.parametrize("dias_vencida", [2, 10])  # solo lectura y suspendida
def test_demo_vencida_con_4_personas_puede_pasar_a_esencial(api, datos, mp, dias_vencida):
    _taller(tipo_acceso="demo", plan_codigo="pro",
            suscripcion_vence_en=date.today() - timedelta(days=dias_vencida))
    h = datos["h"]["admin"]
    assert _elegir(api, datos, "esencial").status_code == 409

    # El admin ve y da de baja personal aunque el taller esté bloqueado.
    assert api.get("/api/v1/users", headers=h).status_code == 200
    for clave in ("mec1", "mec2"):
        r = api.delete(f"/api/v1/users/{datos['ids'][clave]}", headers=h)
        assert r.status_code == 200, r.text
    r = _elegir(api, datos, "esencial")
    assert r.status_code == 200, r.text
    assert r.json()["proximo_monto"] == PRECIOS["esencial"]

    mp(api, PRECIOS["esencial"])
    plan, proximo, vence_en, _ = _estado()
    assert (plan, proximo) == ("esencial", None)
    assert vence_en > date.today()


def test_la_baja_de_personal_bloqueada_sigue_cerrada_para_el_resto(api, datos):
    _taller(tipo_acceso="demo", plan_codigo="pro",
            suscripcion_vence_en=date.today() - timedelta(days=2))
    h = datos["h"]["admin"]
    # Recepción no da de baja; el admin no crea ni edita personal.
    r = api.delete(f"/api/v1/users/{datos['ids']['mec1']}", headers=datos["h"]["recepcion"])
    assert r.status_code == 403
    r = api.put(f"/api/v1/users/{datos['ids']['mec1']}", headers=h, json={"activo": False})
    assert r.status_code == 403
    r = api.post("/api/v1/users", headers=h, json={
        "nombre": "Mec", "apellido": "Nuevo", "email": "nuevo@x.com",
        "password": "Clave1234", "rol": "mecanico"})
    assert r.status_code == 403


def test_con_un_plan_chico_elegido_no_se_suma_personal_con_el_grande(api, datos):
    _taller(plan_codigo="pro")
    h = datos["h"]["admin"]
    for clave in ("mec1", "mec2"):
        assert api.delete(f"/api/v1/users/{datos['ids'][clave]}", headers=h).status_code == 200
    assert _elegir(api, datos, "esencial").status_code == 200
    r = api.post("/api/v1/users", headers=h, json={
        "nombre": "Mec", "apellido": "Nuevo", "email": "nuevo@x.com",
        "password": "Clave1234", "rol": "mecanico"})
    assert r.status_code == 409
    assert "hasta 2 usuarios" in r.json()["detail"]
    # Reactivar tampoco: el cupo es el del plan que se va a pagar.
    r = api.put(f"/api/v1/users/{datos['ids']['mec1']}", headers=h, json={"activo": True})
    assert r.status_code == 409


# --- Pago manual con el plan próximo ----------------------------------------


def _pago_manual(api, datos, monto):
    r = api.post("/api/v1/plataforma/talleres/1/pagos", headers=datos["h"]["superadmin"],
                 json={"monto": monto, "meses": 1})
    assert r.status_code == 201, r.text


def test_pago_manual_al_precio_viejo_extiende_pero_no_aplica_el_plan_proximo(api, datos):
    vence = date.today() + timedelta(days=20)
    assert _elegir(api, datos, "profesional").status_code == 200
    _pago_manual(api, datos, PRECIOS["esencial"])
    plan, proximo, vence_en, _ = _estado()
    assert (plan, proximo) == ("esencial", "profesional")
    assert vence_en > vence


def test_pago_manual_al_precio_del_plan_proximo_lo_aplica(api, datos):
    assert _elegir(api, datos, "profesional").status_code == 200
    _pago_manual(api, datos, PRECIOS["profesional"])
    plan, proximo, _, _ = _estado()
    assert (plan, proximo) == ("profesional", None)
