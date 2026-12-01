import json
from pathlib import Path

import pytest

from comparador.modelo import Cantidad
from comparador.tiendas.base import TiendaFallida, VerificacionPendiente
from comparador.tiendas.condis import (
    ID_TIENDA_EMPATHY, Condis, extraer_articulos_json, extraer_ficha,
)

FIX = Path(__file__).parent.parent / "fixtures" / "condis"
FECHA = "2026-12-01T10:00:00"


def leer(nombre: str) -> str:
    return (FIX / nombre).read_text(encoding="utf-8")


def api(nombre: str = "api_busqueda_tomate.json") -> dict:
    return json.loads(leer(nombre))


def articulos_api(nombre: str = "api_busqueda_tomate.json"):
    return extraer_articulos_json(api(nombre), FECHA)


def por_id(arts, id_tienda):
    return next(a for a in arts if a.id_tienda == id_tienda)


def sintetico(**cambios) -> dict:
    base = {"id": "1", "description": "GALLETAS MARIA 500 G", "brand": "ARTIACH",
            "price": {"current": 2.0, "regular": 2.0}, "pum": "4,00€/Kilo",
            "on_sale": False, "on_promotion": False, "variable_weight": 0,
            "state": "ACTIVE", "family": "Galletas", "category": ["Galletas", "Dulces"],
            "url": "/galletas/p/1/es_ES"}
    base.update(cambios)
    return base


def uno(**cambios):
    return extraer_articulos_json({"catalog": {"content": [sintetico(**cambios)]}}, FECHA)[0]


# --- fixtures reales ---

def test_producto_normal():
    a = por_id(articulos_api("api_busqueda_hummus.json"), "122218")
    assert a.tienda == "condis" and a.marca == "CONDIS"
    assert a.precio == 1.35 and a.precio_unidad_base == 6.75
    assert a.contenido == Cantidad(200, "g") and not a.al_peso
    assert not a.en_oferta and a.texto_oferta is None
    assert a.precio_socio is None and a.ean is None and a.disponible
    assert a.fecha == FECHA
    assert a.url == ("https://compraonline.condis.es"
                     "/hummus-condis-receta-clásica-200-g/p/122218/es_ES")


def test_sin_marca_y_aprox_con_peso_es_envase():
    a = por_id(articulos_api(), "191204")  # «5 UNIDADES 1 KG APROX.»
    assert a.marca is None
    assert a.contenido == Cantidad(1000, "g") and not a.al_peso
    assert a.precio == 4.75 and a.precio_unidad_base == 4.75
    assert not a.en_oferta and a.texto_oferta is None  # «Novedad» no es oferta


def test_aprox_con_peso_mantiene_precio_del_envase():
    a = uno(description="TOMATE VERDE 4 UNIDADES 800G APROX.", variable_weight=1,
            price={"current": 2.36, "regular": 2.36}, pum="2,95€/Kg")
    assert a.contenido == Cantidad(800, "g") and not a.al_peso
    assert a.precio == 2.36 and a.precio_unidad_base == 2.95
    a = uno(description="PECHUGA DE POLLO 400 G APROX.", variable_weight=1,
            price={"current": 3.98, "regular": 3.98}, pum="9,95€/Kg")
    assert a.contenido == Cantidad(400, "g") and not a.al_peso and a.precio == 3.98


def test_sin_peso_en_el_nombre_es_al_peso_con_precio_por_kilo():
    a = uno(description="TOMATE RAMA", variable_weight=1,
            price={"current": 1.5, "regular": 1.5}, pum="4,75€/Kg")
    assert a.al_peso and a.contenido is None
    assert a.precio == 4.75 and a.precio_unidad_base == 4.75
    a = uno(description="TOMATE A GRANEL", price={"current": 1.5, "regular": 1.5},
            pum="3,00€/Kg")
    assert a.al_peso and a.precio == 3.0


def test_granel_con_peso_en_el_nombre_es_envase():
    a = uno(description="TOMATE PERA GRANEL 900 G APROX.", variable_weight=1,
            price={"current": 2.24, "regular": 2.24}, pum="2,49€/Kg")
    assert a.contenido == Cantidad(900, "g") and not a.al_peso and a.precio == 2.24


def test_al_peso_sin_pum_se_descarta():
    datos = {"catalog": {"content": [sintetico(description="TOMATE RAMA", variable_weight=1,
                                               pum=None), sintetico()]}}
    assert [a.id_tienda for a in extraer_articulos_json(datos, FECHA)] == ["1"]


def test_precio_no_positivo_se_descarta():
    datos = {"catalog": {"content": [sintetico(price={"current": 0, "regular": 1}),
                                     sintetico(id="2")]}}
    assert [a.id_tienda for a in extraer_articulos_json(datos, FECHA)] == ["2"]


def test_oferta_y_promocion_a_la_vez():
    # El precio es el rebajado (current); el texto es el de la promoción.
    a = uno(on_sale=True, on_promotion=True, promotion_text="Segunda Unidad 50%",
            price={"current": 1.5, "regular": 2.0, "discounted": 1.5})
    assert a.en_oferta and a.precio == 1.5
    assert a.texto_oferta == "Segunda Unidad 50%"


def test_oferta_antes_x_euros():
    a = por_id(articulos_api(), "191826")
    assert a.en_oferta and a.precio == 2.49
    assert a.texto_oferta == "Antes 2,95 €"
    assert a.precio_unidad_base == 4.98
    assert a.contenido == Cantidad(500, "g")


def test_promocion_segunda_unidad():
    a = por_id(articulos_api(), "524085")
    assert a.en_oferta and a.texto_oferta == "Segunda Unidad 50%"
    assert a.precio == 2.5  # la promoción se aplica después, en costes
    assert a.precio_unidad_base == 7.14


def test_promocion_con_espacios_normalizados():
    a = por_id(articulos_api(), "524739")
    assert a.en_oferta and a.texto_oferta == "2ªu 50%,prod.-valor"
    assert a.precio == 0.95


def test_multipack_en_el_nombre():
    a = por_id(articulos_api(), "524057")
    assert a.nombre == "TOMATE FRITO ORLANDO BRIK 3 UNIDADES X 212 G"
    assert a.contenido == Cantidad(636, "g")


def test_litros():
    a = por_id(articulos_api("api_busqueda_clara.json"), "260134")
    assert a.en_oferta and a.texto_oferta == "Antes 6,25 €"
    clara = next(a for a in articulos_api("api_busqueda_clara.json") if "CLARA" in a.nombre)
    assert clara.precio_unidad_base == 7.70


def test_sin_resultados_es_lista_vacia():
    assert extraer_articulos_json(api("api_busqueda_sin_resultados.json"), FECHA) == []


def test_primera_pagina_completa():
    arts = articulos_api()
    assert len(arts) == 24
    assert all(a.tienda == "condis" and a.precio > 0 for a in arts)


# --- reglas (sintéticos) ---

@pytest.mark.parametrize("pum,esperado", [
    ("4,98€/Kilo", 4.98), ("4,75€/Kg", 4.75), ("7,70€/Litro", 7.70),
    ("5,63€/Docena", 5.63), ("0,10€/Unidad", 0.10), ("1.234,50€/Kilo", 1234.5),
    ("raro", None), ("", None), (None, None)])
def test_pum(pum, esperado):
    assert uno(pum=pum).precio_unidad_base == esperado


def test_sin_pum():
    d = sintetico()
    del d["pum"]
    a = extraer_articulos_json({"catalog": {"content": [d]}}, FECHA)[0]
    assert a.precio_unidad_base is None


def test_novedad_no_es_oferta_pero_promocion_si():
    assert not uno(promotion_text="Novedad", is_novelty=True).en_oferta
    a = uno(on_promotion=True, promotion_text="Dto 1.00€ en la unidad")
    assert a.en_oferta and a.texto_oferta == "Dto 1.00€ en la unidad"


def test_no_disponible():
    assert not uno(state="INACTIVE").disponible


def test_categoria():
    assert uno().categoria == "Dulces > Galletas"


def test_item_malformado_se_descarta():
    sin_precio = sintetico(id="2", price={})
    roto = sintetico(id="3")
    del roto["url"]
    datos = {"catalog": {"content": [sin_precio, sintetico(), roto, "x"]}}
    assert [a.id_tienda for a in extraer_articulos_json(datos, FECHA)] == ["1"]


def test_falla_si_ningun_item_se_puede_mapear():
    with pytest.raises(TiendaFallida):
        extraer_articulos_json({"catalog": {"content": [sintetico(price={})]}}, FECHA)


def test_json_inesperado_falla():
    for datos in ({"otra": 1}, {"catalog": {}}, {"catalog": {"content": "x"}},
                  {"catalog": []}, [], None):
        with pytest.raises(TiendaFallida):
            extraer_articulos_json(datos, FECHA)


# --- ficha ---

def test_ficha_con_ingredientes():
    f = extraer_ficha(leer("ficha_tomate_triturado_condis.html"))
    assert f.ingredientes == "TOMATE, SAL Y ACIDULANTE: E330."
    assert f.ean is None and f.fuente == "condis.es"


def test_ficha_vacia_o_ver_en_embalaje_es_none():
    assert extraer_ficha(leer("ficha_hummus.html")).ingredientes is None
    assert extraer_ficha(leer("ficha_tomate_frito.html")).ingredientes is None


def test_ficha_sin_datos():
    with pytest.raises(VerificacionPendiente):
        extraer_ficha("<html><head><title>Access Denied</title></head></html>")
    with pytest.raises(TiendaFallida):
        extraer_ficha("<html><head><title>Comprar algo | Condisline</title></head></html>")


# --- clase Condis con página falsa ---

class Respuesta:
    def __init__(self, status):
        self.status = status


class PaginaFalsa:
    def __init__(self, fetch=None, html="", status=200,
                 titulo="Comprar Hummus | Condisline", con_banner=False):
        self.fetch, self.html, self.status = fetch, html, status
        self.titulo, self.con_banner = titulo, con_banner
        self.visitas, self.clics, self.evaluaciones = [], [], []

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


def condis_con(pagina) -> Condis:
    t = Condis()
    t.preparar(ContextoFalso(pagina))
    return t


def test_nombre_y_cesta_completa():
    assert Condis.nombre == "condis"
    assert not getattr(Condis, "solo_ofertas", False)
    assert ID_TIENDA_EMPATHY == "718"


def test_preparar_rechaza_cookiebot():
    p = PaginaFalsa(con_banner=True)
    condis_con(p)
    assert p.visitas == ["https://compraonline.condis.es/"]
    assert p.clics == ["#CybotCookiebotDialogBodyButtonDecline"]


@pytest.mark.parametrize("estado", [403, 429, 503])
def test_preparar_con_error_no_falla(estado):
    condis_con(PaginaFalsa(status=estado))


def test_buscar_por_api():
    p = PaginaFalsa(fetch={"status": 200, "texto": leer("api_busqueda_tomate.json")})
    arts = condis_con(p).buscar("judía verde")
    assert len(arts) == 24
    url = p.evaluaciones[0]
    assert url.startswith("https://api.empathy.co/search/v1/query/condis/search?")
    assert "query=jud%C3%ADa%20verde" in url
    assert "store=718" in url and "rows=24" in url and "start=0" in url


def test_buscar_sin_resultados():
    p = PaginaFalsa(fetch={"status": 200, "texto": leer("api_busqueda_sin_resultados.json")})
    assert condis_con(p).buscar("xyzqwe") == []


@pytest.mark.parametrize("fetch,error", [
    ({"status": 403, "texto": "denied"}, VerificacionPendiente),
    ({"status": 429, "texto": ""}, VerificacionPendiente),
    ({"status": 500, "texto": "error"}, TiendaFallida),
    ({"status": 404, "texto": ""}, TiendaFallida),
    ({"status": 200, "texto": "<html>no json</html>"}, TiendaFallida),
    ({"status": 200, "texto": '{"otra": 1}'}, TiendaFallida),
    ({"status": 400, "texto": "{}"}, TiendaFallida),
    (None, TiendaFallida),
])
def test_buscar_errores(fetch, error):
    with pytest.raises(error):
        condis_con(PaginaFalsa(fetch=fetch)).buscar("tomate")


def test_buscar_si_fetch_lanza_excepcion_es_fallo():
    with pytest.raises(TiendaFallida):
        condis_con(PaginaFalsa(fetch=RuntimeError("cors"))).buscar("tomate")


def test_ficha_carga_url_y_devuelve_ingredientes():
    p = PaginaFalsa(fetch={"status": 200, "texto": leer("ficha_tomate_triturado_condis.html")})
    t = condis_con(p)
    art = por_id(articulos_api(), "524057")
    f = t.ficha(art)
    assert p.evaluaciones[-1] == art.url
    assert f.ingredientes == "TOMATE, SAL Y ACIDULANTE: E330."


@pytest.mark.parametrize("estado,error", [
    (403, VerificacionPendiente), (429, VerificacionPendiente), (404, TiendaFallida)])
def test_ficha_estado(estado, error):
    p = PaginaFalsa(fetch={"status": estado, "texto": ""})
    with pytest.raises(error):
        condis_con(p).ficha(por_id(articulos_api(), "524057"))


def test_verificacion_resuelta_solo_inspecciona():
    p = PaginaFalsa(html="<title>Condisline, tu Supermercado Online</title>",
                    titulo="Condisline, tu Supermercado Online")
    t = condis_con(p)
    assert t.verificacion_resuelta()
    p.titulo = "Access Denied"
    assert not t.verificacion_resuelta()
    assert p.visitas == ["https://compraonline.condis.es/"]


def test_buscar_cae_a_request_si_fetch_falla_por_cors():
    class Peticion:
        def __init__(self):
            self.urls = []

        def get(self, url):
            self.urls.append(url)
            return type("R", (), {"status": 200,
                                  "text": lambda s: leer("api_busqueda_hummus.json")})()

    p = PaginaFalsa(fetch=RuntimeError("CORS"))
    p.request = Peticion()
    arts = condis_con(p).buscar("hummus")
    assert len(arts) == 6
    assert "query=hummus" in p.request.urls[0] and "store=718" in p.request.urls[0]


@pytest.mark.en_vivo
def test_en_vivo_buscar_tomate():
    from comparador.tiendas.base import abrir_navegador
    import tempfile
    with tempfile.TemporaryDirectory() as d, abrir_navegador(Path(d)) as ctx:
        t = Condis()
        t.preparar(ctx)
        assert len(t.buscar("tomate")) > 0


def test_ficha_codifica_el_porcentaje_de_la_url():
    """«100%integral» sin codificar da 400 en la web: el % va como %25."""
    import dataclasses
    p = PaginaFalsa(fetch={"status": 200, "texto": leer("ficha_tomate_triturado_condis.html")})
    art = dataclasses.replace(
        por_id(articulos_api(), "524057"),
        url="https://compraonline.condis.es/pan-molde-bimbo-natural-100%integral-460-g/p/211738/es_ES")
    condis_con(p).ficha(art)
    assert p.evaluaciones[-1] == (
        "https://compraonline.condis.es/pan-molde-bimbo-natural-100%25integral-460-g/p/211738/es_ES")


def test_ficha_no_codifica_dos_veces_los_escapes_validos():
    import dataclasses
    p = PaginaFalsa(fetch={"status": 200, "texto": leer("ficha_tomate_triturado_condis.html")})
    art = dataclasses.replace(por_id(articulos_api(), "524057"),
                              url="https://compraonline.condis.es/a%20b-100%integral/p/1/es_ES")
    condis_con(p).ficha(art)
    assert p.evaluaciones[-1] == "https://compraonline.condis.es/a%20b-100%25integral/p/1/es_ES"
