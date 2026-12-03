"""Repuestos (T07): borrar uno con avisos de stock y ajustar el stock en una
sola transacción.

A — ``notificaciones_internas.repuesto_id`` es una FK sin ``ondelete``: en
Postgres un repuesto con un aviso de stock bajo no se podía borrar (409
genérico) y en SQLite, con las FK apagadas, quedaban avisos huérfanos. Ahora
el borrado desvincula los avisos (quedan como historial, el mensaje trae
nombre y código). La app ya activa las FK de SQLite (app.db.session), así
que estos tests fallan igual en los dos motores sin el fix.

B — ``update_repuesto`` commiteaba los campos y después movía el stock en otra
transacción, por delta calculado con un stock leído antes. Ahora campos y
stock van juntos y el stock se fija en el valor absoluto pedido.
"""
import threading
import time
from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import event, select, text

from app.api.v1.repuestos import service
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Orden, Repuesto, Usuario, Vehiculo
from app.models.detalle_orden import DetalleOrden
from app.models.notificacion import NotificacionInterna
from app.models.usuario import RolUsuario
from app.schemas.repuesto import RepuestoUpdate


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(
            nombre="Admin", apellido="Taller", email="admin@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.administrador,
        )
        cliente = Cliente(nombre="Juan", apellido="Perez", dni="30111222", email="j@x.com")
        db.add_all([admin, cliente])
        db.flush()
        vehiculo = Vehiculo(cliente_id=cliente.id, patente="ABC123", marca="VW", modelo="Gol")
        # stock 6, mínimo 5: un ajuste a 4 cruza el umbral y crea un aviso.
        repuesto = Repuesto(
            codigo="ACEITE5W30", nombre="Aceite 5W30", stock=6, stock_minimo=5,
            precio=Decimal("1500.00"),
        )
        db.add_all([vehiculo, repuesto])
        db.flush()
        orden = Orden(
            cliente_id=cliente.id, vehiculo_id=vehiculo.id, creado_por_id=admin.id,
            codigo="OT-REP-1", estado="pendiente", descripcion_ingreso="Cambio de aceite",
        )
        db.add(orden)
        db.commit()
        return {
            "h": {"Authorization": "Bearer " + create_access_token(admin.id)},
            "repuesto": repuesto.id,
            "orden": orden.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _url(datos) -> str:
    return f"/api/v1/repuestos/{datos['repuesto']}"


def _repuesto(datos) -> Repuesto | None:
    with SessionLocal() as db:
        return db.get(Repuesto, datos["repuesto"])


def _avisos() -> list[NotificacionInterna]:
    with SessionLocal() as db:
        return list(db.scalars(select(NotificacionInterna)).all())


# --- A. Borrado con avisos ------------------------------------------------------


def test_borrar_un_repuesto_con_avisos_no_deja_huerfanos(api, datos):
    r = api.put(_url(datos), headers=datos["h"], json={"stock": 4})
    assert r.status_code == 200, r.text
    assert [a.repuesto_id for a in _avisos()] == [datos["repuesto"]]

    r = api.delete(_url(datos), headers=datos["h"])
    assert r.status_code in (200, 204), r.text
    assert _repuesto(datos) is None
    avisos = _avisos()
    # El aviso queda como historial, sin apuntar a un repuesto que no existe.
    assert len(avisos) == 1
    assert avisos[0].repuesto_id is None
    assert "Aceite 5W30" in avisos[0].mensaje


def test_un_repuesto_usado_en_ordenes_sigue_sin_borrarse(api, datos):
    with SessionLocal() as db:
        db.add(DetalleOrden(orden_id=datos["orden"], repuesto_id=datos["repuesto"],
                            descripcion="Aceite", cantidad=1, precio_unitario=Decimal("1500")))
        db.commit()
    r = api.delete(_url(datos), headers=datos["h"])
    assert r.status_code == 409
    assert "se usó en órdenes" in r.json()["detail"]
    assert _repuesto(datos) is not None


# --- B. Ajuste en una sola transacción ------------------------------------------


def test_un_patch_con_stock_invalido_no_guarda_el_precio(datos):
    """El schema ya rechaza stock < 0 (422); el service tampoco deja nada a
    medias si igual le llega (p. ej. desde otro caller)."""
    datos_update = RepuestoUpdate.model_construct(precio=Decimal("9999.00"), stock=-1)
    with SessionLocal() as db:
        with pytest.raises(HTTPException) as error:
            service.update_repuesto(db, datos["repuesto"], datos_update)
        assert error.value.status_code == 409
    repuesto = _repuesto(datos)
    assert repuesto.precio == Decimal("1500.00")
    assert repuesto.stock == 6


def test_un_patch_con_codigo_repetido_no_guarda_el_precio_ni_el_stock(api, datos):
    with SessionLocal() as db:
        db.add(Repuesto(codigo="FILTRO", nombre="Filtro", stock=1, precio=Decimal("10")))
        db.commit()
    r = api.put(_url(datos), headers=datos["h"],
                json={"precio": "9999.00", "stock": 2, "codigo": "FILTRO"})
    assert r.status_code == 409
    repuesto = _repuesto(datos)
    assert (repuesto.precio, repuesto.stock) == (Decimal("1500.00"), 6)


def test_precio_y_stock_juntos(api, datos):
    r = api.put(_url(datos), headers=datos["h"], json={"precio": "1800.00", "stock": 10})
    assert r.status_code == 200, r.text
    repuesto = _repuesto(datos)
    assert (repuesto.precio, repuesto.stock) == (Decimal("1800.00"), 10)


@pytest.mark.solo_sqlite
def test_el_ajuste_absoluto_respeta_el_valor_pedido(api, datos):
    """Una orden descuenta 2 justo antes de que el ajuste escriba el stock:
    el resultado es el valor pedido, no "pedido - 2" (con el delta calculado
    sobre el stock leído antes, quedaba 5 en vez de 7). En Postgres la otra
    conexión esperaría el lock de la request: ahí lo cubre el test de abajo."""
    estado = {"hecho": False}

    def descuento_concurrente(conexion, _cursor, sentencia, _params, _contexto, _many):
        if estado["hecho"] or not sentencia.lstrip().upper().startswith("UPDATE REPUESTOS"):
            return
        estado["hecho"] = True
        with engine.begin() as otra:
            otra.execute(
                text("UPDATE repuestos SET stock = stock - 2 WHERE id = :id"),
                {"id": datos["repuesto"]},
            )

    event.listen(engine, "before_cursor_execute", descuento_concurrente)
    try:
        r = api.put(_url(datos), headers=datos["h"], json={"stock": 7})
    finally:
        event.remove(engine, "before_cursor_execute", descuento_concurrente)
    assert estado["hecho"]
    assert r.status_code == 200, r.text
    assert r.json()["stock"] == 7
    assert _repuesto(datos).stock == 7


@pytest.mark.solo_postgres
def test_postgres_el_ajuste_espera_a_la_orden_y_fija_el_valor_pedido(api, datos):
    """Una orden tiene la fila del repuesto tomada (descontó 2 sin commitear)
    cuando llega el ajuste a 7: el ajuste espera el lock, relee el stock y
    deja 7. Con el delta calculado sobre el stock leído antes del lock
    (6 → 7 = +1), quedaba 4 + 1 = 5."""
    resultado = {}

    def ajustar():
        r = api.put(_url(datos), headers=datos["h"], json={"stock": 7})
        resultado["status"], resultado["stock"] = r.status_code, r.json().get("stock")

    with engine.connect() as orden:
        orden.execute(
            text("UPDATE repuestos SET stock = stock - 2 WHERE id = :id"),
            {"id": datos["repuesto"]},
        )
        hilo = threading.Thread(target=ajustar)
        hilo.start()
        time.sleep(1)
        assert hilo.is_alive(), "el ajuste no esperó el lock del repuesto"
        orden.commit()
    hilo.join(10)
    assert resultado == {"status": 200, "stock": 7}
    assert _repuesto(datos).stock == 7


def test_el_ajuste_que_cruza_el_minimo_avisa_una_vez(api, datos):
    assert api.put(_url(datos), headers=datos["h"], json={"stock": 4}).status_code == 200
    assert api.put(_url(datos), headers=datos["h"], json={"stock": 3}).status_code == 200
    assert len(_avisos()) == 1
    assert _repuesto(datos).alerta_stock_enviada is True
