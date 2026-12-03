"""Bajas y pulido (T16): motivo del pago a devolver en la API, búsqueda de
clientes en el servidor, montos con tope, pago manual repetido sin 500 y
correo de Resend o Brevo reconocido en el estado del sistema."""
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.v1.pagos import mercadopago, motivos
from app.api.v1.pagos import service as pagos_service
from app.api.v1.sistema import service as sistema_service
from app.api.v1.suscripcion import service as suscripcion_service
from app.core import email as email_core
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Auditoria, Cliente, Orden, Pago, Taller, Usuario, Vehiculo
from app.models.usuario import RolUsuario


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.get(Taller, 1).suscripcion_vence_en = date.today() + timedelta(days=30)
        admin = Usuario(nombre="A", apellido="B", email="admin@x.com",
                        password_hash=hash_password("x"), rol=RolUsuario.administrador)
        sa = Usuario(nombre="S", apellido="A", email="sa@x.com",
                     password_hash=hash_password("x"), rol=RolUsuario.superadmin)
        juan = Cliente(nombre="Juan", apellido="Perez", dni="12345678",
                       telefono="1155550001", email="juan@correo.com")
        ana = Cliente(nombre="Ana", apellido="Gomez", dni="23456789",
                      telefono="1144440002", email="ana@otro.com")
        db.add_all([admin, sa, juan, ana])
        db.flush()
        vehiculo = Vehiculo(cliente_id=juan.id, patente="AB123CD", marca="Ford", modelo="Focus")
        db.add(vehiculo)
        db.flush()
        orden = Orden(cliente_id=juan.id, vehiculo_id=vehiculo.id, creado_por_id=admin.id,
                      codigo="ORD-T16-1", estado="listo", descripcion_ingreso="Frenos",
                      costo_final=Decimal("12000.00"), cobro_estado="aprobado")
        db.add(orden)
        db.flush()
        viejo = Pago(orden_id=orden.id, monto=Decimal("10000.00"), estado="rechazado",
                     medio="mercadopago")
        db.add(viejo)
        db.commit()
        return {
            "admin": {"Authorization": "Bearer " + create_access_token(admin.id)},
            "sa": {"Authorization": "Bearer " + create_access_token(sa.id)},
            "orden": orden.id,
            "viejo": viejo.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _webhook_aprobado(api, monkeypatch, pago_id, monto, mp_id="800100"):
    fake = SimpleNamespace(debug=True, environment="dev", mp_access_token="token",
                           mp_webhook_secret=None, frontend_url="http://front.test",
                           backend_public_url=None)
    monkeypatch.setattr(pagos_service, "get_settings", lambda: fake)
    monkeypatch.setattr(mercadopago, "obtener_pago", lambda *a, **k: {
        "id": mp_id, "status": "approved", "transaction_amount": monto,
        "external_reference": str(pago_id),
    })
    r = api.post("/api/v1/pagos/webhook", json={"type": "payment", "data": {"id": mp_id}})
    assert r.status_code == 200, r.text


# --- 1. Motivo del pago a devolver -----------------------------------------


def test_el_motivo_del_pago_a_devolver_sale_en_la_api(api, datos, monkeypatch):
    _webhook_aprobado(api, monkeypatch, datos["viejo"], "10000.00")

    r = api.get(f"/api/v1/pagos/{datos['viejo']}", headers=datos["admin"])
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "duplicado"
    assert r.json()["motivo_devolucion"] == "monto_distinto"

    r = api.get(f"/api/v1/ordenes/{datos['orden']}", headers=datos["admin"])
    pago = next(p for p in r.json()["pagos"] if p["id"] == datos["viejo"])
    assert pago["motivo_devolucion"] == "monto_distinto"

    with SessionLocal() as db:
        fila = db.query(Auditoria).filter_by(entidad="pago", entidad_id=datos["viejo"]).one()
        assert motivos.motivo_de_detalle(fila.detalle) == "monto_distinto"


def test_el_motivo_sale_de_la_auditoria_aunque_la_orden_cambie_despues(api, datos, monkeypatch):
    with SessionLocal() as db:
        orden = db.get(Orden, datos["orden"])
        orden.costo_final = None
        orden.cobro_estado = None
        db.commit()
    _webhook_aprobado(api, monkeypatch, datos["viejo"], "10000.00")
    # Después se vuelve a emitir un cobro por el mismo monto del pago: el
    # motivo sigue siendo el que se registró, no el que sugiere el estado.
    with SessionLocal() as db:
        orden = db.get(Orden, datos["orden"])
        orden.costo_final = Decimal("10000.00")
        orden.cobro_estado = "aprobado"
        db.commit()
    r = api.get(f"/api/v1/pagos/{datos['viejo']}", headers=datos["admin"])
    assert r.json()["motivo_devolucion"] == "cobro_anulado"


def test_filas_viejas_sin_codigo_deducen_el_motivo_del_estado(api, datos):
    with SessionLocal() as db:
        db.add(Pago(orden_id=datos["orden"], monto=Decimal("12000.00"), estado="aprobado",
                    medio="efectivo"))
        db.get(Pago, datos["viejo"]).estado = "duplicado"
        db.add(Auditoria(taller_id=1, metodo="POST", ruta="/api/v1/pagos/webhook",
                         entidad="pago", entidad_id=datos["viejo"], estado_http=200,
                         detalle="Pago online 1 aprobado en Mercado Pago pero la orden ya estaba paga"))
        db.commit()
    r = api.get(f"/api/v1/pagos/{datos['viejo']}", headers=datos["admin"])
    assert r.json()["motivo_devolucion"] == "orden_pagada"


def test_un_pago_que_no_es_a_devolver_no_tiene_motivo(api, datos):
    r = api.get(f"/api/v1/pagos/{datos['viejo']}", headers=datos["admin"])
    assert r.json()["motivo_devolucion"] is None


# --- 2. Búsqueda de clientes en el servidor ---------------------------------


@pytest.mark.parametrize("q", ["juan@corr", "1155550", "Perez", "12345"])
def test_la_busqueda_de_clientes_es_del_servidor_y_paginada(api, datos, q):
    r = api.get("/api/v1/clientes", headers=datos["admin"], params={"q": q, "limit": 20})
    assert r.status_code == 200
    assert [c["nombre"] for c in r.json()] == ["Juan"]
    assert r.headers["X-Total-Count"] == "1"


def test_la_busqueda_de_vehiculos_acepta_q(api, datos):
    r = api.get("/api/v1/vehiculos", headers=datos["admin"], params={"q": "focus", "limit": 20})
    assert [v["patente"] for v in r.json()] == ["AB123CD"]


# --- 3. Montos con tope -------------------------------------------------------


@pytest.mark.parametrize("monto", ["1e20", "10000000000000", "100.123"])
def test_montos_fuera_de_rango_dan_422(api, datos, monto):
    r = api.put("/api/v1/plataforma/planes/pro", headers=datos["sa"],
                json={"precio_mensual": monto})
    assert r.status_code == 422, r.text
    r = api.post("/api/v1/plataforma/talleres/1/pagos", headers=datos["sa"],
                 json={"monto": monto})
    assert r.status_code == 422, r.text


# --- 4. Pago manual sin 500 ---------------------------------------------------


def test_pago_manual_que_no_se_pudo_registrar_da_409(api, datos, monkeypatch):
    monkeypatch.setattr(suscripcion_service, "registrar_pago", lambda *a, **k: None)
    r = api.post("/api/v1/plataforma/talleres/1/pagos", headers=datos["sa"],
                 json={"monto": "35000.00"})
    assert r.status_code == 409, r.text


# --- 5. Estado del sistema: Resend y Brevo ------------------------------------


@pytest.mark.parametrize(
    "config, esperado",
    [
        ({"resend_api_key": "re_x"}, True),
        ({"brevo_api_key": "xkeysib", "smtp_from_email": "avisos@boxly.com"}, True),
        ({"brevo_api_key": "xkeysib"}, False),
        ({"smtp_user": "u", "smtp_password": "p"}, True),
        ({}, False),
    ],
)
def test_el_estado_del_sistema_reconoce_el_proveedor_de_correo(monkeypatch, config, esperado):
    base = {"resend_api_key": "", "brevo_api_key": "", "smtp_user": "", "smtp_password": "",
            "smtp_from_email": "", "mp_access_token": ""}
    fake = SimpleNamespace(**{**base, **config})
    monkeypatch.setattr(email_core, "get_settings", lambda: fake)
    monkeypatch.setattr(sistema_service, "get_settings", lambda: fake)
    assert sistema_service.SistemaService()._integraciones().email is esperado


def test_los_motivos_de_varios_pagos_se_cargan_con_una_sola_query(datos):
    """cargar_motivos resuelve el lote sin una query de auditoría por pago."""
    from sqlalchemy import event

    with SessionLocal() as db:
        orden = db.get(Orden, datos["orden"])
        for _ in range(3):
            pago = Pago(orden_id=orden.id, monto=Decimal("10000.00"), estado="duplicado",
                        medio="mercadopago")
            db.add(pago)
            db.flush()
            db.add(Auditoria(taller_id=1, metodo="POST", ruta="/api/v1/pagos/webhook",
                             entidad="pago", entidad_id=pago.id, estado_http=200,
                             detalle=motivos.detalle_con_motivo("cobro_anulado", "x")))
        db.commit()
        pagos = list(db.get(Orden, datos["orden"]).pagos)
        consultas = []
        evento = lambda conn, cur, stmt, *a: consultas.append(stmt)  # noqa: E731
        event.listen(engine, "before_cursor_execute", evento)
        try:
            motivos.cargar_motivos(db, pagos)
        finally:
            event.remove(engine, "before_cursor_execute", evento)
        assert [p.motivo_devolucion for p in pagos].count("cobro_anulado") == 3
        assert len([q for q in consultas if "auditoria" in q.lower()]) == 1


def test_un_pago_sin_motivo_cargado_no_consulta_nada(datos):
    from app.schemas.pago import PagoResponse

    with SessionLocal() as db:
        pago = db.get(Pago, datos["viejo"])
        pago.estado = "duplicado"
        assert PagoResponse.model_validate(pago).motivo_devolucion is None
