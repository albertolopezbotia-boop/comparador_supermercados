import copy
import json
from pathlib import Path

import pytest

from comparador.modelo import Cantidad
from comparador.tiendas.base import TiendaFallida, VerificacionPendiente
from comparador.tiendas.dia import (
    Dia, extraer_articulos, extraer_articulos_json, extraer_ficha,
)

FIX = Path(__file__).parent.parent / "fixtures" / "dia"
FECHA = "2026-12-01T10:00:00"


def leer(nombre: str) -> str:
    return (FIX / nombre).read_text(encoding="utf-8")


def pagina(items: list[dict]) -> str:
    estado = {"INITIAL_STATE": {"header": {"searchData": {"search_items": items}}}}
    return ('<html><head><title>Buscador Dia</title></head><body>'
            f'<script id="vike_pageContext" type="application/json">{json.dumps(estado)}'
            '</script></body></html>')


def item_sintetico(**precios) -> dict:
    base = {"currency": "EUR", "discount_percentage": 0, "is_club_price": False,
            "is_promo_price": False, "measure_unit": "KILO", "price": 2.0,
            "price_per_unit": 4.0, "strikethrough_price": 2.0}
    base.update(precios)
    return {"display_name": "Galletas 500 g", "brand": "Marca", "sku_id": "1",
            "object_id": "1", "url": "/galletas/p/1", "units_in_stock": 3,
            "l2_category_description": "Dulces", "prices": base}


# --- fixtures reales ---

def test_tomate_pera():
    arts = extraer_articulos(leer("busqueda_tomate.html"), FECHA)
    assert len(arts) == 30
    a = next(x for x in arts if x.nombre == "Tomate pera bandeja 500 g")
    assert a.tienda == "dia"
    assert a.id_tienda == "191011"
    assert a.precio == 1.5
    assert a.contenido == Cantidad(500, "g")
    assert not a.al_peso
    assert a.precio_unidad_base == 3
    assert a.marca is None
    assert a.disponible
    assert a.url == "https://www.dia.es/verduras/tomates-pimientos-y-pepinos/p/191011"
    assert a.categoria == "Tomates, pimientos y pepinos"
    assert a.ean is None
    assert a.fecha == FECHA
    assert not a.en_oferta and a.texto_oferta is None and a.precio_socio is None


def test_aprox_con_peso_y_precio_de_pieza_es_envase():
    item = {"display_name": "Pechuga de pollo 400 g aprox.", "sku_id": "1", "url": "/p/1",
            "brand": "", "units_in_stock": 5, "l2_category_description": "Pollo",
            "prices": {"price": 3.98, "price_per_unit": 9.95, "measure_unit": "KILO",
                       "discount_percentage": 0, "is_promo_price": False}}
    a = extraer_articulos_json({"search_items": [item]}, FECHA)[0]
    assert a.contenido == Cantidad(400, "g") and not a.al_peso
    assert a.precio == 3.98 and a.precio_unidad_base == 9.95


def test_granel_con_peso_en_el_nombre_es_envase():
    arts = extraer_articulos(leer("busqueda_tomate.html"), FECHA)
    por_nombre = {x.nombre: x for x in arts}
    a = por_nombre["Tomate pera granel 900 g aprox."]
    assert a.contenido == Cantidad(900, "g") and not a.al_peso
    assert a.precio == 2.24 and a.precio_unidad_base == 2.49
    a = por_nombre["Pimiento verde freír granel 500 g aprox."]
    assert a.contenido == Cantidad(500, "g") and not a.al_peso
    assert a.precio == 1.5 and a.precio_unidad_base == 2.99
    a = por_nombre["Tomate ensalada granel 1 Kg aprox."]
    assert a.contenido == Cantidad(1000, "g") and not a.al_peso
    assert a.precio == 2.89


def test_granel_sin_peso_es_al_peso_con_precio_por_kilo():
    item = {"display_name": "Tomate a granel", "sku_id": "2", "url": "/p/2",
            "brand": "", "units_in_stock": 5, "l2_category_description": "Tomates",
            "prices": {"price": 1.1, "price_per_unit": 2.89, "measure_unit": "KILO",
                       "discount_percentage": 0, "is_promo_price": False}}
    a = extraer_articulos_json({"search_items": [item]}, FECHA)[0]
    assert a.al_peso and a.contenido is None
    assert a.precio == 2.89 and a.precio_unidad_base == 2.89


def test_api_json_mapea_igual_que_html():
    # Las fixtures se tomaron en momentos distintos (orden distinto): se
    # compara el mapeo, no la lista.
    datos = json.loads(leer("api_busqueda_tomate.json"))
    api = extraer_articulos_json(datos, FECHA)
    assert len(api) == 30 and all(a.tienda == "dia" and a.precio > 0 for a in api)
    primero = datos["search_items"][0]
    assert api[0].id_tienda == primero["sku_id"]
    assert api[0].precio == primero["prices"]["price"]
    # mismo artículo en ambas vías -> mismo resultado
    html = pagina(datos["search_items"][:5])
    assert extraer_articulos(html, FECHA) == api[:5]


def test_sin_resultados_devuelve_lista_vacia():
    assert extraer_articulos(leer("busqueda_sin_resultados.html"), FECHA) == []


def test_marca_presente():
    arts = extraer_articulos(leer("busqueda_clara.html"), FECHA)
    assert len(arts) == 1 and arts[0].marca == "Ovonatur"
    assert arts[0].contenido == Cantidad(500, "ml")


def test_ficha_hummus_ingredientes():
    f = extraer_ficha(leer("ficha_hummus.html"))
    assert f.ingredientes and f.ingredientes.startswith("Garbanzo (68%)")
    assert "<" not in f.ingredientes and "&nbsp;" not in f.ingredientes
    assert f.ean is None
    assert f.fuente


def test_ficha_sin_ingredientes_es_none():
    html = ('<script id="vike_pageContext" type="application/json">'
            '{"INITIAL_STATE": {"product": {"sku_id": "1"}}}</script>')
    assert extraer_ficha(html).ingredientes is None


# --- ofertas y club (sintéticos) ---

def test_oferta_con_descuento():
    a = extraer_articulos(pagina([item_sintetico(
        is_promo_price=True, discount_percentage=20, price=1.6,
        strikethrough_price=2.0)]), FECHA)[0]
    assert a.en_oferta and a.texto_oferta == "-20%"
    assert a.precio == 1.6 and a.precio_socio is None


def test_precio_club():
    a = extraer_articulos(pagina([item_sintetico(
        is_club_price=True, price=1.5, strikethrough_price=2.0,
        discount_percentage=25)]), FECHA)[0]
    assert a.precio_socio == 1.5
    assert a.precio == 2.0


def test_precio_club_sin_tachado():
    a = extraer_articulos(pagina([item_sintetico(
        is_club_price=True, price=1.5, strikethrough_price=None)]), FECHA)[0]
    assert a.precio_socio == 1.5 and a.precio == 1.5


def test_sin_stock():
    it = item_sintetico()
    it["units_in_stock"] = 0
    assert not extraer_articulos(pagina([it]), FECHA)[0].disponible


# --- estructura inválida / verificación ---

def test_html_de_verificacion():
    html = "<html><head><title>Access Denied</title></head><body>Verifica</body></html>"
    with pytest.raises(VerificacionPendiente):
        extraer_articulos(html, FECHA)
    with pytest.raises(VerificacionPendiente):
        extraer_ficha(html)


def test_estructura_inesperada_falla_en_vez_de_vacio():
    html = ('<script id="vike_pageContext" type="application/json">'
            '{"INITIAL_STATE": {"header": {}}}</script>')
    with pytest.raises(TiendaFallida):
        extraer_articulos(html, FECHA)
    with pytest.raises(TiendaFallida):
        extraer_articulos_json({"otra": 1}, FECHA)


# --- clase Dia con página falsa ---

class Respuesta:
    def __init__(self, status):
        self.status = status


class PaginaFalsa:
    def __init__(self, fetch=None, html="", status=200, titulo="Buscador Dia",
                 con_banner=False):
        self.fetch = fetch  # {"status": int, "texto": str} o excepción
        self.html = html
        self.status = status
        self.titulo = titulo
        self.con_banner = con_banner
        self.visitas = []
        self.clics = []
        self.evaluaciones = []

    def goto(self, url, **kw):
        self.visitas.append(url)
        return Respuesta(self.status)

    def evaluate(self, js, arg=None):
        self.evaluaciones.append(arg)
        if isinstance(self.fetch, Exception):
            raise self.fetch
        return self.fetch

    def content(self):
        return self.html

    def title(self):
        return self.titulo

    def wait_for_selector(self, selector, **kw):
        if not self.con_banner:
            raise TimeoutError("sin banner")
        return self

    def click(self, selector, **kw):
        self.clics.append(selector)


class ContextoFalso:
    def __init__(self, pagina):
        self.pagina = pagina

    def new_page(self):
        return self.pagina


def dia_con(pagina) -> Dia:
    d = Dia()
    d.preparar(ContextoFalso(pagina))
    return d


def test_preparar_rechaza_cookies():
    p = PaginaFalsa(con_banner=True)
    dia_con(p)
    assert p.visitas == ["https://www.dia.es/"]
    assert p.clics == ["#onetrust-reject-all-handler"]


def test_preparar_sin_banner():
    p = PaginaFalsa()
    dia_con(p)
    assert p.clics == []


def test_preparar_403_no_falla():
    p = PaginaFalsa(status=403)
    dia_con(p)  # conserva la página; la primera búsqueda detecta el desafío
    assert p.visitas == ["https://www.dia.es/"]


def test_buscar_por_api():
    texto = leer("api_busqueda_tomate.json")
    p = PaginaFalsa(fetch={"status": 200, "texto": texto})
    d = dia_con(p)
    arts = d.buscar("tomate frito")
    assert len(arts) == 30
    assert p.visitas == ["https://www.dia.es/"]  # no cae a la página
    assert "q=tomate%20frito" in p.evaluaciones[0]
    assert "/api/v1/search-back/search/reduced" in p.evaluaciones[0]


def test_buscar_api_vacia_devuelve_lista_vacia():
    vacio = json.dumps({"search_items": [], "total_items": 0})
    d = dia_con(PaginaFalsa(fetch={"status": 200, "texto": vacio}))
    assert d.buscar("xyzqwe") == []


def test_buscar_cae_a_pagina_si_api_no_es_json():
    p = PaginaFalsa(fetch={"status": 200, "texto": "<html>no json</html>"},
                    html=leer("busqueda_tomate.html"))
    arts = dia_con(p).buscar("tomate")
    assert len(arts) == 30
    assert p.visitas[-1] == "https://www.dia.es/search?q=tomate"


def test_buscar_cae_a_pagina_si_fetch_lanza():
    p = PaginaFalsa(fetch=RuntimeError("red"), html=leer("busqueda_tomate.html"))
    assert len(dia_con(p).buscar("tomate")) == 30


def test_buscar_pagina_sin_resultados_es_vacio():
    p = PaginaFalsa(fetch=None, html=leer("busqueda_sin_resultados.html"))
    assert dia_con(p).buscar("xyzqwe") == []


def test_buscar_403_en_api_carga_la_pagina_real():
    p = PaginaFalsa(fetch={"status": 403, "texto": "denied"},
                    html="<title>Access Denied</title>", titulo="Access Denied")
    with pytest.raises(VerificacionPendiente):
        dia_con(p).buscar("tomate")
    assert p.visitas[-1] == "https://www.dia.es/search?q=tomate"


def test_buscar_503_es_fallo_no_verificacion():
    p = PaginaFalsa(fetch=None, html="<title>Error</title>")
    d = dia_con(p)
    p.status = 503
    with pytest.raises(TiendaFallida):
        d.buscar("tomate")


def test_buscar_200_sin_datos_y_titulo_normal_es_fallo():
    p = PaginaFalsa(fetch=None, html="<title>x</title>", titulo="Buscador Dia")
    with pytest.raises(TiendaFallida):
        dia_con(p).buscar("tomate")


def test_ficha_404_es_fallo():
    p = PaginaFalsa()
    d = dia_con(p)
    p.status = 404
    art = extraer_articulos(leer("busqueda_hummus.html"), FECHA)[0]
    with pytest.raises(TiendaFallida):
        d.ficha(art)


def test_termino_con_acentos_va_codificado():
    p = PaginaFalsa(fetch={"status": 200, "texto": '{"search_items": []}'})
    dia_con(p).buscar("judía verde")
    assert "q=jud%C3%ADa%20verde" in p.evaluaciones[0]


def test_ingredientes_etiquetas_en_linea_y_bloque():
    html = ('<script id="vike_pageContext" type="application/json">'
            + json.dumps({"INITIAL_STATE": {"product": {"ingredients": {
                "text": "<p>Harina (<strong>trigo</strong>)</p><p>Sal</p>"}}}})
            + '</script>')
    assert extraer_ficha(html).ingredientes == "Harina (trigo) Sal"


def test_ficha_con_estructura_no_dict_falla():
    html = ('<script id="vike_pageContext" type="application/json">'
            '{"INITIAL_STATE": {"product": {"ingredients": "texto"}}}</script>')
    with pytest.raises(TiendaFallida):
        extraer_ficha(html)


def test_buscar_pagina_sin_json_ni_estructura_es_verificacion():
    p = PaginaFalsa(fetch=None, html="<title>x</title>", titulo="x")
    with pytest.raises(VerificacionPendiente):
        dia_con(p).buscar("tomate")


def test_buscar_pagina_429_es_verificacion():
    p = PaginaFalsa(fetch=None, html=leer("busqueda_tomate.html"))
    d = dia_con(p)
    p.status = 429
    with pytest.raises(VerificacionPendiente):
        d.buscar("tomate")


def test_ficha_carga_url_y_parsea():
    p = PaginaFalsa(html=leer("ficha_hummus.html"))
    d = dia_con(p)
    art = extraer_articulos(leer("busqueda_hummus.html"), FECHA)[0]
    f = d.ficha(art)
    assert p.visitas[-1] == art.url
    assert f.ingredientes


def test_verificacion_resuelta_no_navega():
    p = PaginaFalsa(html="<title>x</title>", titulo="x")
    d = dia_con(p)
    visitas = len(p.visitas)
    assert d.verificacion_resuelta() is False
    p.html = leer("busqueda_tomate.html")
    assert d.verificacion_resuelta() is True
    assert len(p.visitas) == visitas


@pytest.mark.en_vivo
def test_dia_en_vivo_tomate(tmp_path):
    from comparador.tiendas.base import abrir_navegador
    with abrir_navegador(tmp_path / "perfil") as contexto:
        d = Dia()
        d.preparar(contexto)
        arts = d.buscar("tomate")
    assert len(arts) > 0
    assert any(a.precio > 0 for a in arts)


def test_aprox_sin_peso_ni_precio_por_kilo_se_descarta():
    def item(nombre, sku, **precios):
        return {"display_name": nombre, "sku_id": sku, "url": f"/p/{sku}", "brand": "",
                "units_in_stock": 5, "l2_category_description": "Frutas",
                "prices": {"discount_percentage": 0, "is_promo_price": False, **precios}}
    items = [item("Melón aprox.", "1", price=3.5),
             item("Tomate a granel", "2", price=1.1),
             item("Tomate a granel", "3", price=1.1, price_per_unit=2.89),
             item("Leche 1 l", "4", price=1.0, price_per_unit=1.0)]
    arts = extraer_articulos_json({"search_items": items}, FECHA)
    assert [a.id_tienda for a in arts] == ["3", "4"]
