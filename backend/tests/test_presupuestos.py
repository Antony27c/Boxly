"""Presupuesto online: el taller lo envía y el cliente lo responde desde su portal."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.v1.ordenes import service as ordenes_service
from app.api.v1.presupuestos import recordatorios
from app.api.v1.telegram import service as telegram_service
from app.core import telegram
from app.core.email import ResultadoEnvio
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Cliente, DetalleOrden, Orden, Presupuesto, Repuesto, Taller, Usuario, Vehiculo
from app.models.usuario import RolUsuario


@pytest.fixture
def correos(monkeypatch):
    enviados = []

    async def falso(*args, **kwargs):
        enviados.append(args)
        return ResultadoEnvio("enviado", "Presupuesto")

    monkeypatch.setattr(ordenes_service, "enviar_presupuesto", falso)
    return enviados


@pytest.fixture
def e(correos):
    """Una orden en diagnóstico con frenos (repuesto) y amortiguadores (mano de obra)."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.get(Taller, 1).plan_codigo = "pro"
        otro = Taller(nombre="Otro")
        ana = Cliente(nombre="Ana", apellido="Paz", dni="1", email="ana@x.com")
        leo = Cliente(nombre="Leo", apellido="Gil", dni="2", email="leo@x.com")
        db.add_all([otro, ana, leo])
        db.flush()

        def cuenta(rol, correo, **extra):
            usuario = Usuario(
                nombre=correo, apellido="X", email=f"{correo}@u.com", password_hash=hash_password("x"),
                rol=rol, **extra,
            )
            db.add(usuario)
            db.flush()
            return usuario

        usuarios = {
            "recepcion": cuenta(RolUsuario.recepcion, "recepcion"),
            "mecanico": cuenta(RolUsuario.mecanico, "mecanico"),
            "ana": cuenta(RolUsuario.cliente, "ana", cliente_id=ana.id),
            "leo": cuenta(RolUsuario.cliente, "leo", cliente_id=leo.id),
            "ajeno": cuenta(RolUsuario.administrador, "ajeno", taller_id=otro.id),
        }
        auto = Vehiculo(cliente_id=ana.id, patente="AA1", marca="Ford", modelo="Focus")
        pastillas = Repuesto(codigo="P1", nombre="Pastillas", stock=8, precio=Decimal("100"))
        db.add_all([auto, pastillas])
        db.flush()
        orden = Orden(
            cliente_id=ana.id, vehiculo_id=auto.id, creado_por_id=usuarios["recepcion"].id,
            mecanico_id=usuarios["mecanico"].id, codigo="OT-1", estado="en_diagnostico",
            descripcion_ingreso="Ruido al frenar", fecha_ingreso=datetime.now(timezone.utc),
        )
        db.add(orden)
        db.flush()
        db.add_all([
            DetalleOrden(
                orden_id=orden.id, repuesto_id=pastillas.id, descripcion="Pastillas", cantidad=2,
                precio_unitario=Decimal("100"),
            ),
            DetalleOrden(
                orden_id=orden.id, descripcion="Amortiguadores", cantidad=1, precio_unitario=Decimal("500")
            ),
        ])
        db.commit()
        ids = SimpleNamespace(orden=orden.id, repuesto=pastillas.id, ana=ana.id)
        tokens = {
            n: {"Authorization": f"Bearer {create_access_token(u.id)}"} for n, u in usuarios.items()
        }
    with TestClient(app) as api:
        base = f"/api/v1/ordenes/{ids.orden}"
        mia = f"/api/v1/mis-ordenes/{ids.orden}"

        def enviar(quien="recepcion"):
            return api.post(f"{base}/presupuestos", headers=tokens[quien])

        def responder(presupuesto, decisiones, quien="ana"):
            return api.post(
                f"{mia}/presupuestos/{presupuesto['id']}/respuesta", headers=tokens[quien],
                json={"decisiones": [
                    {"item_id": i["id"], "acepta": a}
                    for i, a in zip(presupuesto["items"], decisiones, strict=False)
                ]},
            )

        yield SimpleNamespace(
            api=api, tokens=tokens, ids=ids, base=base, mia=mia, enviar=enviar, responder=responder
        )


def _stock(e):
    with SessionLocal() as db:
        return db.get(Repuesto, e.ids.repuesto).stock


def _plan(codigo):
    with SessionLocal() as db:
        db.get(Taller, 1).plan_codigo = codigo
        db.commit()


def _lineas(e):
    return [d["descripcion"] for d in e.api.get(f"{e.base}/detalles", headers=e.tokens["recepcion"]).json()]


def _pendientes(e):
    return e.api.get("/api/v1/presupuestos/pendientes", headers=e.tokens["recepcion"]).json()


def test_se_envia_y_el_cliente_lo_ve(e, correos):
    r = e.enviar()
    assert r.status_code == 201, r.text
    assert (r.json()["numero"], r.json()["estado"], r.json()["total"]) == (1, "enviado", "700.00")
    [aviso] = correos
    assert aviso[0] == "ana@x.com" and aviso[-3] == "$ 700,00"
    assert aviso[-2].endswith(f"/portal/orden/{e.ids.orden}")
    orden = e.api.get(e.mia, headers=e.tokens["ana"]).json()
    assert [i["descripcion"] for i in orden["presupuestos"][0]["items"]] == ["Pastillas", "Amortiguadores"]
    assert orden["costo_estimado"] == "700.00"
    assert [p["situacion"] for p in _pendientes(e)] == ["esperando"]
    avisos = e.api.get(f"{e.base}/notificaciones", headers=e.tokens["recepcion"]).json()
    assert [a["tipo"] for a in avisos] == ["presupuesto"]


def test_sin_cuenta_el_correo_lleva_a_activarla_y_de_ahi_al_presupuesto(e, correos):
    with SessionLocal() as db:
        db.query(Usuario).filter(Usuario.cliente_id == e.ids.ana).delete()
        db.commit()
    assert e.enviar().status_code == 201
    enlace = correos[0][-2]
    assert "/activar#token=" in enlace and enlace.endswith(f"&ir=/portal/orden/{e.ids.orden}")


def test_acepta_una_parte_y_lo_demas_sale_de_la_orden(e):
    presupuesto = e.enviar().json()
    r = e.responder(presupuesto, [False, True])
    assert r.status_code == 200, r.text
    datos = r.json()
    assert (datos["estado"], datos["medio"], datos["total_aceptado"]) == ("respondido", "portal", "500.00")
    assert [i["aceptado"] for i in datos["items"]] == [False, True]
    assert _lineas(e) == ["Amortiguadores"]
    assert _stock(e) == 10  # volvieron las dos pastillas
    orden = e.api.get(e.base, headers=e.tokens["recepcion"]).json()
    assert orden["costo_estimado"] == "500.00"
    historial = e.api.get(f"{e.base}/historial", headers=e.tokens["recepcion"]).json()
    assert historial[-1]["comentario"] == (
        "El cliente aceptó 1 de 2 trabajos del presupuesto 1 desde el portal"
    )
    [fila] = _pendientes(e)
    assert fila["situacion"] == "aceptado_en_parte" and fila["cliente"] == "Ana Paz"
    assert fila["total"] == "500.00"
    e.api.post(f"{e.base}/presupuestos/{datos['id']}/visto", headers=e.tokens["recepcion"])
    assert _pendientes(e) == []


def test_box_lo_acepta_entero(e):
    _plan("esencial")
    presupuesto = e.enviar().json()
    assert presupuesto["por_partes"] is False
    assert e.responder(presupuesto, [True, False]).status_code == 422
    assert e.responder(presupuesto, [True, True]).status_code == 200
    assert _lineas(e) == ["Pastillas", "Amortiguadores"] and _stock(e) == 8


def test_cambiar_de_plan_no_cambia_lo_ya_enviado(e):
    presupuesto = e.enviar().json()
    _plan("esencial")
    assert e.responder(presupuesto, [True, False]).status_code == 200


def test_hay_que_decidir_sobre_todos_los_trabajos(e):
    presupuesto = e.enviar().json()
    assert e.responder(presupuesto, [True]).status_code == 422
    presupuesto["items"][1]["id"] = 999
    assert e.responder(presupuesto, [True, True]).status_code == 422


def test_no_se_responde_dos_veces(e):
    presupuesto = e.enviar().json()
    assert e.responder(presupuesto, [False, False]).status_code == 200
    assert e.responder(presupuesto, [True, True]).status_code == 409
    assert _stock(e) == 10


def test_lo_que_espera_respuesta_no_se_toca(e):
    presupuesto = e.enviar().json()
    linea = e.api.get(f"{e.base}/detalles", headers=e.tokens["recepcion"]).json()[1]["id"]
    ruta = f"{e.base}/detalles/{linea}"
    recepcion = e.tokens["recepcion"]
    assert e.api.patch(ruta, json={"precio_unitario": 900}, headers=recepcion).status_code == 409
    assert e.api.delete(ruta, headers=recepcion).status_code == 409
    assert e.enviar().status_code == 409
    assert e.responder(presupuesto, [True, True]).status_code == 200
    # El precio aceptado no cambia, pero el trabajo se puede quitar.
    assert e.api.patch(ruta, json={"precio_unitario": 900}, headers=recepcion).status_code == 409
    assert e.api.delete(ruta, headers=recepcion).status_code == 200
    [guardado] = e.api.get(f"{e.base}/presupuestos", headers=recepcion).json()
    assert guardado["items"][1]["descripcion"] == "Amortiguadores"


def test_un_arreglo_nuevo_va_en_otro_presupuesto(e):
    e.responder(e.enviar().json(), [True, True])
    r = e.enviar()
    assert r.status_code == 409 and "nuevos" in r.json()["detail"]
    linea = {"descripcion": "Discos", "cantidad": 1, "precio_unitario": "300"}
    e.api.post(f"{e.base}/detalles", json=linea, headers=e.tokens["recepcion"])
    segundo = e.enviar().json()
    assert segundo["numero"] == 2 and [i["descripcion"] for i in segundo["items"]] == ["Discos"]
    assert e.api.get(e.base, headers=e.tokens["recepcion"]).json()["costo_estimado"] == "1000.00"


def test_sin_precio_no_se_envia(e):
    linea = {"descripcion": "Revisar tren delantero", "cantidad": 1}
    assert e.api.post(f"{e.base}/detalles", json=linea, headers=e.tokens["mecanico"]).status_code == 201
    assert e.enviar().status_code == 409


def test_anular_deja_cambiar_y_mandar_otro(e):
    presupuesto = e.enviar().json()
    recepcion = e.tokens["recepcion"]
    r = e.api.post(f"{e.base}/presupuestos/{presupuesto['id']}/anular", headers=recepcion)
    assert r.json()["estado"] == "anulado"
    assert e.responder(presupuesto, [True, True]).status_code == 409
    assert e.api.get(e.mia, headers=e.tokens["ana"]).json()["presupuestos"] == []
    assert e.enviar().json()["numero"] == 2


def test_la_duda_no_cierra_el_presupuesto(e):
    presupuesto = e.enviar().json()
    ruta = f"{e.mia}/presupuestos/{presupuesto['id']}/consulta"
    assert e.api.post(ruta, json={"texto": "  "}, headers=e.tokens["ana"]).status_code == 422
    r = e.api.post(ruta, json={"texto": "¿Es urgente?"}, headers=e.tokens["ana"])
    assert r.status_code == 200 and r.json()["estado"] == "enviado"
    assert [p["situacion"] for p in _pendientes(e)] == ["duda"]
    e.api.post(f"{e.base}/presupuestos/{presupuesto['id']}/visto", headers=e.tokens["recepcion"])
    assert [p["situacion"] for p in _pendientes(e)] == ["esperando"]
    assert e.responder(presupuesto, [True, True]).status_code == 200
    assert [p["situacion"] for p in _pendientes(e)] == ["aceptado"]


def test_recepcion_anota_lo_que_contesto_por_telefono(e):
    presupuesto = e.enviar().json()
    decisiones = [{"item_id": i["id"], "acepta": True} for i in presupuesto["items"]]
    ruta = f"{e.base}/presupuestos/{presupuesto['id']}/respuesta"
    sin_medio = e.api.post(ruta, json={"decisiones": decisiones}, headers=e.tokens["recepcion"])
    assert sin_medio.status_code == 422
    r = e.api.post(
        ruta, json={"decisiones": decisiones, "medio": "telefono"}, headers=e.tokens["recepcion"]
    )
    assert r.status_code == 200 and r.json()["respondido_por_nombre"] == "recepcion X"
    assert _pendientes(e) == []


def test_no_se_cobra_con_un_presupuesto_sin_respuesta(e):
    presupuesto = e.enviar().json()
    recepcion = e.tokens["recepcion"]
    e.api.patch(e.base, json={"estado": "listo", "comentario_cambio": "Terminado"}, headers=recepcion)
    assert e.api.post(f"{e.base}/cobro", json={"monto": 700}, headers=recepcion).status_code == 409
    e.responder(presupuesto, [True, True])
    assert e.api.post(f"{e.base}/cobro", json={"monto": 700}, headers=recepcion).status_code == 200


def test_cancelar_la_orden_anula_el_presupuesto(e):
    presupuesto = e.enviar().json()
    recepcion = e.tokens["recepcion"]
    e.api.patch(e.base, json={"estado": "cancelado", "comentario_cambio": "No viene"}, headers=recepcion)
    assert e.responder(presupuesto, [True, True]).status_code == 409
    assert _stock(e) == 10 and _pendientes(e) == []


def test_una_orden_pendiente_con_presupuesto_se_puede_eliminar(e):
    with SessionLocal() as db:
        db.get(Orden, e.ids.orden).estado = "pendiente"
        db.commit()
    assert e.enviar().status_code == 201
    assert e.api.delete(e.base, headers=e.tokens["recepcion"]).status_code == 200


def test_quien_puede_que(e):
    assert e.enviar("mecanico").status_code == 403
    assert e.enviar("ana").status_code == 403
    assert e.enviar("ajeno").status_code == 404
    presupuesto = e.enviar().json()
    assert e.responder(presupuesto, [True, True], "leo").status_code == 404
    assert e.responder(presupuesto, [True, True], "recepcion").status_code == 403
    assert e.api.get(f"{e.base}/presupuestos", headers=e.tokens["ajeno"]).status_code == 404
    assert e.api.get("/api/v1/presupuestos/pendientes", headers=e.tokens["ajeno"]).json() == []
    assert e.api.get("/api/v1/presupuestos/pendientes", headers=e.tokens["mecanico"]).status_code == 403
    [visto] = e.api.get(f"{e.base}/presupuestos", headers=e.tokens["mecanico"]).json()
    assert visto["total"] is None and visto["items"][0]["precio_unitario"] is None


def test_la_foto_de_un_trabajo_viaja_en_el_presupuesto(e):
    linea = e.api.get(f"{e.base}/detalles", headers=e.tokens["mecanico"]).json()[0]["id"]
    foto = BytesIO()
    Image.new("RGB", (20, 20), "red").save(foto, "PNG")

    def subir(detalle_id):
        return e.api.post(
            f"{e.base}/imagenes", headers=e.tokens["mecanico"], data={"detalle_id": detalle_id},
            files={"archivo": ("f.png", foto.getvalue(), "image/png")},
        )

    assert subir(999).status_code == 404
    assert subir(linea).status_code == 201
    presupuesto = e.enviar().json()
    assert [len(i["fotos"]) for i in presupuesto["items"]] == [1, 0]
    # Aunque no lo acepte y la línea se vaya, la foto queda en el presupuesto.
    respondido = e.responder(presupuesto, [False, True]).json()
    assert [len(i["fotos"]) for i in respondido["items"]] == [1, 0]


def test_el_aviso_de_telegram_lleva_los_trabajos(e, monkeypatch):
    monkeypatch.setattr(telegram, "configurado", lambda: False)
    e.enviar()
    with SessionLocal() as db:
        texto = telegram_service._texto_orden(db, db.get(Orden, e.ids.orden), "", "presupuesto")
    assert "• Pastillas: $200" in texto and "Total: $700" in texto
    assert f"/portal/orden/{e.ids.orden}" in texto


def test_recuerda_una_vez_lo_que_lleva_un_dia_sin_respuesta(e, correos):
    presupuesto = e.enviar().json()
    assert recordatorios.recordar() == 0  # recién salió

    def enviado_hace(**tiempo):
        with SessionLocal() as db:
            fila = db.get(Presupuesto, presupuesto["id"])
            fila.enviado_en = datetime.now(timezone.utc) - timedelta(**tiempo)
            fila.recordado_en = None
            db.commit()

    enviado_hace(days=8)
    assert recordatorios.recordar() == 0
    enviado_hace(hours=25)
    _plan("esencial")
    assert recordatorios.recordar() == 0
    _plan("pro")
    assert (recordatorios.recordar(), recordatorios.recordar()) == (1, 0)
    assert [c[-1] for c in correos] == [False, True]
    enviado_hace(hours=25)
    ruta = f"{e.mia}/presupuestos/{presupuesto['id']}/consulta"
    e.api.post(ruta, json={"texto": "¿Es urgente?"}, headers=e.tokens["ana"])
    assert recordatorios.recordar() == 0  # le toca contestar al taller


def test_cada_trabajo_dice_en_que_esta(e):
    def estados():
        filas = e.api.get(f"{e.base}/detalles", headers=e.tokens["mecanico"]).json()
        return [f["presupuesto"] for f in filas]

    assert estados() == [None, None]
    presupuesto = e.enviar().json()
    assert estados() == ["esperando", "esperando"]
    e.responder(presupuesto, [False, True])
    assert estados() == ["aceptado"]
