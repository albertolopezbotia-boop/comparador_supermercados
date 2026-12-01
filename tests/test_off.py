import json
from datetime import datetime, timedelta

import pytest

from comparador.almacen import Almacen
from comparador.salud import open_food_facts
from comparador.salud.open_food_facts import buscar_ingredientes_off, buscar_ingredientes_off_detalle

T0 = datetime(2026, 12, 1, 10, 0, 0)


class FakeHttp:
    """Simula la función HTTP: respuestas por orden; Exception se lanza."""

    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []

    def __call__(self, url, cabeceras, timeout):
        self.llamadas.append((url, cabeceras, timeout))
        r = self.respuestas.pop(0)
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, str) else json.dumps(r)


@pytest.fixture(autouse=True)
def _sin_peticion_previa():
    open_food_facts._ultima_peticion = None


@pytest.fixture
def almacen(tmp_path):
    a = Almacen(tmp_path / "d.sqlite")
    yield a
    a.cerrar()


def _buscar(http, almacen, ean=None, nombre="Tomate frito", esperas=None, **kw):
    esperas = [] if esperas is None else esperas
    return buscar_ingredientes_off(ean, nombre, almacen, http=http,
                                   dormir=esperas.append, ahora=kw.pop("ahora", T0), **kw)


def test_por_ean_y_cache(almacen):
    http = FakeHttp({"product": {"ingredients_text_es": "tomate, sal"}})
    assert _buscar(http, almacen, ean="123") == "tomate, sal"
    assert _buscar(http, almacen, ean="123") == "tomate, sal"
    assert len(http.llamadas) == 1
    url, cab, timeout = http.llamadas[0]
    assert "/api/v2/product/123.json" in url and "ingredients_text_es" in url
    assert cab["User-Agent"] == "comparador-super/0.1 (uso personal)"
    assert timeout == 10


def test_503_devuelve_none_y_no_cachea(almacen):
    http = FakeHttp(OSError("HTTP 503"), {"product": {"ingredients_text": "tomate"}})
    assert _buscar(http, almacen, ean="123") is None
    assert almacen.off_reciente("ean:123", 30, ahora=T0) == (False, None)
    # la segunda llamada reintenta y ahora cachea
    assert _buscar(http, almacen, ean="123") == "tomate"
    assert _buscar(http, almacen, ean="123") == "tomate"
    assert len(http.llamadas) == 2


def test_json_malo_no_cachea(almacen):
    http = FakeHttp("<html>no json</html>")
    assert _buscar(http, almacen, ean="1") is None
    assert almacen.off_reciente("ean:1", 30, ahora=T0) == (False, None)


def test_fallo_por_ean_cae_a_nombre(almacen):
    http = FakeHttp({"status": 0, "product": {}},
                    {"products": [{"product_name": "Tomate frito", "ingredients_text": "tomate, aceite"}]})
    assert _buscar(http, almacen, ean="9", nombre="Tomate Frito") == "tomate, aceite"
    assert "search_terms=" in http.llamadas[1][0]
    assert "countries_tags_en=spain" in http.llamadas[1][0]
    assert "page_size=5" in http.llamadas[1][0]
    assert almacen.off_reciente("nombre:tomate frito", 30, ahora=T0) == (True, "tomate, aceite")
    # el fallo por EAN también se cachea como no encontrado
    assert almacen.off_reciente("ean:9", 30, ahora=T0) == (True, None)


def test_sin_resultado_se_cachea_como_miss(almacen):
    http = FakeHttp({"products": []})
    assert _buscar(http, almacen, nombre="Cosa rara") is None
    assert _buscar(http, almacen, nombre="Cosa rara") is None
    assert len(http.llamadas) == 1
    assert almacen.off_reciente("nombre:cosa rara", 30, ahora=T0) == (True, None)


def test_cache_caduca_a_los_30_dias(almacen):
    http = FakeHttp({"products": []}, {"products": [{"product_name": "Cosa", "ingredients_text": "x"}]})
    _buscar(http, almacen, nombre="Cosa")
    assert _buscar(http, almacen, nombre="Cosa", ahora=T0 + timedelta(days=31)) == "x"
    assert len(http.llamadas) == 2


def test_prefiere_texto_en_espanol(almacen):
    http = FakeHttp({"products": [{"product_name": "Tomate frito", "ingredients_text_es": "es", "ingredients_text": "en"}]})
    assert _buscar(http, almacen, nombre="Tomate frito") == "es"


def test_texto_vacio_es_miss(almacen):
    http = FakeHttp({"product": {"ingredients_text_es": "  ", "ingredients_text": ""}},
                    {"products": [{"product_name": "Tomate frito", "ingredients_text": ""}]})
    assert _buscar(http, almacen, ean="5") is None
    assert almacen.off_reciente("ean:5", 30, ahora=T0) == (True, None)


def test_pausa_entre_peticiones_reales(almacen):
    http = FakeHttp({"product": {}}, {"products": []})
    esperas = []
    _buscar(http, almacen, ean="7", esperas=esperas)
    # dos peticiones reales -> una espera de 1 s entre ambas (no antes de la primera)
    assert len(esperas) == 1 and 0 < esperas[0] <= 1.0


def test_respuesta_con_forma_inesperada(almacen):
    http = FakeHttp([1, 2, 3])
    assert _buscar(http, almacen, ean="8") is None
    assert almacen.off_reciente("ean:8", 30, ahora=T0) == (False, None)


def _prod(nombre, ing):
    return {"product_name": nombre, "ingredients_text": ing}


def test_nombre_acepta_el_primero_que_coincide(almacen):
    http = FakeHttp({"products": [_prod("Leche entera", "leche"), _prod("Yogur natural", "leche, fermentos"),
                                  _prod("Tomate frito Hacendado", "tomate, aceite"),
                                  _prod("Tomate frito otro", "no")]})
    assert _buscar(http, almacen, nombre="Tomate frito") == "tomate, aceite"


def test_nombre_ninguno_coincide_cachea_miss(almacen):
    http = FakeHttp({"products": [_prod("Leche entera", "leche"), _prod("Yogur natural", "y")]})
    assert _buscar(http, almacen, nombre="Tomate frito") is None
    assert almacen.off_reciente("nombre:tomate frito", 30, ahora=T0) == (True, None)
    assert _buscar(http, almacen, nombre="Tomate frito") is None
    assert len(http.llamadas) == 1


def test_detalle_indica_la_fuente(almacen):
    http = FakeHttp({"product": {"ingredients_text": "tomate"}})
    r = buscar_ingredientes_off_detalle("1", "x", almacen, http, dormir=lambda s: None, ahora=T0)
    assert r == ("tomate", "off:ean")
    http = FakeHttp({"product": {}}, {"products": [_prod("Tomate frito", "tomate, sal")]})
    r = buscar_ingredientes_off_detalle("2", "Tomate frito", almacen, http, dormir=lambda s: None, ahora=T0)
    assert r == ("tomate, sal", "off:nombre")
    http = FakeHttp({"products": []})
    r = buscar_ingredientes_off_detalle(None, "Nada", almacen, http, dormir=lambda s: None, ahora=T0)
    assert r == (None, None)
