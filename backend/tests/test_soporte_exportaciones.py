"""Modo soporte: ninguna descarga sale con datos en claro (T04).

El enmascarado de soporte solo sabe reescribir JSON. El respaldo (ZIP) y el
CSV de auditoría se rechazan con 403 en vez de entregarse tal cual, y los
campos con datos personales que no se llaman ``email``/``dni`` (como el
``destinatario`` de las notificaciones) también salen enmascarados.
"""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.enmascarado import SOPORTE_SIN_DESCARGAS
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import (
    AccesoSoporte,
    Auditoria,
    Cliente,
    Notificacion,
    Orden,
    Usuario,
    Vehiculo,
)
from app.models.imagen_orden import ImagenOrden
from app.models.usuario import RolUsuario

PASSWORD = "Clave1234"


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        admin = Usuario(
            nombre="Admin", apellido="Uno", email="admin1@x.com",
            password_hash=hash_password(PASSWORD),
            rol=RolUsuario.administrador, taller_id=1,
        )
        superadmin = Usuario(
            nombre="Super", apellido="Admin", email="super@x.com",
            password_hash=hash_password(PASSWORD), rol=RolUsuario.superadmin,
        )
        cliente = Cliente(
            nombre="Ana", apellido="Uno", dni="30111222",
            telefono="1155550001", email="ana@x.com", taller_id=1,
        )
        db.add_all([admin, superadmin, cliente])
        db.flush()
        vehiculo = Vehiculo(
            cliente_id=cliente.id, patente="AAA111", marca="Ford",
            modelo="Ka", taller_id=1,
        )
        db.add(vehiculo)
        db.flush()
        orden = Orden(
            cliente_id=cliente.id, vehiculo_id=vehiculo.id,
            creado_por_id=admin.id, codigo="OT-1001", estado="pendiente",
            descripcion_ingreso="Service", taller_id=1,
        )
        db.add(orden)
        db.flush()
        db.add_all([
            Notificacion(
                orden_id=orden.id, tipo="cambio_estado", estado_orden="pendiente",
                destinatario="ana@x.com", asunto="Tu orden", resultado="enviado",
                taller_id=1,
            ),
            Auditoria(
                usuario_id=admin.id, taller_id=1, usuario_email="admin1@x.com",
                rol="administrador", metodo="POST", ruta="/api/v1/clientes",
                entidad="clientes", estado_http=201, ip="10.0.0.7",
            ),
            AccesoSoporte(
                taller_id=1,
                desde=datetime.now(timezone.utc) - timedelta(minutes=1),
                hasta=datetime.now(timezone.utc) + timedelta(hours=4),
            ),
        ])
        db.commit()

        def token(u):
            return {"Authorization": "Bearer " + create_access_token(u.id)}

        return {
            "admin": token(admin),
            "soporte": {**token(superadmin), "X-Taller-Soporte": "1"},
            "orden_id": orden.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


@pytest.mark.parametrize(
    "ruta",
    ["/api/v1/taller/respaldo", "/api/v1/taller/auditoria/exportar"],
)
def test_soporte_no_descarga_archivos_con_datos_en_claro(api, datos, ruta):
    # El administrador del taller sí descarga (control: la ruta funciona).
    assert api.get(ruta, headers=datos["admin"]).status_code == 200

    r = api.get(ruta, headers=datos["soporte"])
    assert r.status_code == 403
    assert r.headers["content-type"].startswith("application/json")
    assert r.json()["codigo"] == SOPORTE_SIN_DESCARGAS
    assert "content-disposition" not in r.headers
    for dato in ("ana@x.com", "30111222", "admin1@x.com"):
        assert dato not in r.text


def test_soporte_rechazo_conserva_cors(api, datos):
    """El 403 lleva los headers de CORS para que el frontend pueda leerlo."""
    origen = "http://localhost:5173"
    r = api.get(
        "/api/v1/taller/respaldo",
        headers={**datos["soporte"], "Origin": origen},
    )
    assert r.status_code == 403
    assert r.headers.get("access-control-allow-origin") == origen


def test_soporte_enmascara_destinatario_de_notificaciones(api, datos):
    ruta = f"/api/v1/ordenes/{datos['orden_id']}/notificaciones"
    r = api.get(ruta, headers=datos["admin"])
    assert r.json()[0]["destinatario"] == "ana@x.com"

    r = api.get(ruta, headers=datos["soporte"])
    assert r.status_code == 200
    assert r.json()[0]["destinatario"] == "****.com"
    assert "ana@x.com" not in r.text


def test_soporte_enmascara_email_e_ip_de_la_auditoria(api, datos):
    r = api.get("/api/v1/taller/auditoria", headers=datos["soporte"])
    assert r.status_code == 200
    fila = next(f for f in r.json() if f["ruta"] == "/api/v1/clientes")
    assert fila["usuario_email"] == "****.com"
    assert fila["ip"] == "****.0.7"
    assert "admin1@x.com" not in r.text


def test_soporte_no_recibe_urls_de_las_fotos_de_la_orden(api, datos):
    """La URL firmada de /uploads/s/* no se audita ni lleva identidad: en modo
    soporte la foto sale sin url (el taller sí la ve)."""
    with SessionLocal() as db:
        db.add(ImagenOrden(orden_id=datos["orden_id"], etapa="pendiente",
                           url=f"/uploads/ordenes/{datos['orden_id']}/foto.jpg"))
        db.commit()
    ruta = f"/api/v1/ordenes/{datos['orden_id']}/imagenes"

    r = api.get(ruta, headers=datos["admin"])
    assert r.status_code == 200
    assert r.json()[0]["url"].startswith("/uploads/")

    r = api.get(ruta, headers=datos["soporte"])
    assert r.status_code == 200
    assert r.json()[0]["url"] is None
    assert "/uploads/" not in r.text
