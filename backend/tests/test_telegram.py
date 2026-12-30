"""Avisos automáticos por Telegram: vínculo desde el portal, bot y envío."""
import logging
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.telegram import service
from app.api.v1.whatsapp import demo
from app.core import telegram
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.core.suscripcion import ZONA_ARGENTINA
from app.core.telegram import ResultadoTelegram
from app.core.whatsapp import Mensaje, Opcion
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import (
    Cliente,
    Notificacion,
    Orden,
    Taller,
    Turno,
    Usuario,
    Vehiculo,
    VinculoTelegram,
)
from app.models.usuario import RolUsuario
from app.schemas.orden import ESTADOS_ORDEN

TOKEN = "123:clave-secreta"
CHAT = 9_876_543_210  # no entra en 32 bits, como los de verdad
RUTA_WEBHOOK = "/api/v1/telegram/webhook"


def _header(usuario_id):
    return {"Authorization": "Bearer " + create_access_token(usuario_id)}


@pytest.fixture(autouse=True)
def bot(monkeypatch):
    monkeypatch.setattr(get_settings(), "telegram_bot_token", TOKEN)
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "@BoxlyPruebaBot")


@pytest.fixture
def mensajes(monkeypatch):
    """Mensajes que saldrían: (chat, texto). ``respuesta`` cambia cómo salen."""
    lista = []

    class Salida(list):
        respuesta = ResultadoTelegram("enviado")

    lista = Salida()

    def falso(chat_id, texto):
        lista.append((chat_id, texto))
        return lista.respuesta

    monkeypatch.setattr(telegram, "enviar", falso)
    monkeypatch.setattr(telegram, "enviar_mensaje", lambda chat, m: falso(chat, m.texto))
    return lista


@pytest.fixture
def datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.get(Taller, 1).plan_codigo = "pro"
        db.get(Taller, 1).nombre = "Taller El Pistón"
        cliente = Cliente(nombre="Ana", apellido="Paz", dni="10", taller_id=1)  # sin correo
        otro = Cliente(nombre="Beto", apellido="Gil", dni="20", taller_id=1)
        db.add_all([cliente, otro])
        db.flush()
        auto = Vehiculo(cliente_id=cliente.id, patente="AA111BB", marca="Ford", modelo="Focus", taller_id=1)

        def usuario(email, rol, cliente_id=None):
            return Usuario(
                nombre="Usu", apellido="Prueba", email=email, password_hash=hash_password("x"),
                rol=rol, cliente_id=cliente_id, taller_id=1,
            )

        admin = usuario("admin@x.com", RolUsuario.administrador)
        portal = usuario("ana@x.com", RolUsuario.cliente, cliente.id)
        db.add_all([auto, admin, portal])
        db.flush()
        orden = Orden(
            cliente_id=cliente.id, vehiculo_id=auto.id, creado_por_id=admin.id, codigo="OT-1",
            estado="pendiente", descripcion_ingreso="Ruido", taller_id=1,
        )
        db.add(orden)
        db.commit()
        return {
            "admin": _header(admin.id), "portal": _header(portal.id), "orden": orden.id,
            "cliente": cliente.id, "otro": otro.id, "auto": auto.id,
        }


@pytest.fixture
def api():
    with TestClient(app) as cliente:
        yield cliente


def _plan(codigo):
    with SessionLocal() as db:
        db.get(Taller, 1).plan_codigo = codigo
        db.commit()


def _escribir(api, texto, chat=CHAT, tipo="private", secreto=None):
    return api.post(
        RUTA_WEBHOOK,
        json={"update_id": 1, "message": {"chat": {"id": chat, "type": tipo}, "text": texto}},
        headers={"X-Telegram-Bot-Api-Secret-Token": secreto or telegram.secreto_webhook()},
    )


def _codigo(api, datos):
    r = api.post("/api/v1/mi-telegram/enlace", headers=datos["portal"])
    assert r.status_code == 201, r.text
    assert r.json()["url"].startswith("https://t.me/BoxlyPruebaBot?start=")
    return r.json()["url"].split("start=")[1]


def _vinculos():
    with SessionLocal() as db:
        return list(db.scalars(select(VinculoTelegram)))


@pytest.fixture
def vinculado(api, datos, mensajes):
    assert _escribir(api, f"/start {_codigo(api, datos)}").status_code == 200
    mensajes.clear()
    return datos


def _cambiar_estado(api, datos, estado="ingresado", comentario="Ya lo recibimos"):
    r = api.patch(
        f"/api/v1/ordenes/{datos['orden']}",
        json={"estado": estado, "comentario_cambio": comentario}, headers=datos["admin"],
    )
    assert r.status_code == 200, r.text


# --- Vínculo ---------------------------------------------------------------------


def test_el_cliente_vincula_su_chat_con_el_enlace(api, datos, mensajes):
    assert api.get("/api/v1/mi-telegram", headers=datos["portal"]).json() == {
        "disponible": True, "vinculado": False,
    }
    codigo = _codigo(api, datos)
    assert len(codigo) <= 64  # tope de Telegram
    assert _vinculos()[0].codigo_hash != codigo

    _escribir(api, f"/start {codigo}")
    [(chat, texto)] = mensajes
    assert chat == CHAT and "Taller El Pistón" in texto and "/baja" in texto
    assert _vinculos()[0].chat_id == CHAT
    assert api.get("/api/v1/mi-telegram", headers=datos["portal"]).json()["vinculado"] is True


def test_el_enlace_sirve_una_sola_vez(api, datos, mensajes):
    codigo = _codigo(api, datos)
    _escribir(api, f"/start {codigo}")
    _escribir(api, f"/start {codigo}", chat=555)
    assert "ya se usó o venció" in mensajes[-1][1]
    assert _vinculos()[0].chat_id == CHAT


def test_el_enlace_vencido_no_vincula(api, datos, mensajes):
    codigo = _codigo(api, datos)
    with SessionLocal() as db:
        db.scalar(select(VinculoTelegram)).codigo_vence_en = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    _escribir(api, f"/start {codigo}")
    assert "venció" in mensajes[0][1] and _vinculos()[0].chat_id is None


def test_sin_la_funcion_en_el_plan_no_se_ofrece_ni_se_vincula(api, datos, mensajes):
    codigo = _codigo(api, datos)
    _plan("esencial")
    assert api.get("/api/v1/mi-telegram", headers=datos["portal"]).json()["disponible"] is False
    assert api.post("/api/v1/mi-telegram/enlace", headers=datos["portal"]).status_code == 409
    _escribir(api, f"/start {codigo}")
    assert _vinculos()[0].chat_id is None


def test_sin_bot_configurado_no_se_ofrece_y_el_webhook_rechaza(api, datos, monkeypatch):
    monkeypatch.setattr(get_settings(), "telegram_bot_token", "")
    assert api.get("/api/v1/mi-telegram", headers=datos["portal"]).json()["disponible"] is False
    assert _escribir(api, "/start x").status_code == 401


def test_solo_el_cliente_usa_estas_rutas(api, datos):
    assert api.get("/api/v1/mi-telegram", headers=datos["admin"]).status_code == 403
    assert api.get("/api/v1/mi-telegram").status_code == 401


# --- Bot -------------------------------------------------------------------------


def test_webhook_rechaza_secreto_falso(api, datos, mensajes):
    codigo = _codigo(api, datos)
    assert _escribir(api, f"/start {codigo}", secreto="otro").status_code == 401
    assert _vinculos()[0].chat_id is None and mensajes == []


@pytest.mark.parametrize("cuerpo", [
    {}, {"message": None}, {"message": {"chat": "x"}}, {"message": {"chat": {"type": "private"}}},
])
def test_webhook_tolera_mensajes_raros(api, datos, mensajes, cuerpo):
    r = api.post(
        RUTA_WEBHOOK, json=cuerpo,
        headers={"X-Telegram-Bot-Api-Secret-Token": telegram.secreto_webhook()},
    )
    assert r.status_code == 200 and mensajes == []


def test_no_vincula_grupos(api, datos, mensajes):
    _escribir(api, f"/start {_codigo(api, datos)}", chat=-100, tipo="group")
    assert mensajes == [] and _vinculos()[0].chat_id is None


def test_baja_por_chat_y_por_portal(api, vinculado, mensajes):
    _escribir(api, "/baja")
    assert _vinculos() == []
    _escribir(api, f"/start {_codigo(api, vinculado)}")
    assert api.delete("/api/v1/mi-telegram", headers=vinculado["portal"]).status_code == 200
    assert _vinculos() == []
    mensajes.clear()
    _cambiar_estado(api, vinculado)
    assert mensajes == []


def test_responde_segun_tenga_o_no_los_avisos(api, datos, mensajes, monkeypatch):
    monkeypatch.setattr(get_settings(), "frontend_url", "https://boxly.test/")
    for escrito in ("hola", "/start", "/ayuda"):
        _escribir(api, escrito)
        assert "Para activar los avisos" in mensajes[-1][1]
        assert "https://boxly.test/portal" in mensajes[-1][1]
        assert "Ver ejemplos" in mensajes[-1][1]
    _escribir(api, f"/start {_codigo(api, datos)}")
    _escribir(api, "¿cómo va mi auto?")
    assert "están activados" in mensajes[-1][1] and "{" not in mensajes[-1][1]
    _escribir(api, "Baja")
    assert "no te mandamos más avisos" in mensajes[-1][1] and _vinculos() == []


def test_un_interesado_prueba_la_demo_sin_vincularse(api, datos, mensajes):
    _escribir(api, "/start demo")
    assert mensajes[-1][1] == demo.BIENVENIDA
    for tocado, esperado in (
        ("Ver ejemplos", demo.OTRO), ("Auto listo", "ya está listo"), ("Planes y precios", "por mes"),
        ("Tengo una duda", "más nos hacen"), ("¿Cómo se paga?", "Mercado Pago"),
    ):
        _escribir(api, tocado)
        assert esperado in mensajes[-1][1]
    assert _vinculos() == []


def test_cada_estado_tiene_su_mensaje():
    assert set(service._ESTADO_PARA_EL_CLIENTE) == set(ESTADOS_ORDEN)


# --- Avisos de la orden ------------------------------------------------------------


def test_cambio_de_estado_avisa_aunque_no_haya_correo(api, vinculado, mensajes):
    _cambiar_estado(api, vinculado)
    [(chat, texto)] = mensajes
    assert chat == CHAT
    for parte in ("Taller El Pistón", "Ford Focus (AA111BB)", "Ingresado", "Ya lo recibimos",
                  f"/portal/orden/{vinculado['orden']}"):
        assert parte in texto
    [aviso] = api.get(
        f"/api/v1/ordenes/{vinculado['orden']}/notificaciones", headers=vinculado["admin"]
    ).json()
    assert (aviso["canal"], aviso["destinatario"], aviso["resultado"]) == ("telegram", "Telegram", "enviado")
    assert str(CHAT) not in str(aviso)


def test_el_cobro_avisa_con_el_monto(api, vinculado, mensajes):
    with SessionLocal() as db:
        db.get(Orden, vinculado["orden"]).estado = "listo"
        db.commit()
    r = api.post(
        f"/api/v1/ordenes/{vinculado['orden']}/cobro", json={"monto": 15000}, headers=vinculado["admin"]
    )
    assert r.status_code in (200, 201), r.text
    [(_, texto)] = mensajes
    assert "15.000" in texto


def test_sin_vinculo_no_se_manda_nada(api, datos, mensajes):
    _cambiar_estado(api, datos)
    assert mensajes == []
    with SessionLocal() as db:
        assert db.scalars(select(Notificacion)).all() == []


def test_si_el_plan_baja_dejan_de_salir(api, vinculado, mensajes):
    _plan("esencial")
    _cambiar_estado(api, vinculado)
    assert mensajes == []


def test_si_bloqueo_el_bot_se_borra_el_vinculo(api, vinculado, mensajes):
    mensajes.respuesta = ResultadoTelegram("fallido", "bot was blocked", chat_perdido=True)
    _cambiar_estado(api, vinculado)
    assert _vinculos() == []
    with SessionLocal() as db:
        [aviso] = db.scalars(select(Notificacion)).all()
        assert (aviso.resultado, aviso.error) == ("fallido", "bot was blocked")
        assert db.get(Orden, vinculado["orden"]).estado == "ingresado"


# --- Avisos de turnos --------------------------------------------------------------


def _fecha(dias=7, hora=10):
    dia = datetime.now(ZONA_ARGENTINA).replace(tzinfo=None) + timedelta(days=dias)
    return dia.replace(hour=hora, minute=0, second=0, microsecond=0)


def _turno(api, datos, fecha):
    r = api.post(
        "/api/v1/turnos",
        json={"cliente_id": datos["cliente"], "vehiculo_id": datos["auto"], "fecha_hora": fecha.isoformat()},
        headers=datos["admin"],
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_ciclo_de_un_turno(api, vinculado, mensajes):
    fecha = _fecha()
    id_ = _turno(api, vinculado, fecha)
    assert "Tenés un turno el" in mensajes[-1][1] and f"{fecha:%d/%m} a las 10:00" in mensajes[-1][1]

    ruta = f"/api/v1/turnos/{id_}"
    api.put(ruta, json={"notas": "Traer cédula"}, headers=vinculado["admin"])
    assert len(mensajes) == 1  # una nota no le importa al cliente

    api.put(ruta, json={"fecha_hora": _fecha(hora=14).isoformat()}, headers=vinculado["admin"])
    assert "Tu turno cambió" in mensajes[-1][1] and "14:00" in mensajes[-1][1]

    api.put(f"{ruta}/estado", json={"estado": "confirmado"}, headers=vinculado["admin"])
    assert "está confirmado" in mensajes[-1][1]
    api.put(f"{ruta}/estado", json={"estado": "confirmado"}, headers=vinculado["admin"])
    assert len(mensajes) == 3  # repetir el estado no repite el aviso

    api.delete(ruta, headers=vinculado["admin"])
    assert "Se canceló tu turno" in mensajes[-1][1] and len(mensajes) == 4


def test_un_turno_pasado_no_avisa(api, vinculado, mensajes):
    id_ = _turno(api, vinculado, _fecha(dias=-3))
    api.put(f"/api/v1/turnos/{id_}/estado", json={"estado": "cancelado"}, headers=vinculado["admin"])
    assert mensajes == []


def test_el_turno_de_otro_cliente_no_llega_a_este_chat(api, vinculado, mensajes):
    r = api.post(
        "/api/v1/turnos", json={"cliente_id": vinculado["otro"], "fecha_hora": _fecha().isoformat()},
        headers=vinculado["admin"],
    )
    assert r.status_code == 201 and mensajes == []


def test_borrar_el_cliente_borra_su_vinculo(api, datos):
    with SessionLocal() as db:
        db.add(VinculoTelegram(cliente_id=datos["otro"], taller_id=1, chat_id=7))
        db.add(Turno(cliente_id=datos["otro"], registrado_por_id=1, fecha_hora=_fecha(), taller_id=1))
        db.commit()
    assert api.delete(f"/api/v1/clientes/{datos['otro']}", headers=datos["admin"]).status_code == 200
    assert _vinculos() == []


# --- Llamadas a Telegram -----------------------------------------------------------


@pytest.mark.parametrize("estado,cuerpo,esperado,perdido", [
    (200, {"ok": True}, "enviado", False),
    (403, {"ok": False, "description": "Forbidden: bot was blocked by the user"}, "fallido", True),
    (400, {"ok": False, "description": "Bad Request: chat not found"}, "fallido", True),
    (429, {"ok": False, "description": "Too Many Requests"}, "fallido", False),
])
def test_resultado_segun_la_respuesta(monkeypatch, estado, cuerpo, esperado, perdido):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(estado, json=cuerpo))
    envio = telegram.enviar(CHAT, "hola")
    assert (envio.resultado, envio.chat_perdido) == (esperado, perdido)


def test_el_nombre_del_taller_va_en_negrita(monkeypatch):
    enviados = []

    def post(url, json, timeout):
        enviados.append(json)
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(httpx, "post", post)
    telegram.enviar(CHAT, "🔧 Taller <b>*_Ñandú\n\nHola")
    telegram.enviar(CHAT, "Hola")
    con_titulo, sin_titulo = enviados
    # El emoji ocupa dos lugares en UTF-16; los signos raros viajan como texto.
    assert con_titulo["entities"] == [{"type": "bold", "offset": 0, "length": 20}]
    assert "parse_mode" not in con_titulo and sin_titulo["entities"] == []


def test_un_mensaje_con_opciones_e_imagen(monkeypatch):
    enviados = []

    def llamar(metodo, datos):
        enviados.append((metodo, datos))
        return 200, {"ok": True}

    monkeypatch.setattr(telegram, "llamar", llamar)
    opciones = tuple(Opcion(str(i), f"Opción {i}") for i in range(3))
    telegram.enviar_mensaje(CHAT, Mensaje("🔧 *Taller* de _Ana_ 2*3*4", opciones, "https://x.test/a.jpg"))
    telegram.enviar_mensaje(CHAT, Mensaje("Chau"))
    (foto, con_foto), (texto, sin_opciones) = enviados
    assert (foto, texto) == ("sendPhoto", "sendMessage")
    assert con_foto["caption"] == "🔧 Taller de Ana 2*3*4"
    assert con_foto["caption_entities"] == [
        {"type": "bold", "offset": 3, "length": 6}, {"type": "italic", "offset": 13, "length": 3},
    ]
    assert [len(fila) for fila in con_foto["reply_markup"]["keyboard"]] == [2, 1]
    assert sin_opciones["reply_markup"] == {"remove_keyboard": True}


def test_la_clave_del_bot_no_llega_a_los_registros(monkeypatch, caplog):
    def cortado(url, **_):
        raise httpx.ConnectError(f"no se pudo abrir {url}")

    monkeypatch.setattr(httpx, "post", cortado)
    with caplog.at_level(logging.DEBUG):
        envio = telegram.enviar(CHAT, "hola")
    assert envio.resultado == "fallido"
    assert TOKEN not in caplog.text and TOKEN not in envio.error
    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)


def test_un_cliente_no_toca_el_vinculo_de_otro_taller(api, vinculado):
    with SessionLocal() as db:
        db.add(Taller(id=2, nombre="Taller Norte", plan_codigo="pro", estado="activo"))
        db.flush()
        ajeno = Cliente(nombre="Caro", apellido="Sur", dni="30", taller_id=2)
        db.add(ajeno)
        db.flush()
        cuenta = Usuario(
            nombre="Caro", apellido="Sur", email="caro@x.com", password_hash=hash_password("x"),
            rol=RolUsuario.cliente, cliente_id=ajeno.id, taller_id=2,
        )
        db.add(cuenta)
        db.commit()
        header = _header(cuenta.id)
    assert api.get("/api/v1/mi-telegram", headers=header).json()["vinculado"] is False
    api.delete("/api/v1/mi-telegram", headers=header)
    assert [v.chat_id for v in _vinculos()] == [CHAT]
