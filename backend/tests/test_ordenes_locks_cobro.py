"""Locks de la orden y una sola vía para emitir el cobro (T03).

A — Stock: editar_orden (cancelar), agregar/cotizar/quitar línea y el cobro
toman la orden con FOR UPDATE y la releen (``populate_existing``). Sin eso,
con READ COMMITTED dos requests leían la orden abierta y las dos devolvían
el stock. SQLite no tiene FOR UPDATE: acá la carrera se reproduce dejando la
orden vieja en la sesión (como el pre-check del router) mientras otra sesión
commitea; el test contra Postgres real (al final) se corre si está
``BOXLY_TEST_POSTGRES_URL``.

B — Cobro: POST /cobro, POST /cobro/aprobar y PATCH costo_final pasan por
``OrdenService._fijar_cobro``: líneas cotizadas, no reemitir un cobro
aprobado sin anularlo, sin pagos pendientes y monto > 0.
"""
import os
import threading
import time
from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.api.v1.ordenes import repository as orden_repo_mod
from app.api.v1.ordenes.service import orden_service
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Orden, Pago, Repuesto, Usuario, Vehiculo
from app.models.detalle_orden import DetalleOrden
from app.models.usuario import RolUsuario
from app.schemas.detalle_orden import DetalleOrdenCreate
from app.schemas.orden import OrdenUpdate

CANCELAR = OrdenUpdate(estado="cancelado", comentario_cambio="El cliente no vuelve")


def _cargar(fabrica, n: str = "") -> dict:
    """Admin, una orden en diagnóstico con 2 de 5 aceites y una orden lista.

    `n` distingue los datos de cada corrida en una base Postgres que no se
    vacía entre tests.
    """
    with fabrica() as db:
        admin = Usuario(
            nombre="Admin", apellido="Taller", email=f"admin{n}@x.com",
            password_hash=hash_password("x"), rol=RolUsuario.administrador,
        )
        cliente = Cliente(nombre="Juan", apellido="Perez", dni=f"30{n or 111222}", email=f"j{n}@x.com")
        db.add_all([admin, cliente])
        db.flush()
        vehiculo = Vehiculo(cliente_id=cliente.id, patente=f"AB{n or 123}", marca="VW", modelo="Gol")
        repuesto = Repuesto(codigo=f"ACE-{n}", nombre="Aceite", stock=3, precio=Decimal("1500.00"))
        db.add_all([vehiculo, repuesto])
        db.flush()
        trabajo = Orden(
            cliente_id=cliente.id, vehiculo_id=vehiculo.id, creado_por_id=admin.id,
            codigo=f"OT-1{n}", estado="en_diagnostico", descripcion_ingreso="Cambio de aceite",
        )
        lista = Orden(
            cliente_id=cliente.id, vehiculo_id=vehiculo.id, creado_por_id=admin.id,
            codigo=f"OT-2{n}", estado="listo", descripcion_ingreso="Cambio de frenos",
        )
        db.add_all([trabajo, lista])
        db.flush()
        linea = DetalleOrden(
            orden_id=trabajo.id, repuesto_id=repuesto.id, descripcion="Aceite",
            cantidad=2, precio_unitario=Decimal("1500.00"),
        )
        db.add_all([
            linea,
            DetalleOrden(orden_id=lista.id, descripcion="Mano de obra", cantidad=1,
                         precio_unitario=Decimal("20000.00")),
        ])
        db.commit()
        return {
            "admin": admin.id,
            "h": {"Authorization": "Bearer " + create_access_token(admin.id)},
            "trabajo": trabajo.id,
            "lista": lista.id,
            "linea": linea.id,
            "repuesto": repuesto.id,
        }


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return _cargar(SessionLocal)


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _stock(datos, fabrica=SessionLocal) -> int:
    with fabrica() as db:
        return db.get(Repuesto, datos["repuesto"]).stock


def _devoluciones(datos, fabrica=SessionLocal) -> int:
    with fabrica() as db:
        return sum(
            h.comentario == "Stock devuelto por cancelación"
            for h in orden_repo_mod.orden_repository.obtener_historial(db, datos["trabajo"])
        )


def _admin(db, datos) -> Usuario:
    return db.get(Usuario, datos["admin"])


# --- A. Stock: la orden se relee con lock ------------------------------------


def test_cancelar_dos_veces_no_devuelve_el_stock_dos_veces(datos):
    """La segunda request tenía la orden 'en_diagnostico' en su sesión (la
    leyó antes de que la primera commiteara): al tomar el lock la relee
    cancelada y el mismo estado con comentario queda solo como comentario,
    sin devolver el stock otra vez."""
    with SessionLocal() as tarde:
        # Se guarda la referencia: si no, la identity map (débil) la suelta.
        previa = orden_service.obtener_detalle_orden(tarde, datos["trabajo"])
        with SessionLocal() as primera:
            orden_service.editar_orden(primera, datos["trabajo"], CANCELAR, datos["admin"])
        assert _stock(datos) == 5
        assert previa.estado == "en_diagnostico"  # la copia vieja de la sesión

        orden_service.editar_orden(tarde, datos["trabajo"], CANCELAR, datos["admin"])
    assert _stock(datos) == 5
    assert _devoluciones(datos) == 1


def test_cancelar_dos_veces_por_la_api(api, datos):
    url = f"/api/v1/ordenes/{datos['trabajo']}"
    cuerpo = {"estado": "cancelado", "comentario_cambio": "No vuelve"}
    assert api.patch(url, headers=datos["h"], json=cuerpo).status_code == 200
    assert api.patch(url, headers=datos["h"], json=cuerpo).status_code == 200
    assert _stock(datos) == 5
    assert _devoluciones(datos) == 1


def test_quitar_la_misma_linea_dos_veces_no_devuelve_el_stock_dos_veces(datos, monkeypatch):
    """Las dos requests encontraron la línea; la que llega tarde borra 0 filas
    y responde 404 sin devolver stock."""
    original = orden_repo_mod.OrdenRepository.obtener_detalle
    corrida = {"hecha": False}

    def leer_y_dejar_pasar_a_la_otra(self, db, orden_id, detalle_id):
        detalle = original(self, db, orden_id, detalle_id)
        if not corrida["hecha"]:
            corrida["hecha"] = True
            with SessionLocal() as primera:
                orden_service.quitar_detalle(primera, orden_id, detalle_id, datos["admin"])
        return detalle

    monkeypatch.setattr(
        orden_repo_mod.OrdenRepository, "obtener_detalle", leer_y_dejar_pasar_a_la_otra
    )
    with SessionLocal() as tarde:
        with pytest.raises(HTTPException) as error:
            orden_service.quitar_detalle(tarde, datos["trabajo"], datos["linea"], datos["admin"])
        assert error.value.status_code == 404
    assert corrida["hecha"]
    assert _stock(datos) == 5


def test_quitar_dos_veces_por_la_api(api, datos):
    url = f"/api/v1/ordenes/{datos['trabajo']}/detalles/{datos['linea']}"
    assert api.delete(url, headers=datos["h"]).status_code == 200
    assert api.delete(url, headers=datos["h"]).status_code == 404
    assert _stock(datos) == 5


def test_agregar_linea_con_el_cobro_recien_emitido_da_409(datos):
    """agregar_detalle en paralelo con emitir_cobro: la orden vieja de la
    sesión no tenía cobro; con el lock se relee y la línea no entra."""
    with SessionLocal() as tarde:
        # Se guarda la referencia: si no, la identity map (débil) la suelta.
        previa = orden_service.obtener_detalle_orden(tarde, datos["lista"])
        with SessionLocal() as otra:
            orden_service.emitir_cobro(otra, datos["lista"], Decimal("20000"), _admin(otra, datos))
        assert previa.cobro_estado is None  # la copia vieja de la sesión

        linea = DetalleOrdenCreate(descripcion="Lavado", cantidad=1, precio_unitario=Decimal("5"))
        with pytest.raises(HTTPException) as error:
            orden_service.agregar_detalle(tarde, datos["lista"], linea, _admin(tarde, datos))
        assert error.value.status_code == 409
        assert error.value.codigo == "cobro_emitido"
    with SessionLocal() as db:
        assert len(db.get(Orden, datos["lista"]).detalles) == 1


def test_el_lock_no_pisa_cambios_pendientes(datos):
    """``populate_existing`` relee la orden: el flush previo conserva lo que
    la request ya había cambiado sin commitear."""
    with SessionLocal() as db:
        orden = orden_service.obtener_detalle_orden(db, datos["trabajo"])
        orden.diagnostico = "Pérdida de aceite"
        assert orden_service._orden_bloqueada(db, datos["trabajo"]).diagnostico == "Pérdida de aceite"


# --- B. Cobro: una sola vía ---------------------------------------------------


def _emitir(api, datos, monto="20000"):
    return api.post(f"/api/v1/ordenes/{datos['lista']}/cobro", headers=datos["h"], json={"monto": monto})


def _aprobar(api, datos, monto="20000"):
    return api.post(
        f"/api/v1/ordenes/{datos['lista']}/cobro/aprobar", headers=datos["h"], json={"monto": monto}
    )


def _patch(api, datos, monto="20000"):
    return api.patch(f"/api/v1/ordenes/{datos['lista']}", headers=datos["h"], json={"costo_final": monto})


RUTAS = pytest.mark.parametrize("ruta", [_emitir, _aprobar, _patch], ids=["emitir", "aprobar", "patch"])


@RUTAS
def test_no_se_reemite_un_cobro_aprobado(api, datos, ruta):
    assert _emitir(api, datos).status_code == 200
    r = ruta(api, datos, "25000")
    assert r.status_code == 409, r.text
    assert r.json()["codigo"] == "cobro_emitido"
    with SessionLocal() as db:
        assert db.get(Orden, datos["lista"]).costo_final == Decimal("20000.00")


@RUTAS
def test_el_mismo_monto_otra_vez_no_reemite_ni_reavisa(api, datos, ruta, monkeypatch):
    """Doble clic: el cobro ya emitido por ese monto queda igual, sin otro aviso."""
    avisos = []
    monkeypatch.setattr(type(orden_service), "_avisar_cobro", lambda self, orden, bt: avisos.append(orden.id))
    assert _emitir(api, datos).status_code == 200
    with SessionLocal() as db:
        emitido_en = db.get(Orden, datos["lista"]).cobro_aprobado_en
    r = ruta(api, datos, "20000.00")
    assert r.status_code == 200, r.text
    assert avisos == [datos["lista"]]
    with SessionLocal() as db:
        assert db.get(Orden, datos["lista"]).cobro_aprobado_en == emitido_en


def test_anulado_se_puede_volver_a_emitir(api, datos):
    assert _emitir(api, datos).status_code == 200
    with SessionLocal() as db:
        db.add(Pago(orden_id=datos["lista"], monto=Decimal("20000"), estado="pendiente"))
        db.commit()
    assert api.post(f"/api/v1/ordenes/{datos['lista']}/cobro/anular", headers=datos["h"]).status_code == 200
    r = _emitir(api, datos, "18000")
    assert r.status_code == 200, r.text
    assert Decimal(str(r.json()["costo_final"])) == Decimal("18000")
    with SessionLocal() as db:
        assert {p.estado for p in db.get(Orden, datos["lista"]).pagos} == {"rechazado"}


@RUTAS
def test_con_lineas_sin_cotizar_no_hay_cobro(api, datos, ruta):
    with SessionLocal() as db:
        db.add(DetalleOrden(orden_id=datos["lista"], descripcion="Revisión", cantidad=1))
        db.commit()
    r = ruta(api, datos)
    assert r.status_code == 409, r.text
    assert r.json()["detail"] == "Hay trabajos sin cotizar"
    with SessionLocal() as db:
        assert db.get(Orden, datos["lista"]).cobro_estado is None


@RUTAS
def test_con_un_pago_pendiente_no_hay_cobro(api, datos, ruta):
    with SessionLocal() as db:
        db.add(Pago(orden_id=datos["lista"], monto=Decimal("20000"), estado="pendiente"))
        db.commit()
    r = ruta(api, datos)
    assert r.status_code == 409, r.text
    assert "pago pendiente" in r.json()["detail"]


@RUTAS
@pytest.mark.parametrize("monto", ["0", "-5", "10.123", "10000000000000"])
def test_monto_invalido_da_422(api, datos, ruta, monto):
    assert ruta(api, datos, monto).status_code == 422


@RUTAS
def test_orden_no_lista_no_se_cobra(api, datos, ruta):
    with SessionLocal() as db:
        db.get(Orden, datos["lista"]).estado = "en_diagnostico"
        db.commit()
    assert ruta(api, datos).status_code == 400


@RUTAS
def test_las_tres_rutas_pasan_por_la_misma_validacion(api, datos, ruta, monkeypatch):
    llamadas = []
    original = type(orden_service)._fijar_cobro

    def espiar(self, orden, monto, usuario_id):
        llamadas.append((orden.id, monto))
        return original(self, orden, monto, usuario_id)

    monkeypatch.setattr(type(orden_service), "_fijar_cobro", espiar)
    r = ruta(api, datos)
    assert r.status_code == 200, r.text
    assert llamadas == [(datos["lista"], Decimal("20000"))]
    cuerpo = r.json()
    assert cuerpo["cobro_estado"] == "aprobado"
    # Quien emite fija el monto: la "propuesta" queda coherente con el cobro.
    assert Decimal(str(cuerpo["monto_propuesto"])) == Decimal("20000")
    assert cuerpo["cobro_propuesto_por_nombre"] == cuerpo["cobro_aprobado_por_nombre"]


def test_aprobar_una_propuesta_vieja_la_conserva_y_anular_la_limpia(api, datos):
    with SessionLocal() as db:
        orden = db.get(Orden, datos["lista"])
        orden.cobro_estado, orden.monto_propuesto = "pendiente", Decimal("19000")
        db.commit()
    r = api.post(f"/api/v1/ordenes/{datos['lista']}/cobro/aprobar", headers=datos["h"], json={})
    assert r.status_code == 200, r.text
    assert Decimal(str(r.json()["costo_final"])) == Decimal("19000")
    r = api.post(f"/api/v1/ordenes/{datos['lista']}/cobro/anular", headers=datos["h"])
    assert r.status_code == 200
    assert r.json()["monto_propuesto"] is None and r.json()["cobro_estado"] is None


# --- Postgres real: el lock serializa de verdad --------------------------------

URL_PG = os.environ.get("BOXLY_TEST_POSTGRES_URL")


def _postgres():
    """Motor contra una base Postgres ya migrada (``alembic upgrade head``)."""
    motor = create_engine(URL_PG)
    return motor, sessionmaker(bind=motor, autoflush=False, class_=Session)


def _sufijo() -> str:
    return f"{time.time_ns() % 1_000_000:06d}"


@pytest.mark.skipif(not URL_PG, reason="sin BOXLY_TEST_POSTGRES_URL")
def test_postgres_dos_cancelar_a_la_vez_devuelven_el_stock_una_vez():
    """Con la orden bloqueada por una transacción, un segundo "Cancelar"
    queda esperando el lock; cuando entra ve la orden cancelada (queda solo
    el comentario) y el stock sube una sola vez."""
    motor, fabrica = _postgres()
    try:
        datos = _cargar(fabrica, _sufijo())
        resultado = {}

        def segunda():
            with fabrica() as db:
                try:
                    orden_service.editar_orden(db, datos["trabajo"], CANCELAR, datos["admin"])
                    resultado["status"] = 200
                except HTTPException as exc:
                    resultado["status"] = exc.status_code

        with fabrica() as primera:
            orden_repo_mod.orden_repository.obtener_bloqueada(primera, datos["trabajo"])
            hilo = threading.Thread(target=segunda)
            hilo.start()
            time.sleep(1)
            assert hilo.is_alive(), "la segunda request no esperó el lock de la orden"
            orden_service.editar_orden(primera, datos["trabajo"], CANCELAR, datos["admin"])
        hilo.join(10)
        assert resultado == {"status": 200}
        assert _stock(datos, fabrica) == 5
        assert _devoluciones(datos, fabrica) == 1
    finally:
        motor.dispose()


@pytest.mark.skipif(not URL_PG, reason="sin BOXLY_TEST_POSTGRES_URL")
def test_postgres_quitar_la_misma_linea_a_la_vez_devuelve_el_stock_una_vez():
    motor, fabrica = _postgres()
    try:
        datos = _cargar(fabrica, _sufijo())
        barrera = threading.Barrier(4)
        resultados = []

        def quitar():
            with fabrica() as db:
                barrera.wait()
                try:
                    orden_service.quitar_detalle(db, datos["trabajo"], datos["linea"], datos["admin"])
                    resultados.append(200)
                except HTTPException as exc:
                    resultados.append(exc.status_code)

        hilos = [threading.Thread(target=quitar) for _ in range(4)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(10)
        assert sorted(resultados) == [200, 404, 404, 404]
        assert _stock(datos, fabrica) == 5
    finally:
        motor.dispose()
