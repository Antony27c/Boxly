"""Acceso a las fotos de las órdenes: solo con URL firmada y vigente.

Los estáticos de /uploads ya no son públicos. La API entrega URLs firmadas
(app/core/imagenes.py) a quien puede ver la orden: el personal del taller y
el cliente dueño en el portal. Sin firma, con una firma tocada o vencida, la
imagen no se ve. También cubre el tope de píxeles antes de decodificar.
"""

import io

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image, ImageFile

from app.core import imagenes
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, Orden, Taller, Usuario, Vehiculo
from app.models.imagen_orden import ImagenOrden
from app.models.usuario import RolUsuario


def _jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (180, 40, 40)).save(buf, format="JPEG")
    return buf.getvalue()


def _png_gigante() -> bytes:
    # 8000 x 6000 = 48 Mpx en 1 bit: pesa pocos KB comprimido, pero
    # decodificado en RGB/RGBA serían cientos de MB.
    buf = io.BytesIO()
    Image.new("1", (8000, 6000)).save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def datos(tmp_path, monkeypatch):
    monkeypatch.setattr("app.api.v1.ordenes.service.UPLOADS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(imagenes, "UPLOADS_DIR", tmp_path / "uploads")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    pw = hash_password("x")
    with SessionLocal() as db:
        otro_taller = Taller(nombre="Taller Bravo", estado="activo")
        db.add(otro_taller)
        db.flush()
        admin = Usuario(nombre="Ada", apellido="Min", email="admin@a.com",
                        password_hash=pw, rol=RolUsuario.administrador)
        recepcion = Usuario(nombre="Rita", apellido="Recep", email="recep@a.com",
                            password_hash=pw, rol=RolUsuario.recepcion)
        admin_otro = Usuario(nombre="Beto", apellido="Bravo", email="admin@b.com",
                             password_hash=pw, rol=RolUsuario.administrador,
                             taller_id=otro_taller.id)
        cliente = Cliente(nombre="Juan", apellido="Perez", dni="1", email="j@x.com")
        otro_cliente = Cliente(nombre="Luz", apellido="Gomez", dni="2", email="l@x.com")
        db.add_all([admin, recepcion, admin_otro, cliente, otro_cliente])
        db.flush()
        dueno = Usuario(nombre="Juan", apellido="Perez", email="juan@x.com",
                        password_hash=pw, rol=RolUsuario.cliente, cliente_id=cliente.id)
        ajeno = Usuario(nombre="Luz", apellido="Gomez", email="luz@x.com",
                        password_hash=pw, rol=RolUsuario.cliente,
                        cliente_id=otro_cliente.id)
        vehiculo = Vehiculo(cliente_id=cliente.id, patente="AB123CD",
                            marca="Fiat", modelo="Cronos", anio=2020)
        db.add_all([dueno, ajeno, vehiculo])
        db.flush()
        orden = Orden(codigo="OT-ACC-1", cliente_id=cliente.id, vehiculo_id=vehiculo.id,
                      creado_por_id=admin.id, estado="ingresado",
                      descripcion_ingreso="Ruido en el motor al acelerar")
        db.add(orden)
        db.commit()

        def header(usuario):
            return {"Authorization": "Bearer " + create_access_token(usuario.id)}

        return {
            "orden_id": orden.id,
            "uploads": tmp_path / "uploads",
            "h_admin": header(admin),
            "h_recepcion": header(recepcion),
            "h_otro_taller": header(admin_otro),
            "h_dueno": header(dueno),
            "h_ajeno": header(ajeno),
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _subir(api, datos, contenido=None):
    r = api.post(
        f"/api/v1/ordenes/{datos['orden_id']}/imagenes",
        headers=datos["h_admin"],
        files={"archivo": ("foto.jpg", contenido or _jpeg(), "image/jpeg")},
        data={"etapa": "ingresado"},
    )
    return r


def _url_subida(api, datos) -> str:
    r = _subir(api, datos)
    assert r.status_code == 201, r.text
    return r.json()["url"]


def _partes(url: str) -> tuple[str, str, str]:
    vence, firma, ruta = url.removeprefix(imagenes.PREFIJO_FIRMADO).split("/", 2)
    return vence, firma, ruta


def _assert_imagen(r):
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "image/jpeg"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.content[:2] == b"\xff\xd8"


# --- quién la ve -------------------------------------------------------------

def test_la_api_devuelve_urls_firmadas_que_se_pueden_abrir(api, datos):
    url = _url_subida(api, datos)
    assert url.startswith(imagenes.PREFIJO_FIRMADO)
    # Se abre sin header Authorization, como lo hace un <img src>.
    _assert_imagen(api.get(url))


def test_el_personal_del_taller_ve_la_imagen(api, datos):
    _url_subida(api, datos)
    for persona in ("h_admin", "h_recepcion"):
        r = api.get(f"/api/v1/ordenes/{datos['orden_id']}/imagenes", headers=datos[persona])
        assert r.status_code == 200
        _assert_imagen(api.get(r.json()[0]["url"]))


def test_el_cliente_dueno_ve_la_imagen_en_el_portal(api, datos):
    _url_subida(api, datos)
    r = api.get(f"/api/v1/mis-ordenes/{datos['orden_id']}", headers=datos["h_dueno"])
    assert r.status_code == 200, r.text
    _assert_imagen(api.get(r.json()["imagenes"][0]["url"]))


def test_otro_taller_y_otro_cliente_no_reciben_la_url(api, datos):
    url = _url_subida(api, datos)
    _, firma, _ = _partes(url)
    r = api.get(f"/api/v1/ordenes/{datos['orden_id']}/imagenes", headers=datos["h_otro_taller"])
    assert r.status_code == 404
    assert firma not in r.text
    r = api.get(f"/api/v1/mis-ordenes/{datos['orden_id']}", headers=datos["h_ajeno"])
    assert r.status_code == 404
    assert firma not in r.text


# --- sin firma válida no se ve -----------------------------------------------

def test_sin_firma_la_ruta_cruda_no_se_sirve(api, datos):
    url = _url_subida(api, datos)
    _, _, ruta = _partes(url)
    assert (datos["uploads"] / ruta).is_file()
    for intento in (f"/uploads/{ruta}", f"/uploads/s/{ruta}"):
        assert api.get(intento).status_code == 404
        # Con token tampoco: lo que habilita es la firma.
        assert api.get(intento, headers=datos["h_admin"]).status_code == 404


def test_firma_invalida_o_de_otra_ruta_no_se_ve(api, datos):
    url = _url_subida(api, datos)
    vence, firma, ruta = _partes(url)
    otra = _url_subida(api, datos)
    _, _, otra_ruta = _partes(otra)
    tocada = ("0" if firma[0] != "0" else "1") + firma[1:]
    for intento in (
        f"/uploads/s/{vence}/{tocada}/{ruta}",
        f"/uploads/s/{int(vence) + 3600}/{firma}/{ruta}",
        f"/uploads/s/{vence}/{firma}/{otra_ruta}",
    ):
        assert api.get(intento).status_code == 404, intento


def test_firma_vencida_no_se_ve(api, datos):
    url = _url_subida(api, datos)
    _, _, ruta = _partes(url)
    vieja = imagenes.firmar_url(f"/uploads/{ruta}", ahora=1_000_000)
    assert api.get(vieja).status_code == 404


def test_la_firma_no_cambia_entre_requests_cercanos(api, datos):
    # Así el navegador cachea la imagen en vez de bajarla en cada render.
    assert imagenes.firmar_url("/uploads/a.jpg", ahora=7200) == imagenes.firmar_url(
        "/uploads/a.jpg", ahora=7300
    )


def test_sin_path_traversal_aunque_la_ruta_este_firmada(api, datos):
    datos["uploads"].mkdir(parents=True, exist_ok=True)
    fuera = datos["uploads"].parent / "secreto.jpg"
    fuera.write_bytes(_jpeg())
    # Aun con una firma válida para "../secreto.jpg", la ruta sale de
    # UPLOADS_DIR y no se sirve.
    vence, firma, ruta = _partes(imagenes.firmar_url("/uploads/../secreto.jpg"))
    with pytest.raises(HTTPException) as error:
        imagenes.archivo_firmado(vence, firma, ruta)
    assert error.value.status_code == 404
    assert api.get(f"/uploads/s/{vence}/{firma}/%2e%2e/secreto.jpg").status_code == 404


def test_solo_se_sirven_extensiones_de_imagen(api, datos):
    datos["uploads"].mkdir(parents=True, exist_ok=True)
    (datos["uploads"] / "nota.html").write_text("<script>alert(1)</script>")
    assert api.get(imagenes.firmar_url("/uploads/nota.html")).status_code == 404


def test_las_imagenes_ya_subidas_siguen_accesibles(api, datos):
    # Fila vieja con la URL cruda de StaticFiles: sale firmada y se abre.
    carpeta = datos["uploads"] / "ordenes" / str(datos["orden_id"])
    carpeta.mkdir(parents=True)
    (carpeta / "vieja.jpg").write_bytes(_jpeg())
    with SessionLocal() as db:
        db.add(ImagenOrden(orden_id=datos["orden_id"],
                           url=f"/uploads/ordenes/{datos['orden_id']}/vieja.jpg"))
        db.commit()
    r = api.get(f"/api/v1/ordenes/{datos['orden_id']}/imagenes", headers=datos["h_admin"])
    url = r.json()[0]["url"]
    assert url.startswith(imagenes.PREFIJO_FIRMADO) and url.endswith("/vieja.jpg")
    _assert_imagen(api.get(url))


# --- bomba de descompresión --------------------------------------------------

def test_imagen_gigante_en_pixeles_se_rechaza_sin_decodificarla(monkeypatch):
    def no_decodificar(self):
        raise AssertionError("no tiene que decodificar una imagen fuera de tope")

    monkeypatch.setattr(ImageFile.ImageFile, "load", no_decodificar)
    with pytest.raises(HTTPException) as error:
        imagenes.procesar(_png_gigante())
    assert error.value.status_code == 413
    assert "megapíxeles" in error.value.detail


def test_subir_una_imagen_gigante_da_413_y_no_queda_registrada(api, datos):
    r = _subir(api, datos, _png_gigante())
    assert r.status_code == 413
    assert "megapíxeles" in r.json()["detail"]
    r = api.get(f"/api/v1/ordenes/{datos['orden_id']}/imagenes", headers=datos["h_admin"])
    assert r.json() == []
