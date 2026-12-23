"""El correo con el que el taller paga la suscripción en Mercado Pago."""
import pytest

from app.api.v1.suscripcion_mp import cliente_mp, service
from tests.test_preapprovals_huerfanas import (  # noqa: F401 (fixtures)
    BASE,
    _paginas_mp,
    _preapproval_mp,
    _settings,
    api,
    datos,
)

RUTA = f"{BASE}/cobro-automatico"


@pytest.fixture
def mp(monkeypatch):
    _settings(monkeypatch)
    hecho = {"creadas": [], "canceladas": []}

    def crear(token, **campos):
        hecho["creadas"].append(campos)
        return {"id": "pre-nueva", "status": "pending", "init_point": "https://mp.test/init"}

    monkeypatch.setattr(cliente_mp, "crear_preapproval", crear)
    monkeypatch.setattr(cliente_mp, "cancelar_preapproval", lambda t, i: hecho["canceladas"].append(i))
    return hecho


def _con_mp(monkeypatch, *preapprovals):
    _paginas_mp(monkeypatch, [{"paging": {"total": len(preapprovals)}, "results": list(preapprovals)}])


def test_paga_con_el_correo_indicado(api, datos, mp, monkeypatch):  # noqa: F811
    _con_mp(monkeypatch)
    r = api.post(RUTA, json={"correo": "pagador@mp.com"}, headers=datos["headers"]["admin"])
    assert r.status_code == 201, r.text
    assert mp["creadas"][0]["payer_email"] == "pagador@mp.com"
    assert api.post(RUTA, json={"correo": "no"}, headers=datos["headers"]["admin"]).status_code == 422


def test_con_correo_reemplaza_la_pendiente(api, datos, mp, monkeypatch):  # noqa: F811
    _con_mp(monkeypatch, _preapproval_mp("pre-vieja", "taller-1"))
    r = api.post(RUTA, json={"correo": "otro@mp.com"}, headers=datos["headers"]["admin"])
    assert r.status_code == 201
    assert mp["canceladas"] == ["pre-vieja"] and len(mp["creadas"]) == 1


def test_con_correo_nunca_cancela_una_ya_autorizada(api, datos, mp, monkeypatch):  # noqa: F811
    viva = _preapproval_mp("pre-viva", "taller-1", status="authorized", init_point="https://mp.test/v")
    _con_mp(monkeypatch, viva)
    monkeypatch.setattr(cliente_mp, "obtener_preapproval", lambda t, i: viva)
    monkeypatch.setattr(cliente_mp, "actualizar_preapproval", lambda *a, **k: viva)
    r = api.post(RUTA, json={"correo": "otro@mp.com"}, headers=datos["headers"]["admin"])
    assert r.status_code == 201
    assert mp == {"creadas": [], "canceladas": []}


@pytest.mark.parametrize("transitorio,codigo", [(True, 502), (False, 400)])
def test_si_mp_no_la_acepta_dice_por_que(api, datos, mp, monkeypatch, transitorio, codigo):  # noqa: F811
    _con_mp(monkeypatch)

    def falla(token, **campos):
        raise cliente_mp.MercadoPagoError("x", transitorio=transitorio)

    monkeypatch.setattr(cliente_mp, "crear_preapproval", falla)
    r = api.post(RUTA, json={"correo": "a@mp.com"}, headers=datos["headers"]["admin"])
    assert r.status_code == codigo
    assert r.json()["detail"] == (service.DETALLE_MP if transitorio else service.DETALLE_RECHAZO)
