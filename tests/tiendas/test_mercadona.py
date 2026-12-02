import copy
import json
from pathlib import Path

import pytest

from comparador.modelo import Cantidad
from comparador.tiendas.base import JS_FETCH, TiendaFallida, VerificacionPendiente
from comparador.tiendas.mercadona import (
    ALMACEN, API_BUSQUEDA, CP, Mercadona, extraer_articulos_json, extraer_ficha,
)

FIX = Path(__file__).parent.parent / "fixtures" / "mercadona"
FECHA = "2026-12-02T10:00:00"


def api(nombre: str = "tomate") -> dict:
    return json.loads((FIX / f"api_busqueda_{nombre}.json").read_text(encoding="utf-8"))


def articulos(nombre: str = "tomate"):
    return extraer_articulos_json(api(nombre), FECHA)


def por_id(arts, id_tienda):
    return next(a for a in arts if a.id_tienda == id_tienda)


def hit(id_, **instr):
    """Hit sintético mínimo; `instr` pisa price_instructions."""
    pi = {"unit_price": "2.00", "unit_size": 0.5, "size_format": "kg", "reference_price": "4.000",
          "reference_format": "kg", "is_pack": False, "pack_size": None, "total_units": None,
          "approx_size": False, "previous_unit_price": None}
    pi.update(instr)
    return {"id": id_, "ean": "1234567890123", "brand": "Marca", "display_name": "Cosa  buena",
            "packaging": None, "is_bulk": False, "published": True, "unavailable_from": None,
            "share_url": f"https://tienda.mercadona.es/product/{id_}/x",
            "categories": [], "price_instructions": pi, "nutrition_information": {}}


def uno(**instr):
    return extraer_articulos_json({"hits": [hit("1", **instr)]}, FECHA)[0]


# --- fixtures reales ---

def test_tomate_envase_normal():
    a = por_id(articulos(), "69990")
    assert a.tienda == "mercadona" and a.nombre == "Tomates cherry" and a.marca is None
    assert a.precio == 2.20 and a.precio_unidad_base == 4.4
    assert a.contenido == Cantidad(500, "g") and not a.al_peso
    assert a.ean == "8412276727222" and a.disponible and a.fecha == FECHA
    assert a.url == "https://tienda.mercadona.es/product/69990/tomates-cherry-bandeja"
    assert a.categoria == "Fruta y verdura > Verdura > Tomate"
    assert not a.en_oferta and a.texto_oferta is None and a.precio_socio is None


def test_marca_y_marca_vacia():
    arts = articulos()
    assert por_id(arts, "16044").marca == "Hacendado"
    assert por_id(arts, "69975").marca is None  # brand ""


def test_pieza_suelta_aproximada_es_envase_al_precio_de_la_pieza():
    a = por_id(articulos(), "69937")  # tomate ensalada, pieza de ~240 g a 0,60 €
    assert a.precio == 0.60 and a.contenido == Cantidad(240, "g") and not a.al_peso
    assert a.precio_unidad_base == 2.5


def test_bandeja_de_peso_variable_aproximado():
    a = por_id(articulos(), "69967")
    assert a.precio == 2.95 and a.contenido == Cantidad(720, "g") and not a.al_peso


def test_pack_usa_el_contenido_total():
    a = por_id(articulos(), "17132")  # pack-3 de 400 g
    assert a.precio == 1.35 and a.contenido == Cantidad(1200, "g")
    assert "3 x 400 g" in a.formato


def test_litros_y_precio_anterior():
    a = por_id(articulos("clara"), "31312")
    assert a.contenido == Cantidad(1000, "ml") and a.precio_unidad_base == 2.75
    assert a.en_oferta and a.texto_oferta == "Antes 2,85 €"
    sin = por_id(articulos("clara"), "31309")
    assert not sin.en_oferta and sin.texto_oferta is None
    assert sin.contenido == Cantidad(300, "ml")


def test_sin_resultados():
    assert articulos("sin_resultados") == []


def test_hummus_ficha_desde_el_hit():
    h = por_id(articulos("hummus"), "80858")
    assert h.ean == "8432089108018" and h.precio == 1.05 and h.contenido == Cantidad(240, "g")
    ficha = extraer_ficha(next(x for x in api("hummus")["hits"] if x["id"] == "80858"))
    assert ficha.fuente == "mercadona.es" and ficha.ean == "8432089108018"
    assert ficha.ingredientes.startswith("Garbanzos cocidos 59%")
    assert "<" not in ficha.ingredientes and "pasta de sésamo" in ficha.ingredientes


def test_ficha_fresco_sin_ingredientes():
    fresco = next(x for x in api()["hits"] if x["id"] == "69990")
    assert extraer_ficha(fresco).ingredientes is None


# --- casos sintéticos ---

def test_al_peso_sin_aproximado_usa_el_precio_por_kilo():
    h = hit("2", unit_price="9.99", reference_price="2.700", approx_size=False)
    h["is_bulk"] = True
    a = extraer_articulos_json({"hits": [h]}, FECHA)[0]
    assert a.al_peso and a.precio == 2.7 and a.contenido is None and a.precio_unidad_base == 2.7


def test_aproximado_sin_peso_es_al_peso():
    h = hit("3", approx_size=True, unit_size=None, unit_price="1.50", reference_price="3.000")
    h["is_bulk"] = True
    a = extraer_articulos_json({"hits": [h]}, FECHA)[0]
    assert a.al_peso and a.precio == 3.0 and a.contenido is None


def test_al_peso_sin_precio_por_kilo_se_descarta():
    h = hit("4", approx_size=False, reference_price=None)
    h["is_bulk"] = True
    h2 = hit("5")
    arts = extraer_articulos_json({"hits": [h, h2]}, FECHA)
    assert [a.id_tienda for a in arts] == ["5"]


@pytest.mark.parametrize("formato", ["dz", "dc"])
def test_docena_se_pasa_a_euros_por_unidad(formato):
    a = uno(unit_size=12.0, size_format="ud", unit_price="3.05", reference_price="3.050",
            reference_format=formato)
    assert a.contenido == Cantidad(12, "ud") and a.precio_unidad_base == pytest.approx(3.05 / 12)


def test_litro_mayuscula_y_unidades():
    a = uno(unit_size=1.0, size_format="l", reference_format="L")
    assert a.contenido == Cantidad(1000, "ml") and a.precio_unidad_base == 4.0
    assert uno(unit_size=6.0, size_format="ud").contenido == Cantidad(6, "ud")


def test_precio_anterior_con_espacios_y_menor_no_es_oferta():
    a = uno(unit_price="4.00", previous_unit_price="        4.10")
    assert a.en_oferta and a.texto_oferta == "Antes 4,10 €"
    b = uno(unit_price="4.00", previous_unit_price="  3.50")
    assert not b.en_oferta and b.texto_oferta is None


def test_nombre_normalizado_y_no_disponible():
    h = hit("6")
    h["published"] = False
    assert extraer_articulos_json({"hits": [h]}, FECHA)[0].nombre == "Cosa buena"
    assert not extraer_articulos_json({"hits": [h]}, FECHA)[0].disponible
    h2 = hit("7")
    h2["unavailable_from"] = "2026-12-01"
    assert not extraer_articulos_json({"hits": [h2]}, FECHA)[0].disponible


def test_item_mal_formado_se_salta():
    malo = copy.deepcopy(hit("8"))
    del malo["price_instructions"]["unit_price"]
    arts = extraer_articulos_json({"hits": [malo, hit("9"), "basura"]}, FECHA)
    assert [a.id_tienda for a in arts] == ["9"]


def test_todos_mal_formados_es_fallo():
    malo = hit("8")
    del malo["price_instructions"]
    with pytest.raises(TiendaFallida):
        extraer_articulos_json({"hits": [malo]}, FECHA)


@pytest.mark.parametrize("datos", [{}, {"hits": None}, [], "html"])
def test_respuesta_inesperada(datos):
    with pytest.raises(TiendaFallida):
        extraer_articulos_json(datos, FECHA)


# --- clase Mercadona con fakes ---

class Respuesta:
    def __init__(self, status=200, datos=None):
        self.status = status
        self.datos = datos if datos is not None else {"hits": []}

    def json(self):
        return self.datos


class SolicitanteFalso:
    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.llamadas = []

    def post(self, url, **kw):
        self.llamadas.append((url, kw))
        return self.respuesta


class PaginaFalsa:
    def __init__(self, presentes=(), texto="Mercadona", fetch=None):
        self.presentes = set(presentes)
        self.texto, self.fetch = texto, fetch
        self.visitas, self.clics, self.rellenos, self.evaluaciones = [], [], [], []

    def goto(self, url, **kw):
        self.visitas.append(url)

    def wait_for_selector(self, selector, **kw):
        if selector not in self.presentes:
            raise TimeoutError("no está")

    def click(self, selector, **kw):
        self.clics.append(selector)

    def fill(self, selector, valor, **kw):
        self.rellenos.append((selector, valor))

    def inner_text(self, selector, **kw):
        return self.texto

    def title(self):
        return "Mercadona. Supermercado online"

    def evaluate(self, js, arg=None):
        self.evaluaciones.append((js, arg))
        return self.fetch


class ContextoFalso:
    def __init__(self, pagina, respuesta=None):
        self.pagina = pagina
        self.request = SolicitanteFalso(respuesta or Respuesta())

    def new_page(self):
        return self.pagina


def mercadona_con(pagina, respuesta=None):
    contexto = ContextoFalso(pagina, respuesta)
    t = Mercadona()
    t.preparar(contexto)
    return t, contexto


def test_atributos_de_la_tienda():
    assert Mercadona.nombre == "mercadona"
    assert Mercadona.con_coche is True and not Mercadona.solo_ofertas
    assert ALMACEN == "bcn1" and CP == "08830"


def test_preparar_rechaza_cookies_y_fija_el_codigo_postal():
    cp = 'role=textbox[name="Código postal"]'
    seguir = 'role=button[name="Continuar"]'
    rechazar = 'role=button[name="Rechazar"]'
    p = PaginaFalsa(presentes={rechazar, cp})
    mercadona_con(p)
    assert p.visitas == ["https://tienda.mercadona.es/"]
    assert p.clics[0] == rechazar
    assert p.rellenos == [(cp, "08830")] and p.clics[-1] == seguir


def test_preparar_sin_banner_ni_dialogo_no_falla():
    p = PaginaFalsa()
    mercadona_con(p)
    assert p.clics == [] and p.rellenos == []


def test_buscar_hace_post_con_almacen():
    t, ctx = mercadona_con(PaginaFalsa(), Respuesta(datos=api()))
    arts = t.buscar("tomate")
    assert len(arts) == 24 and arts[0].tienda == "mercadona"
    (url, kw), = ctx.request.llamadas
    assert url == API_BUSQUEDA == "https://tornillos.mercadona.es/search"
    assert kw["data"] == {"query": "tomate", "wh": "bcn1", "lang": "es"}


def test_buscar_sin_resultados():
    t, _ = mercadona_con(PaginaFalsa(), Respuesta(datos=api("sin_resultados")))
    assert t.buscar("xyzqwe") == []


def test_403_sin_desafio_es_tienda_fallida():
    t, _ = mercadona_con(PaginaFalsa(texto="Mercadona. Compra online"), Respuesta(403))
    with pytest.raises(TiendaFallida, match="mercadona"):
        t.buscar("tomate")


def test_403_con_desafio_es_verificacion_pendiente():
    t, _ = mercadona_con(PaginaFalsa(texto="Verifica que eres humano"), Respuesta(403))
    with pytest.raises(VerificacionPendiente):
        t.buscar("tomate")
    assert not t.verificacion_resuelta()


@pytest.mark.parametrize("texto", [
    "Mercadona. Verifica tu código postal y elige el día de entrega. Verificado.",
    "Compra online. Verifica que tu pedido es correcto.",
])
def test_texto_normal_con_verifica_no_es_desafio(texto):
    t, _ = mercadona_con(PaginaFalsa(texto=texto), Respuesta(403))
    assert t.verificacion_resuelta()
    with pytest.raises(TiendaFallida):
        t.buscar("tomate")


@pytest.mark.parametrize("texto", [
    "Uso indebido del servicio. Parece que se está haciendo un uso indebido",
    "Confirma que no eres un robot", "Just a moment...", "Access Denied",
])
def test_marcadores_especificos_son_desafio(texto):
    t, _ = mercadona_con(PaginaFalsa(texto=texto), Respuesta(403))
    assert not t.verificacion_resuelta()


def test_titulo_de_desafio_es_desafio():
    p = PaginaFalsa(texto="")
    p.title = lambda: "Attention Required! | Cloudflare"
    t, _ = mercadona_con(p)
    assert not t.verificacion_resuelta()


def test_verificacion_resuelta_sin_desafio():
    t, _ = mercadona_con(PaginaFalsa())
    assert t.verificacion_resuelta()


def test_ficha_sale_del_hit_sin_mas_peticiones():
    p = PaginaFalsa()
    t, ctx = mercadona_con(p, Respuesta(datos=api("hummus")))
    arts = t.buscar("hummus")
    ficha = t.ficha(por_id(arts, "80858"))
    assert ficha.ean == "8432089108018" and "Garbanzos" in ficha.ingredientes
    assert len(ctx.request.llamadas) == 1 and p.evaluaciones == []


def test_ficha_sin_hit_usa_la_api_de_producto():
    ficha_json = (FIX / "ficha_hummus.json").read_text(encoding="utf-8")
    p = PaginaFalsa(fetch={"status": 200, "texto": ficha_json})
    t, ctx = mercadona_con(p)
    a = por_id(extraer_articulos_json(api("hummus"), FECHA), "80858")
    ficha = t.ficha(a)
    assert "Garbanzos" in ficha.ingredientes and ctx.request.llamadas == []
    assert p.evaluaciones == [
        (JS_FETCH, "https://tienda.mercadona.es/api/products/80858/?lang=es&wh=bcn1")]


def test_ficha_sin_hit_y_api_caida_es_fallo():
    t, _ = mercadona_con(PaginaFalsa(fetch={"status": 404, "texto": ""}))
    a = por_id(extraer_articulos_json(api("hummus"), FECHA), "80858")
    with pytest.raises(TiendaFallida):
        t.ficha(a)
