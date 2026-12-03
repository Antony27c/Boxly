"""Órdenes que escalan: listado por alcance y paginado, sin N+1 y código correlativo.

- ``GET /ordenes`` filtra por ``alcance`` (vigentes / cerradas) y ``vehiculo_id``,
  pagina con ``limit``/``offset`` y devuelve el total en ``X-Total-Count``.
- Las líneas (repuesto) y el historial (usuario) no hacen una query por fila,
  tampoco en el portal.
- ``siguiente_codigo`` sale de una query de máximo, ignora códigos no
  numéricos y, si dos altas chocan, el índice único hace reintentar.
"""

from contextlib import contextmanager
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

from app.api.v1.ordenes.repository import orden_repository
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Orden, Pago, Repuesto, Usuario, Vehiculo
from app.models.detalle_orden import DetalleOrden
from app.models.orden import Historial_estado
from app.models.usuario import RolUsuario

BASE = "/api/v1/ordenes"
INICIO = datetime(2026, 3, 1, 12, 0)


@contextmanager
def contar_queries():
    n = [0]

    def _listener(*_args):
        n[0] += 1

    event.listen(engine, "before_cursor_execute", _listener)
    try:
        yield n
    finally:
        event.remove(engine, "before_cursor_execute", _listener)


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(nombre="Ada", apellido="Min", email="admin@x.com",
                        password_hash=hash_password("x"), rol=RolUsuario.administrador)
        mecanico = Usuario(nombre="Meca", apellido="Nico", email="mec@x.com",
                           password_hash=hash_password("x"), rol=RolUsuario.mecanico)
        inactivo = Usuario(nombre="Ex", apellido="Mec", email="ex@x.com", activo=False,
                           password_hash=hash_password("x"), rol=RolUsuario.mecanico)
        cliente = Cliente(nombre="Juan", apellido="Perez", dni="1", email="j@x.com")
        db.add_all([admin, mecanico, inactivo, cliente])
        db.flush()
        cuenta = Usuario(nombre="Juan", apellido="Perez", email="juan@x.com",
                         password_hash=hash_password("x"), rol=RolUsuario.cliente,
                         cliente_id=cliente.id)
        auto = Vehiculo(cliente_id=cliente.id, patente="AA111AA", marca="Fiat", modelo="Uno")
        otro_auto = Vehiculo(cliente_id=cliente.id, patente="BB222BB", marca="VW", modelo="Gol")
        db.add_all([cuenta, auto, otro_auto])
        db.commit()

        def header(usuario):
            return {"Authorization": "Bearer " + create_access_token(usuario.id)}

        return {
            "h": header(admin), "h_portal": header(cuenta),
            "admin": admin.id, "mecanico": mecanico.id, "inactivo": inactivo.id,
            "cliente": cliente.id, "auto": auto.id, "otro_auto": otro_auto.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _orden(db, datos, n, estado="ingresado", vehiculo=None, **campos):
    orden = Orden(
        cliente_id=datos["cliente"], vehiculo_id=vehiculo or datos["auto"],
        creado_por_id=datos["admin"], codigo=f"OT-{2000 + n}", estado=estado,
        descripcion_ingreso=f"Trabajo {n}", fecha_ingreso=INICIO + timedelta(hours=n),
        **campos,
    )
    db.add(orden)
    db.flush()
    return orden


def _codigos(respuesta):
    return [o["codigo"] for o in respuesta.json()]


# --- alcance, filtros y paginación --------------------------------------------

def test_vigentes_trae_abiertas_y_cerradas_con_cobro_abierto(api, datos):
    with SessionLocal() as db:
        _orden(db, datos, 1, "ingresado")
        _orden(db, datos, 2, "listo")
        _orden(db, datos, 3, "entregado")  # cerrada y sin cobro: no es vigente
        _orden(db, datos, 4, "cancelado")
        # Entregada con cobro aprobado y sin pagar: sigue "por cobrar".
        _orden(db, datos, 5, "entregado", cobro_estado="aprobado", costo_final=Decimal("500"))
        pagada = _orden(db, datos, 6, "entregado", cobro_estado="aprobado",
                        costo_final=Decimal("700"))
        db.add(Pago(orden_id=pagada.id, monto=Decimal("700"), estado="aprobado"))
        _orden(db, datos, 7, "entregado", cobro_estado="pendiente")
        db.commit()

    r = api.get(BASE, headers=datos["h"], params={"alcance": "vigentes"})
    assert r.status_code == 200
    assert _codigos(r) == ["OT-2007", "OT-2005", "OT-2002", "OT-2001"]
    assert r.headers["x-total-count"] == "4"

    r = api.get(BASE, headers=datos["h"], params={"alcance": "cerradas"})
    assert _codigos(r) == ["OT-2007", "OT-2006", "OT-2005", "OT-2004", "OT-2003"]

    # Sin parámetros responde como siempre: todas, con el total.
    r = api.get(BASE, headers=datos["h"])
    assert len(r.json()) == 7 and r.headers["x-total-count"] == "7"


def test_cerradas_paginadas_con_total_y_orden_estable(api, datos):
    with SessionLocal() as db:
        for n in range(1, 8):
            _orden(db, datos, n, "entregado")
        _orden(db, datos, 8, "ingresado")
        db.commit()

    paginas = []
    for offset in (0, 3, 6):
        r = api.get(BASE, headers=datos["h"],
                    params={"alcance": "cerradas", "limit": 3, "offset": offset})
        assert r.status_code == 200
        assert r.headers["x-total-count"] == "7"
        paginas.append(_codigos(r))
    assert paginas == [
        ["OT-2007", "OT-2006", "OT-2005"],
        ["OT-2004", "OT-2003", "OT-2002"],
        ["OT-2001"],
    ]


def test_filtra_por_vehiculo_y_valida_parametros(api, datos):
    with SessionLocal() as db:
        _orden(db, datos, 1, "entregado")
        _orden(db, datos, 2, "ingresado", vehiculo=datos["otro_auto"])
        db.commit()

    r = api.get(BASE, headers=datos["h"], params={"vehiculo_id": datos["otro_auto"]})
    assert _codigos(r) == ["OT-2002"]
    assert api.get(BASE, headers=datos["h"], params={"alcance": "todas"}).status_code == 422
    assert api.get(BASE, headers=datos["h"], params={"limit": 500}).status_code == 422


def test_el_mecanico_pagina_solo_sus_ordenes(api, datos):
    with SessionLocal() as db:
        for n in range(1, 4):
            _orden(db, datos, n, "ingresado", mecanico_id=datos["mecanico"])
        _orden(db, datos, 4, "ingresado")
        db.commit()
    h_mec = {"Authorization": "Bearer " + create_access_token(datos["mecanico"])}

    r = api.get(BASE, headers=h_mec, params={"alcance": "vigentes", "limit": 2})
    assert _codigos(r) == ["OT-2003", "OT-2002"]
    assert r.headers["x-total-count"] == "3"


# --- N+1 -------------------------------------------------------------------------

def _sembrar_lineas_e_historial(datos, orden_id, desde, hasta):
    with SessionLocal() as db:
        for i in range(desde, hasta):
            repuesto = Repuesto(codigo=f"R{i}", nombre=f"Repuesto {i}", stock=10,
                                stock_minimo=0, precio=Decimal("100"))
            autor = Usuario(nombre=f"U{i}", apellido="Hist", email=f"u{i}@x.com",
                            password_hash="x", rol=RolUsuario.recepcion)
            db.add_all([repuesto, autor])
            db.flush()
            db.add(DetalleOrden(orden_id=orden_id, repuesto_id=repuesto.id,
                                descripcion=repuesto.nombre, cantidad=1,
                                precio_unitario=Decimal("100")))
            db.add(Historial_estado(orden_id=orden_id, usuario_id=autor.id,
                                    estado_anterior="pendiente", estado_nuevo="ingresado",
                                    comentario=f"Cambio {i}"))
        db.commit()


@pytest.mark.parametrize("ruta", ["detalles", "historial", "portal"])
def test_lineas_e_historial_no_hacen_una_query_por_fila(api, datos, ruta):
    with SessionLocal() as db:
        orden_id = _orden(db, datos, 1, "listo").id
        db.commit()
    url, headers = {
        "detalles": (f"{BASE}/{orden_id}/detalles", datos["h"]),
        "historial": (f"{BASE}/{orden_id}/historial", datos["h"]),
        "portal": (f"/api/v1/mis-ordenes/{orden_id}", datos["h_portal"]),
    }[ruta]

    def medir():
        with contar_queries() as q:
            r = api.get(url, headers=headers)
        assert r.status_code == 200, r.text
        return q[0], r.json()

    _sembrar_lineas_e_historial(datos, orden_id, 0, 2)
    con_2, _ = medir()
    _sembrar_lineas_e_historial(datos, orden_id, 2, 8)
    con_8, cuerpo = medir()
    assert con_8 == con_2, f"{con_2} queries con 2 filas y {con_8} con 8"

    filas = cuerpo["detalles"] if ruta == "portal" else cuerpo
    assert len(filas) == 8
    if ruta == "historial":
        assert all(f["usuario_nombre"] == "Hist, " + f"U{i}" for i, f in enumerate(filas))
    else:
        assert all(f["repuesto_nombre"].startswith("Repuesto ") for f in filas)


def test_listado_paginado_no_multiplica_queries(api, datos):
    def medir():
        with contar_queries() as q:
            r = api.get(BASE, headers=datos["h"], params={"alcance": "vigentes", "limit": 50})
        assert r.status_code == 200
        return q[0], len(r.json())

    with SessionLocal() as db:
        for n in range(1, 3):
            _orden(db, datos, n, mecanico_id=datos["mecanico"])
        db.commit()
    con_2, _ = medir()
    with SessionLocal() as db:
        for n in range(3, 11):
            _orden(db, datos, n, mecanico_id=datos["mecanico"])
        db.commit()
    con_10, cantidad = medir()
    assert cantidad == 10
    assert con_10 == con_2


# --- código correlativo -----------------------------------------------------------

def test_siguiente_codigo_es_el_maximo_numerico_mas_uno(datos):
    with SessionLocal() as db:
        assert orden_repository.siguiente_codigo(db) == "OT-1001"
        _orden(db, datos, 0)  # OT-2000
        for codigo in ("OT-999", "OT-TZ", "OT-12A", "OT-", "ORD-9999", "OT-99999999999999999999"):
            db.add(Orden(cliente_id=datos["cliente"], vehiculo_id=datos["auto"],
                         creado_por_id=datos["admin"], codigo=codigo, estado="pendiente",
                         descripcion_ingreso="Cargada a mano"))
        db.flush()
        # Numérico de verdad: 9 > 2000 alfabéticamente, pero no numéricamente.
        assert orden_repository.siguiente_codigo(db) == "OT-2001"
        db.rollback()


def test_siguiente_codigo_es_una_sola_query(datos):
    with SessionLocal() as db:
        for n in range(20):
            _orden(db, datos, n)
        db.commit()
        with contar_queries() as q:
            assert orden_repository.siguiente_codigo(db) == "OT-2020"
        assert q[0] == 1


def test_dos_altas_con_el_mismo_codigo_chocan_en_el_indice_unico(datos):
    # Lo que pasa si dos requests leen el mismo máximo: el segundo INSERT falla
    # y crear_orden reintenta (cubierto en test_ordenes_integridad).
    with SessionLocal() as primera, SessionLocal() as segunda:
        codigo_1 = orden_repository.siguiente_codigo(primera)
        codigo_2 = orden_repository.siguiente_codigo(segunda)
        assert codigo_1 == codigo_2
        for db, codigo in ((primera, codigo_1), (segunda, codigo_2)):
            db.add(Orden(cliente_id=datos["cliente"], vehiculo_id=datos["auto"],
                         creado_por_id=datos["admin"], codigo=codigo, estado="pendiente",
                         descripcion_ingreso="Alta simultánea"))
        primera.commit()
        with pytest.raises(IntegrityError):
            segunda.commit()


def test_crear_orden_con_mecanico_invalido_da_un_solo_mensaje(api, datos):
    for mecanico_id in (datos["inactivo"], datos["admin"], 99999):
        r = api.post(BASE, headers=datos["h"], json={
            "vehiculo_id": datos["auto"], "mecanico_id": mecanico_id,
            "descripcion_ingreso": "Ruido en el motor",
        })
        assert r.status_code == 400
        assert r.json()["detail"] == "El usuario asignado no es un mecánico activo."
