import html as _html
import json
from pathlib import Path

import pytest

from comparador.modelo import Cantidad
from comparador.tiendas.base import TiendaFallida, VerificacionPendiente
from comparador.tiendas.lidl import (
    Lidl, extraer_articulos, extraer_articulos_json, extraer_ficha,
)

FIX = Path(__file__).parent.parent / "fixtures" / "lidl"
FECHA = "2026-12-01T10:00:00"


def leer(nombre: str) -> str:
    return (FIX / nombre).read_text(encoding="utf-8")


def api(nombre: str = "api_busqueda_tomate.json") -> dict:
    return json.loads(leer(nombre))


def articulos_api(nombre: str = "api_busqueda_tomate.json"):
    return extraer_articulos_json(api(nombre), FECHA)


def por_nombre(arts, nombre):
    return next(a for a in arts if a.nombre == nombre)


def datos_de(nombre_producto: str) -> dict:
    return next(i["gridbox"]["data"] for i in api()["items"]
                if i["gridbox"]["data"]["title"] == nombre_producto)


def pagina(datos: list[dict], titulo="Resultados en Lidl.es para: tomate") -> str:
    casillas = "".join(
        '<div data-grid-data="%s"></div>' % _html.escape(json.dumps(d), quote=True)
        for d in datos)
    return f"<html><head><title>{titulo}</title></head><body>{casillas}</body></html>"


def sintetico(**cambios) -> dict:
    base = {"erpNumber": "1", "title": "Galletas", "fullTitle": "MARCA Galletas",
            "canonicalUrl": "/p/galletas/p1#x", "category": "Food", "store": True,
            "brand": {"name": "MARCA"}, "lidlPlus": [],
            "keyfacts": {"wonCategoryPrimary": "A/B/Dulces/Galletas"},
            "price": {"price": 2.0, "packaging": {"text": "500 g"}}}
    base.update(cambios)
    return base


def uno(**cambios):
    return extraer_articulos(pagina([sintetico(**cambios)]), FECHA)[0]


# --- fixtures reales ---

def test_tomate_ensalada_granel():
    # En la fixture price.price = 2.29 (con rebaja desde 2.39) y lidlPlus = [].
    a = por_nombre(articulos_api(), "Tomate ensalada granel")
    assert a.tienda == "lidl"
    assert a.id_tienda == "11151093"
    assert a.al_peso and a.contenido is None
    assert a.precio == 2.29
    assert a.precio_socio is None
    assert a.en_oferta and a.texto_oferta == "-4%"
    assert a.precio_unidad_base == 2.29  # €/kg
    assert a.marca is None
    assert a.formato == "A granel"
    assert a.disponible
    assert a.url == "https://www.lidl.es/p/tomate-ensalada-granel/p11151093"
    assert a.categoria == "Frutas y hortalizas > Verduras"
    assert a.ean is None
    assert a.fecha == FECHA


def test_envase_con_precio_unidad_base():
    a = por_nombre(articulos_api(), "Tomate cherry")
    assert a.contenido == Cantidad(500, "g") and not a.al_peso
    assert a.precio == 1.95
    assert a.precio_unidad_base == pytest.approx(3.9, abs=1e-4)
    assert a.marca == "RYNECZEK LIDLA"


def test_precio_normal_y_plus():
    a = por_nombre(articulos_api(), "Pizza de pollo")
    assert a.precio == 2.65 and a.precio_socio == 2.09
    assert a.nombre == "Pizza de pollo" and a.marca == "CHEF SELECT"
    assert a.contenido == Cantidad(430, "g")


def test_solo_precio_plus_usa_precio_tachado_como_normal():
    a = por_nombre(articulos_api(), "Salsa de tomate receta artesana")
    assert a.precio == 1.85 and a.precio_socio == 1.49
    assert not a.en_oferta and a.texto_oferta is None
    assert a.formato == "560 g" and a.contenido == Cantidad(560, "g")
    assert a.precio_unidad_base == pytest.approx(1.85 / 0.56, abs=1e-4)


def test_litros():
    a = por_nombre(articulos_api(), "Caldo de pollo")
    assert a.contenido == Cantidad(1000, "ml")
    assert a.precio_unidad_base == pytest.approx(a.precio)


def test_rango_de_peso_sin_contenido():
    a = por_nombre(articulos_api(), "Filetes de lubina")  # "Aprox. 190-360g"
    assert a.contenido is None and a.precio_unidad_base is None


def test_subida_de_precio_no_es_oferta():
    a = por_nombre(articulos_api(), "Patata para freír")
    assert not a.en_oferta and a.texto_oferta is None


def test_api_devuelve_todo_sin_filtrar():
    arts = articulos_api()
    assert len(arts) == 35
    assert any("Picadora" in a.nombre for a in arts)  # no alimentación: no se filtra
    assert all(a.tienda == "lidl" and a.precio > 0 for a in arts)


def test_busqueda_sin_sentido_no_esta_vacia():
    assert len(articulos_api("api_busqueda_sin_resultados.json")) == 34


def test_html_respaldo_mapea_igual_que_api():
    arts = extraer_articulos(leer("busqueda_tomate.html"), FECHA)
    assert len(arts) == 43
    api_arts = {a.id_tienda: a for a in articulos_api()}
    comunes = [a for a in arts if a.id_tienda in api_arts]
    assert len(comunes) >= 20
    assert all(a == api_arts[a.id_tienda] for a in comunes)


def test_html_y_json_comparten_mapeo_en_sintetico():
    d = sintetico()
    assert extraer_articulos(pagina([d]), FECHA) == extraer_articulos_json(
        {"items": [{"type": "product", "gridbox": {"data": d}}]}, FECHA)


def test_ficha_ean_de_jsonld():
    f = extraer_ficha(leer("ficha_salsa_tomate.html"))
    assert f.ean == "4335619025080"
    assert f.ingredientes is None and f.fuente == "lidl.es"
    assert extraer_ficha(leer("ficha_pizza_pollo.html")).ean == "4335619026421"


def test_ficha_ean_de_nuxt_si_no_hay_jsonld():
    texto = leer("ficha_pizza_pollo.html")
    inicio = texto.index('<script type="application/ld+json">')
    fin = texto.index("</script>", inicio) + len("</script>")
    f = extraer_ficha(texto[:inicio] + texto[fin:])
    assert f.ean == "4335619026421"


def test_ficha_sin_datos_es_verificacion_o_fallo():
    with pytest.raises(VerificacionPendiente):
        extraer_ficha("<html><head><title>Access Denied</title></head></html>")
    with pytest.raises(TiendaFallida):
        extraer_ficha("<html><head><title>Algo | Lidl</title></head></html>")


# --- reglas de precio y oferta (sintéticos) ---

def test_oferta_con_texto():
    precio = {"price": 1.5, "oldPrice": 2.0, "packaging": {"text": "1 kg"},
              "discount": {"showDiscount": True, "percentageDiscount": 25,
                           "discountText": "Bajada permanente"}}
    a = uno(price=precio)
    assert a.en_oferta and a.texto_oferta == "-25% Bajada permanente"
    assert a.precio == 1.5


def test_superprecio_sin_show_discount_no_es_oferta():
    precio = {"price": 1.5, "packaging": {"text": "1 kg"},
              "discount": {"showDiscount": False, "discountText": "SUPERPRECIO"}}
    a = uno(price=precio)
    assert not a.en_oferta and a.texto_oferta is None


def test_marca_sin_valor_y_registrada():
    assert uno(brand={"name": "-"}).marca is None
    assert uno(brand=None).marca is None
    assert uno(brand={"name": "SILVERCREST®"}).marca == "SILVERCREST"


def test_formato_pieza_y_multipack():
    a = uno(price={"price": 1.0, "packaging": {"text": "Ud"}})
    assert a.contenido is None and not a.al_peso and a.precio_unidad_base is None
    a = uno(price={"price": 3.0, "packaging": {"text": "3 x 78 g (3 x 43 g peso escurrido)"}})
    assert a.contenido == Cantidad(234, "g")
    assert a.precio_unidad_base == pytest.approx(3.0 / 0.234, abs=1e-4)
    a = uno(price={"price": 1.0, "packaging": {"text": "500 ml"}})
    assert a.precio_unidad_base == pytest.approx(2.0)


def test_disponible_salvo_que_los_datos_digan_lo_contrario():
    assert uno(store=True).disponible and uno(store=None).disponible
    assert not uno(store=False, online=False).disponible


def test_item_sin_precio_se_descarta_sin_fallar_la_busqueda():
    sin_precio = sintetico(erpNumber="2", price={"packaging": {"text": "1 kg"}})
    solo_plus = sintetico(erpNumber="3", price={"packaging": {"text": "1 kg"}},
                          lidlPlus=[{"price": {"price": 1.0}}])  # sin precio normal
    roto = sintetico(erpNumber="4")
    del roto["canonicalUrl"]
    arts = extraer_articulos(pagina([sin_precio, sintetico(), solo_plus, roto]), FECHA)
    assert [a.id_tienda for a in arts] == ["1"]


def test_falla_solo_si_ningun_item_se_puede_mapear():
    with pytest.raises(TiendaFallida):
        uno(price={"packaging": {"text": "1 kg"}})


# --- estructura inválida / verificación ---

def test_json_inesperado_falla_en_vez_de_vacio():
    for datos in ({"otra": 1}, {"items": "x"}, {"items": []}, [], None):
        with pytest.raises(TiendaFallida):
            extraer_articulos_json(datos, FECHA)


def test_item_sin_gridbox_falla_y_los_que_no_son_producto_se_ignoran():
    d = sintetico()
    ok = {"type": "product", "gridbox": {"data": d}}
    assert len(extraer_articulos_json({"items": [ok, {"type": "teaser"}]}, FECHA)) == 1
    with pytest.raises(TiendaFallida):
        extraer_articulos_json({"items": [{"type": "product"}]}, FECHA)
    with pytest.raises(TiendaFallida):
        extraer_articulos_json({"items": [{"type": "teaser"}]}, FECHA)


def test_html_de_verificacion():
    html = "<html><head><title>Access Denied</title></head><body>Verifica</body></html>"
    with pytest.raises(VerificacionPendiente):
        extraer_articulos(html, FECHA)


def test_html_de_resultados_sin_casillas_es_fallo():
    with pytest.raises(TiendaFallida):
        extraer_articulos(pagina([]), FECHA)


def test_casilla_ilegible_es_fallo():
    html = ('<html><head><title>Resultados en Lidl.es para: x</title></head>'
            '<div data-grid-data="no es json"></div></html>')
    with pytest.raises(TiendaFallida):
        extraer_articulos(html, FECHA)


# --- clase Lidl con página falsa ---

class Respuesta:
    def __init__(self, status):
        self.status = status


class PaginaFalsa:
    def __init__(self, fetch=None, html="", status=200,
                 titulo="Resultados en Lidl.es para: tomate", con_banner=False):
        self.fetch = fetch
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


def lidl_con(pagina) -> Lidl:
    t = Lidl()
    t.preparar(ContextoFalso(pagina))
    return t


def test_solo_ofertas_y_nombre():
    assert Lidl.nombre == "lidl"
    assert Lidl.solo_ofertas is True


def test_preparar_rechaza_cookies():
    p = PaginaFalsa(con_banner=True)
    lidl_con(p)
    assert p.visitas == ["https://www.lidl.es/"]
    assert p.clics == ["#onetrust-reject-all-handler"]


def test_preparar_sin_banner():
    p = PaginaFalsa()
    lidl_con(p)
    assert p.clics == []


@pytest.mark.parametrize("estado", [403, 429, 503])
def test_preparar_con_error_no_falla(estado):
    p = PaginaFalsa(status=estado)
    lidl_con(p)
    assert p.visitas == ["https://www.lidl.es/"]


def test_buscar_por_api():
    p = PaginaFalsa(fetch={"status": 200, "texto": leer("api_busqueda_tomate.json")})
    arts = lidl_con(p).buscar("judía verde")
    assert len(arts) == 35
    assert p.visitas == ["https://www.lidl.es/"]
    assert "q=jud%C3%ADa%20verde" in p.evaluaciones[0]
    assert p.evaluaciones[0].startswith("/q/api/search?")
    assert "assortment=ES" in p.evaluaciones[0]


@pytest.mark.parametrize("fetch", [
    {"status": 200, "texto": "<html>no json</html>"},
    {"status": 200, "texto": '{"items": []}'},
    {"status": 500, "texto": "error"},
    {"status": 403, "texto": "denied"},
    RuntimeError("red"),
    None,
])
def test_buscar_cae_a_pagina_si_la_api_no_sirve(fetch):
    p = PaginaFalsa(fetch=fetch, html=leer("busqueda_tomate.html"))
    arts = lidl_con(p).buscar("tomate")
    assert len(arts) == 43
    assert p.visitas[-1] == "https://www.lidl.es/q/search?q=tomate"


def test_buscar_403_en_api_y_pagina_es_verificacion():
    p = PaginaFalsa(fetch={"status": 403, "texto": "denied"},
                    html="<title>Access Denied</title>", titulo="Access Denied")
    with pytest.raises(VerificacionPendiente):
        lidl_con(p).buscar("tomate")


@pytest.mark.parametrize("estado,error", [
    (403, VerificacionPendiente), (429, VerificacionPendiente),
    (404, TiendaFallida), (500, TiendaFallida), (503, TiendaFallida)])
def test_buscar_estado_de_la_pagina(estado, error):
    p = PaginaFalsa(fetch=None, html=leer("busqueda_tomate.html"))
    t = lidl_con(p)
    p.status = estado
    with pytest.raises(error):
        t.buscar("tomate")


def test_buscar_200_sin_casillas_y_titulo_normal_es_fallo():
    p = PaginaFalsa(html=pagina([]))
    with pytest.raises(TiendaFallida):
        lidl_con(p).buscar("tomate")


def test_buscar_pagina_sin_datos_y_titulo_raro_es_verificacion():
    p = PaginaFalsa(html="<title>x</title>", titulo="x")
    with pytest.raises(VerificacionPendiente):
        lidl_con(p).buscar("tomate")


def test_ficha_carga_url_y_devuelve_ean():
    p = PaginaFalsa(html=leer("ficha_salsa_tomate.html"),
                    titulo="BARESA Salsa de tomate receta artesana | Lidl")
    t = lidl_con(p)
    art = por_nombre(articulos_api(), "Salsa de tomate receta artesana")
    f = t.ficha(art)
    assert p.visitas[-1] == art.url
    assert f.ean == "4335619025080" and f.ingredientes is None


def test_ficha_404_es_fallo():
    p = PaginaFalsa()
    t = lidl_con(p)
    p.status = 404
    with pytest.raises(TiendaFallida):
        t.ficha(articulos_api()[0])


def test_verificacion_resuelta_no_navega():
    p = PaginaFalsa(html="<title>x</title>", titulo="x")
    t = lidl_con(p)
    visitas = len(p.visitas)
    assert t.verificacion_resuelta() is False
    p.html = leer("busqueda_tomate.html")
    assert t.verificacion_resuelta() is True
    assert len(p.visitas) == visitas


@pytest.mark.en_vivo
def test_lidl_en_vivo_tomate(tmp_path):
    from comparador.tiendas.base import abrir_navegador
    with abrir_navegador(tmp_path / "perfil") as contexto:
        t = Lidl()
        t.preparar(contexto)
        arts = t.buscar("tomate")
    assert len(arts) > 0
    assert any(a.precio > 0 for a in arts)
