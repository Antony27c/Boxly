"""Webhook de Mercado Pago: un cobro aprobado por un monto que ya no es el
vigente (link viejo de un cobro reemitido) queda 'duplicado' para devolver o
revisar, con auditoría, y no paga la orden. Además el webhook bloquea la orden
antes que el pago (mismo orden de locks que el pago local y anular_cobro) y
valida contra la orden releída tras el lock, no contra el identity map."""
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.api.v1.pagos import mercadopago, service
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Auditoria, Cliente, Orden, Pago, Usuario, Vehiculo
from app.models.usuario import RolUsuario


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(nombre="A", apellido="B", email="admin@x.com",
                        password_hash=hash_password("x"), rol=RolUsuario.administrador)
        cliente = Cliente(nombre="Juan", apellido="Perez", dni="12345678", email="juan@x.com")
        db.add_all([admin, cliente])
        db.flush()
        vehiculo = Vehiculo(cliente_id=cliente.id, patente="AB123CD",
                            marca="Ford", modelo="Focus")
        db.add(vehiculo)
        db.flush()
        # Recepción reemitió el cobro: el link viejo de $10.000 quedó
        # rechazado y el vigente es de $12.000.
        orden = Orden(cliente_id=cliente.id, vehiculo_id=vehiculo.id,
                      creado_por_id=admin.id, codigo="ORD-MONTO-1", estado="listo",
                      descripcion_ingreso="Cambio de frenos",
                      costo_final=Decimal("12000.00"))
        db.add(orden)
        db.flush()
        viejo = Pago(orden_id=orden.id, monto=Decimal("10000.00"),
                     estado="rechazado", medio="mercadopago")
        vigente = Pago(orden_id=orden.id, monto=Decimal("12000.00"),
                       estado="pendiente", medio="mercadopago")
        db.add_all([viejo, vigente])
        db.commit()
        return {"orden": orden.id, "viejo": viejo.id, "vigente": vigente.id}


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def mp(monkeypatch):
    fake = SimpleNamespace(
        debug=True, environment="dev", mp_access_token="token",
        mp_webhook_secret=None, frontend_url="http://front.test",
        backend_public_url=None,
    )
    monkeypatch.setattr(service, "get_settings", lambda: fake)

    def informar(payment_id, monto, referencia):
        monkeypatch.setattr(mercadopago, "obtener_pago", lambda *a, **k: {
            "id": payment_id, "status": "approved",
            "transaction_amount": monto, "external_reference": str(referencia),
        })

    return informar


def _webhook(api, payment_id):
    return api.post("/api/v1/pagos/webhook",
                    json={"type": "payment", "data": {"id": payment_id}})


def test_link_viejo_pagado_queda_para_devolver_con_auditoria(api, datos, mp):
    mp("700100", "10000.00", datos["viejo"])
    r = _webhook(api, "700100")
    assert r.status_code == 200, r.text

    with SessionLocal() as db:
        pago = db.get(Pago, datos["viejo"])
        # MP cobró $10.000: no se rechaza en silencio, queda a devolver.
        assert pago.estado == "duplicado"
        assert pago.payment_id == "700100"
        assert db.get(Orden, datos["orden"]).pagada is False
        assert db.get(Pago, datos["vigente"]).estado == "pendiente"
        auditoria = db.query(Auditoria).filter_by(entidad="pago", entidad_id=pago.id).one()
        assert auditoria.ruta == "/api/v1/pagos/webhook"
        assert "700100" in auditoria.detalle
        assert "10000.00" in auditoria.detalle and "12000.00" in auditoria.detalle


def test_pendiente_con_cobro_distinto_al_vigente_queda_para_devolver(api, datos, mp):
    mp("700101", "11000.00", datos["vigente"])
    assert _webhook(api, "700101").status_code == 200
    with SessionLocal() as db:
        assert db.get(Pago, datos["vigente"]).estado == "duplicado"
        assert db.get(Orden, datos["orden"]).pagada is False


def test_link_vigente_pagado_aprueba(api, datos, mp):
    mp("700102", "12000.00", datos["vigente"])
    assert _webhook(api, "700102").status_code == 200
    with SessionLocal() as db:
        assert db.get(Pago, datos["vigente"]).estado == "aprobado"
        assert db.get(Orden, datos["orden"]).pagada is True
        assert db.query(Auditoria).filter_by(entidad="pago").count() == 0


def test_cobro_anulado_mientras_el_webhook_tiene_la_orden_vieja_no_acredita(datos):
    with SessionLocal() as db:
        # La sesión del webhook ya vio la orden con el cobro vigente...
        # (referencia fuerte: si no, el identity map la suelta y se relee).
        vista = db.get(Pago, datos["vigente"]).orden
        assert vista.costo_final == Decimal("12000.00")
        # ...y anular_cobro commitea en el medio.
        with SessionLocal() as otra:
            orden = otra.get(Orden, datos["orden"])
            orden.costo_final = None
            orden.cobro_estado = None
            otra.commit()

        pago = service._pago_bloqueado(db, datos["vigente"], sin_filtro=True)
        service._actualizar_desde_mp(
            db, pago,
            {"id": "700103", "status": "approved", "transaction_amount": "12000.00"},
            "700103", origen="webhook",
        )
        db.commit()

    with SessionLocal() as db:
        assert db.get(Pago, datos["vigente"]).estado == "duplicado"
        assert db.get(Orden, datos["orden"]).pagada is False


def test_webhook_bloquea_la_orden_antes_que_el_pago(api, datos, mp):
    bloqueos = []

    def registrar(estado):
        sentencia = estado.statement
        if estado.is_select and sentencia._for_update_arg is not None:
            bloqueos.append(sentencia.column_descriptions[0]["entity"])

    event.listen(SessionLocal, "do_orm_execute", registrar)
    try:
        mp("700104", "12000.00", datos["vigente"])
        assert _webhook(api, "700104").status_code == 200
    finally:
        event.remove(SessionLocal, "do_orm_execute", registrar)
    assert bloqueos == [Orden, Pago]
