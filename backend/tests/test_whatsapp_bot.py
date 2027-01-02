"""Bot de WhatsApp de Boxly: webhook, conversación de ejemplo y envío a Meta."""
import hashlib
import hmac
import json
import logging
import re
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.v1.whatsapp import demo
from app.core import whatsapp
from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.core.whatsapp import Mensaje, NumeroWhatsApp, Opcion
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Plan

RUTA = "/api/v1/whatsapp/webhook"
SECRETO = "secreto-de-la-app"
TOKEN = "clave-de-meta"
NUMERO = "1111"
PERSONA = "5491155556666"


@pytest.fixture(autouse=True)
def conexion(monkeypatch):
    ajustes = get_settings()
    monkeypatch.setattr(ajustes, "whatsapp_token", TOKEN)
    monkeypatch.setattr(ajustes, "whatsapp_numero_id", NUMERO)
    monkeypatch.setattr(ajustes, "whatsapp_app_secret", SECRETO)
    monkeypatch.setattr(ajustes, "whatsapp_verificacion", "palabra")
    monkeypatch.setattr(ajustes, "frontend_url", "https://boxly.test")
    previo = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    yield
    limiter.reset()
    limiter.enabled = previo


@pytest.fixture
def api():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


@pytest.fixture
def salida(monkeypatch):
    lista = []
    monkeypatch.setattr(whatsapp, "enviar", lambda *envio: lista.append(envio))
    return lista


def _mensaje(texto="hola", id="wamid.1", hace=0, **extra):
    base = {"from": PERSONA, "id": id, "timestamp": str(int(time.time()) - hace)}
    return {**base, "type": "text", "text": {"body": texto}, **extra}


def _aviso(*mensajes, numero=NUMERO, **valor):
    datos = {"metadata": {"phone_number_id": numero}, "messages": list(mensajes), **valor}
    return {"entry": [{"changes": [{"field": "messages", "value": datos}]}]}


def _mandar(api, aviso, firma=None):
    cuerpo = aviso if isinstance(aviso, bytes) else json.dumps(aviso).encode()
    if firma is None:
        firma = "sha256=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()
    return api.post(RUTA, content=cuerpo, headers={"X-Hub-Signature-256": firma})


# --- Webhook ----------------------------------------------------------------------


def test_alta_del_webhook(api, monkeypatch):
    def pedir(palabra, modo="subscribe"):
        return api.get(RUTA, params={
            "hub.mode": modo, "hub.verify_token": palabra, "hub.challenge": "12345",
        })

    bien = pedir("palabra")
    assert (bien.status_code, bien.text) == (200, "12345")
    assert bien.headers["content-type"].startswith("text/plain")
    assert pedir("otra").status_code == 403
    assert pedir("palabra", modo="otro").status_code == 403
    monkeypatch.setattr(get_settings(), "whatsapp_verificacion", "")
    assert pedir("").status_code == 403


@pytest.mark.parametrize("firma", ["", "sha256=00", "sha256=ñ".encode("latin-1")])
def test_rechaza_lo_que_no_firmo_meta(api, salida, firma):
    assert _mandar(api, _aviso(_mensaje()), firma=firma).status_code == 401
    assert salida == []


def test_sin_configurar_rechaza_todo(api, salida, monkeypatch):
    monkeypatch.setattr(get_settings(), "whatsapp_app_secret", "")
    firma = "sha256=" + hmac.new(b"", b"{}", hashlib.sha256).hexdigest()
    assert _mandar(api, b"{}", firma=firma).status_code == 401


def test_contesta_desde_el_numero_de_boxly(api, salida):
    assert _mandar(api, _aviso(_mensaje())).status_code == 200
    [(numero, persona, respuesta)] = salida
    assert (numero.id, persona) == (NUMERO, PERSONA)
    assert respuesta.texto == demo.BIENVENIDA


def test_no_contesta_mensajes_de_otro_numero(api, salida):
    assert _mandar(api, _aviso(_mensaje(), numero="2222")).status_code == 200
    assert salida == []


def test_un_reintento_de_meta_no_contesta_dos_veces(api, salida):
    _mandar(api, _aviso(_mensaje()))
    _mandar(api, _aviso(_mensaje()))
    assert len(salida) == 1


def test_no_contesta_mensajes_viejos_ni_reacciones(api, salida):
    _mandar(api, _aviso(_mensaje(hace=3600), _mensaje(id="wamid.2", type="reaction")))
    assert salida == []


def test_tope_por_persona(api, salida):
    _mandar(api, _aviso(*[_mensaje(id=f"wamid.{i}") for i in range(40)]))
    assert len(salida) == 30


@pytest.mark.parametrize("tipo", ["button_reply", "list_reply"])
def test_tocar_una_opcion(api, salida, tipo):
    tocado = {"type": tipo, tipo: {"id": "listo", "title": "Auto listo"}}
    _mandar(api, _aviso(_mensaje(type="interactive", text=None, interactive=tocado)))
    assert "ya está listo" in salida[0][2].texto


def test_un_audio_recibe_el_saludo(api, salida):
    _mandar(api, _aviso(_mensaje(type="audio", text=None, audio={"id": "9"})))
    assert salida[0][2].texto == demo.BIENVENIDA


@pytest.mark.parametrize("cuerpo", [
    b"no es json", b"[]", b"{}", b'{"entry": 3}',
    b'{"entry": [{"changes": [{"field": "messages", "value": {}}]}]}',
    json.dumps(_aviso({"type": "text"})).encode(),
    json.dumps(_aviso(_mensaje(timestamp="9" * 30))).encode(),
])
def test_un_formato_raro_no_da_error(api, salida, cuerpo):
    assert _mandar(api, cuerpo).status_code == 200
    assert salida == []


def test_registra_lo_que_meta_no_entrego_sin_el_telefono(api, caplog):
    aviso = _aviso(statuses=[{"recipient_id": PERSONA, "errors": [{"code": 131047}]}])
    _mandar(api, aviso)
    assert "131047" in caplog.text
    assert PERSONA not in caplog.text


# --- Conversación -----------------------------------------------------------------


@pytest.mark.parametrize("texto, esperado", [
    ("Precio?", "por mes"),
    ("¿Cuánto cuesta?", "por mes"),
    ("quiero una DEMO", "https://boxly.test/boxly#contacto"),
    ("¿cómo va mi auto?", "Último avance"),
    ("recordatorio de turno", "mañana"),
    ("turnos", "está confirmado"),
    ("¿Se puede pagar con tarjeta?", "Mercado Pago"),
    ("¿mis datos están seguros?", "Cada taller está aislado"),
    ("lo puedo usar en el celu? celular", "navegador del celular"),
    ("tengo una duda", "Estas son las que más nos hacen"),
    ("quiero más info", "Todo sobre Boxly en la web"),
    ("gracias!!", "Gracias a vos"),
    ("una explanada", "Soy el bot de *Boxly*"),
    ("asdf", "Soy el bot de *Boxly*"),
])
def test_entiende_lo_que_escriben(api, texto, esperado):
    with SessionLocal() as db:
        assert esperado in demo.responder(db, texto).texto


def test_los_precios_salen_de_los_planes_activos(api):
    with SessionLocal() as db:
        db.get(Plan, "esencial").precio_mensual = 129000
        db.get(Plan, "pro").activo = False
        db.flush()
        texto = demo.responder(db, opcion="planes").texto
        db.rollback()
    assert "*Box* · *$129.000* por mes" in texto
    assert "Box Plus" not in texto


def test_cada_opcion_lleva_a_algo_y_entra_en_los_limites_de_meta(api):
    """Recorre toda la conversación desde el saludo, como si se tocara cada opción."""
    vistas, pendientes = set(), ["hola"]
    with SessionLocal() as db:
        while pendientes:
            clave = pendientes.pop()
            vistas.add(clave)
            respuesta = demo.responder(db, opcion=clave)
            assert (respuesta.texto == demo.BIENVENIDA) is (clave == "hola")
            assert len(respuesta.texto) <= whatsapp.MAX_TEXTO
            assert 1 <= len(respuesta.opciones) <= 10
            ids = [o.id for o in respuesta.opciones]
            assert len(ids) == len(set(ids)) and clave not in ids
            maximo = 20 if len(ids) <= whatsapp.MAX_BOTONES else 24
            assert all(len(o.titulo) <= maximo and len(o.detalle) <= 72 for o in respuesta.opciones)
            pendientes += [i for i in ids if i not in vistas]
            # WhatsApp no acepta imágenes en las listas.
            assert not respuesta.imagen or len(ids) <= whatsapp.MAX_BOTONES
            if clave in demo.EJEMPLOS:
                assert respuesta.texto.startswith("_Ejemplo")
            if clave not in ("hola", "menu"):
                assert "https://boxly.test/boxly" in respuesta.texto
    assert set(demo.EJEMPLOS) | {p[0] for p in demo.PREGUNTAS} <= vistas


def test_los_enlaces_llevan_a_paginas_y_secciones_que_existen(api):
    fuentes = Path(__file__).parents[2] / "frontend" / "src"
    if not fuentes.is_dir():
        pytest.skip("sin el código del frontend")
    rutas = (fuentes / "App.jsx").read_text(encoding="utf-8")
    secciones = "".join(
        a.read_text(encoding="utf-8") for a in (fuentes / "components/landing").glob("*.jsx")
    )
    with SessionLocal() as db:
        claves = ["web", "preguntas", "planes", "probar", "listo", *(p[0] for p in demo.PREGUNTAS)]
        textos = " ".join(demo.responder(db, opcion=c).texto for c in claves)
    enlaces = set(re.findall(r"https://boxly\.test(/[^\s#]*)(?:#(\S+))?", textos))
    assert len(enlaces) >= 5
    for ruta, seccion in enlaces:
        assert f'path="{ruta}"' in rutas
        assert not seccion or f'id="{seccion}"' in secciones


def test_las_imagenes_existen_en_la_web(api):
    publicos = Path(__file__).parents[2] / "frontend" / "public"
    if not publicos.is_dir():
        pytest.skip("sin el código del frontend")
    with SessionLocal() as db:
        imagenes = [demo.responder(db, opcion=c).imagen for c in ("hola", "estado")]
    for imagen in imagenes:
        archivo = publicos / imagen.removeprefix("https://boxly.test/")
        assert archivo.suffix in (".png", ".jpg")
        assert 0 < archivo.stat().st_size < 5 * 1024 * 1024


# --- Envío a Meta -----------------------------------------------------------------


@pytest.fixture
def meta(monkeypatch):
    """Meta de mentira: guarda los pedidos y contesta lo que haya en ``respuestas``."""

    class Meta:
        pedidos: list = []
        respuestas: list = []

    Meta.pedidos, Meta.respuestas = [], []

    def post(url, headers, json, timeout):
        Meta.pedidos.append((url, headers, json))
        estado, cuerpo = Meta.respuestas.pop(0) if Meta.respuestas else (200, {"messages": []})
        return httpx.Response(estado, json=cuerpo)

    monkeypatch.setattr(httpx, "post", post)
    return Meta


def _enviar(mensaje, destino=PERSONA):
    return whatsapp.enviar(NumeroWhatsApp(NUMERO, TOKEN), destino, mensaje)


def test_formas_de_un_mensaje(meta):
    opciones = tuple(Opcion(str(i), f"Opción {i}", "Detalle") for i in range(4))
    assert _enviar(Mensaje("Hola")).resultado == "enviado"
    _enviar(Mensaje("Hola", opciones[:3]))
    _enviar(Mensaje("Hola", opciones))
    url, headers, texto = meta.pedidos[0]
    assert url.endswith(f"/{NUMERO}/messages")
    assert headers["Authorization"] == f"Bearer {TOKEN}"
    assert (texto["to"], texto["text"]["body"]) == (PERSONA, "Hola")
    botones, lista = (p[2]["interactive"] for p in meta.pedidos[1:])
    assert (botones["type"], len(botones["action"]["buttons"])) == ("button", 3)
    assert (lista["type"], len(lista["action"]["sections"][0]["rows"])) == ("list", 4)


def test_un_mensaje_con_imagen(meta):
    _enviar(Mensaje("Hola", (Opcion("a", "A"),), "https://boxly.test/foto.jpg"))
    _enviar(Mensaje("Hola", tuple(Opcion(str(i), str(i)) for i in range(4)), "https://x.test/a.jpg"))
    con_botones, lista = (p[2]["interactive"] for p in meta.pedidos)
    assert con_botones["header"]["image"]["link"] == "https://boxly.test/foto.jpg"
    assert "header" not in lista


def test_con_el_numero_de_prueba_reintenta_sin_el_9(meta):
    meta.respuestas = [(400, {"error": {"code": 131030}})]
    assert _enviar(Mensaje("Hola")).resultado == "enviado"
    assert [p[2]["to"] for p in meta.pedidos] == ["5491155556666", "541155556666"]


def test_un_rechazo_no_reintenta_ni_deja_datos_en_el_log(meta, caplog):
    caplog.set_level(logging.DEBUG)
    meta.respuestas = [(401, {"error": {"code": 190, "message": f"{TOKEN} {PERSONA}"}})]
    envio = _enviar(Mensaje("Hola"))
    assert (envio.resultado, len(meta.pedidos)) == ("fallido", 1)
    assert "190" in caplog.text
    assert TOKEN not in caplog.text + str(envio) and PERSONA not in caplog.text + str(envio)


def test_sin_conexion_no_rompe(monkeypatch):
    def caido(*_, **__):
        raise httpx.ConnectError("sin red")

    monkeypatch.setattr(httpx, "post", caido)
    assert _enviar(Mensaje("Hola")).resultado == "fallido"
    assert TOKEN not in repr(NumeroWhatsApp(NUMERO, TOKEN))


# --- Prueba en la terminal --------------------------------------------------------


@pytest.mark.parametrize("estado, precio, aviso", [
    (200, "*Box Único* · *$129.000* por mes", False),
    (503, "*Box* · *$35.000* por mes", True),
])
def test_probar_en_la_terminal_no_necesita_la_base(monkeypatch, capsys, estado, precio, aviso):
    from scripts import whatsapp_bot

    planes = [{"codigo": "esencial", "nombre": "Box Único", "precio_mensual": "129000.00"}]
    monkeypatch.setattr(httpx, "get", lambda url, timeout: httpx.Response(
        estado, json=planes, request=httpx.Request("GET", url)
    ))
    entradas = iter(["hola", "99", "2"])
    monkeypatch.setattr("builtins.input", lambda _: next(entradas))
    monkeypatch.setattr("app.db.session.engine.connect", None)
    with pytest.raises(StopIteration):
        whatsapp_bot.probar()
    salida = capsys.readouterr().out
    assert "Elegí un número del 1 al 3." in salida
    assert precio in salida
    assert ("Sin conexión" in salida) is aviso


def test_el_mensaje_que_trae_la_landing_recibe_la_bienvenida():
    # El texto ya escrito del botón «Ver en WhatsApp» (ConocerPorChat.jsx).
    assert demo.responder(None, "Hola, tengo un taller y quiero conocer Boxly").texto == demo.BIENVENIDA
