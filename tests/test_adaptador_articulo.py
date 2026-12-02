"""Adaptador reversible Articulo <-> (Product, PriceObservation, ProductMatch).

Prueba de ida y vuelta con los artículos reales de los fixtures (núcleo y una muestra de cada
tienda), precisión float <-> Decimal, equivalencia de costes y supuestos de migración (D8).
"""

import dataclasses
import json
import random
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

from comparador.tiendas import condis as t_condis, dia as t_dia, lidl as t_lidl, mercadona as t_mercadona
from smart_shopping.domain.adaptador_articulo import (
    MONEDA_MIGRACION, ZONA_MIGRACION, a_articulo, a_candidato, a_producto_y_observacion,
    madrid_a_aware, madrid_ue,
)
from smart_shopping.domain.costes import coste_semana, redondear
from smart_shopping.domain.modelo import Articulo, Cantidad
from smart_shopping.domain.productos import (
    DecisionEmparejamiento, ReferenciaProducto, TipoPrecio,
)

FIX = Path(__file__).parent / "fixtures"
FECHA = "2026-12-01T10:00:00"


def _de_json(nombre):
    return json.loads((FIX / nombre).read_text(encoding="utf-8"))


def _nucleo():
    return [Articulo(**{**d, "contenido": Cantidad(**d["contenido"]) if d["contenido"] else None})
            for d in _de_json("nucleo/articulos.json")]


def _tiendas():
    arts = []
    arts += t_dia.extraer_articulos_json(_de_json("dia/api_busqueda_tomate.json"), FECHA)
    arts += t_lidl.extraer_articulos_json(_de_json("lidl/api_busqueda_tomate.json"), FECHA)
    arts += t_lidl.extraer_articulos_json(_de_json("lidl/api_busqueda_hummus.json"), FECHA)
    arts += t_condis.extraer_articulos_json(_de_json("condis/api_busqueda_tomate.json"), FECHA)
    arts += t_mercadona.extraer_articulos_json(_de_json("mercadona/api_busqueda_tomate.json"), FECHA)
    arts += t_mercadona.extraer_articulos_json(_de_json("mercadona/api_busqueda_hummus.json"), FECHA)
    return arts


TODOS = _nucleo() + _tiendas()


def art(**cambios):
    base = dict(tienda="dia", id_tienda="1", nombre="Tomate frito", marca=None, formato="400 g",
                contenido=Cantidad(400, "g"), al_peso=False, precio=0.89, precio_unidad_base=None,
                en_oferta=False, texto_oferta=None, precio_socio=None, disponible=True,
                url="", categoria=None, ean=None, fecha="2026-12-01")
    base.update(cambios)
    return Articulo(**base)


def test_los_fixtures_cubren_los_casos_relevantes():
    assert len(TODOS) > 40
    assert {a.tienda for a in TODOS} >= {"dia", "lidl", "condis", "mercadona"}
    assert any(a.al_peso for a in TODOS) and any(a.en_oferta for a in TODOS)
    assert any(a.precio_socio is not None for a in TODOS)
    assert any(a.precio_unidad_base is not None for a in TODOS)
    assert any(a.contenido is None for a in TODOS)
    assert any(a.ean for a in TODOS) and any(a.marca for a in TODOS)


# --- ida y vuelta ---

@pytest.mark.parametrize("a", TODOS, ids=lambda a: f"{a.tienda}-{a.id_tienda}"[:60])
def test_ida_y_vuelta_exacta_en_todos_los_fixtures(a):
    d = a_producto_y_observacion(a)
    assert a_articulo(d.producto, d.observaciones, fecha_original=d.fecha_original) == a
    assert d.a_articulo() == a


def test_ida_y_vuelta_no_pierde_ningun_campo():
    """Cada campo de Articulo se reconstruye: se cambia uno a uno y debe llegar igual."""
    base = art()
    variantes = dict(
        marca="Hacendado", categoria="Conservas", ean="8480000123456", url="https://x/1",
        precio_unidad_base=2.225, precio_socio=0.79, texto_oferta="2x1", disponible=False,
        nombre="Otro", formato="2 x 200 g", contenido=Cantidad(200, "g"), id_tienda="abc-9",
        tienda="lidl", fecha="2026-12-01T10:00:00+01:00",
    )
    for campo, valor in variantes.items():
        a = dataclasses.replace(base, **{campo: valor})
        assert a_producto_y_observacion(a).a_articulo() == a, campo


def test_oferta_con_texto_y_sin_texto():
    for texto in ("2ª unidad al 50%", None):
        a = art(en_oferta=True, texto_oferta=texto, precio=0.79)
        d = a_producto_y_observacion(a)
        assert d.observaciones[0].tipo_precio is TipoPrecio.OFERTA
        assert d.observaciones[0].promocion == texto
        assert d.a_articulo() == a


def test_texto_de_oferta_sin_en_oferta_se_conserva():
    a = art(en_oferta=False, texto_oferta="Pack ahorro")
    d = a_producto_y_observacion(a)
    assert d.observaciones[0].tipo_precio is TipoPrecio.LINEAL
    assert d.a_articulo() == a


def test_precio_socio_es_segunda_observacion_socio():
    a = art(precio_socio=0.79)
    d = a_producto_y_observacion(a)
    assert [o.tipo_precio for o in d.observaciones] == [TipoPrecio.LINEAL, TipoPrecio.SOCIO]
    assert d.observaciones[1].precio == Decimal("0.79")
    assert d.observaciones[1].observado_en == d.observaciones[0].observado_en
    assert d.a_articulo() == a


def test_sin_precio_socio_no_hay_observacion_socio():
    assert len(a_producto_y_observacion(art()).observaciones) == 1


def test_al_peso_usa_precio_por_unidad_de_medida():
    a = art(al_peso=True, contenido=None, formato="", precio=2.99)
    d = a_producto_y_observacion(a)
    assert d.producto.al_peso is True and d.producto.formato is None
    assert d.observaciones[0].tipo_precio is TipoPrecio.POR_UNIDAD_MEDIDA
    assert d.observaciones[0].precio == Decimal("2.99")
    assert d.a_articulo() == a


def test_al_peso_con_oferta_y_con_precio_unidad_base_y_socio():
    a = art(al_peso=True, contenido=None, formato="", precio=2.99, en_oferta=True,
            texto_oferta="-20%", precio_unidad_base=3.5, precio_socio=2.5)
    d = a_producto_y_observacion(a)
    assert len(d.observaciones) == 3
    assert d.a_articulo() == a


def test_precio_unidad_base_es_observacion_por_unidad_de_medida():
    a = art(precio_unidad_base=2.225)
    d = a_producto_y_observacion(a)
    assert [o.tipo_precio for o in d.observaciones] == [
        TipoPrecio.LINEAL, TipoPrecio.POR_UNIDAD_MEDIDA]
    assert d.observaciones[1].precio == Decimal("2.225")
    assert d.a_articulo() == a


def test_identidad_y_referencias():
    d = a_producto_y_observacion(art(tienda="lidl", id_tienda="X-1", url="https://x/1"))
    assert d.producto.ref == ReferenciaProducto("lidl", "X-1")
    assert d.producto.id == "lidl:X-1"
    for o in d.observaciones:
        assert o.product_ref == d.producto.ref and o.retailer == "lidl"
        assert o.proveedor == "prototipo:lidl"
        assert o.referencia_origen == "https://x/1"
        assert o.zona is None  # el CP es global: no se inventa
        assert o.disponible is True


def test_campos_ausentes_se_tratan_explicitamente():
    d = a_producto_y_observacion(art(url="", formato="", contenido=None, marca=None))
    assert d.producto.url is None and d.producto.formato_texto is None
    assert d.observaciones[0].referencia_origen is None
    a = d.a_articulo()
    assert a.url == "" and a.formato == "" and a.contenido is None and a.marca is None


@pytest.mark.parametrize("campo", ["marca", "categoria", "ean", "texto_oferta"])
def test_cadena_vacia_en_opcionales_se_normaliza_a_none(campo):
    d = a_producto_y_observacion(art(**{campo: ""}))
    assert getattr(d.a_articulo(), campo) is None  # normalización documentada


def test_ean_invalido_falla_de_forma_explicita():
    with pytest.raises(ValueError):
        a_producto_y_observacion(art(ean="123"))


def test_vuelta_sin_disponible_falla_de_forma_explicita():
    d = a_producto_y_observacion(art())
    o = dataclasses.replace(d.observaciones[0], disponible=None)
    with pytest.raises(ValueError):
        a_articulo(d.producto, (o,))


def test_vuelta_rechaza_observaciones_que_no_encajan():
    d = a_producto_y_observacion(art(precio_socio=0.7))
    with pytest.raises(ValueError):
        a_articulo(d.producto, ())
    with pytest.raises(ValueError):  # dos observaciones SOCIO: no se descarta ninguna en silencio
        a_articulo(d.producto, d.observaciones + (d.observaciones[1],))
    otra = dataclasses.replace(d.observaciones[0], product_ref=ReferenciaProducto("dia", "9"))
    with pytest.raises(ValueError):
        a_articulo(d.producto, (otra,))


def test_vuelta_sin_fecha_original_usa_isoformat_de_la_observacion():
    d = a_producto_y_observacion(art(fecha="2026-12-01T10:00:00"))
    assert a_articulo(d.producto, d.observaciones).fecha == "2026-12-01T10:00:00+01:00"


def test_fecha_original_incoherente_con_la_observacion_falla():
    d = a_producto_y_observacion(art())
    with pytest.raises(ValueError):
        a_articulo(d.producto, d.observaciones, fecha_original="2025-01-01")


# --- ProductMatch opcional ---

def test_sin_puntuacion_no_hay_match():
    assert a_producto_y_observacion(art()).match is None


@pytest.mark.parametrize("revisar,decision", [(False, DecisionEmparejamiento.ACEPTADA),
                                              (True, DecisionEmparejamiento.REVISAR)])
def test_match_opcional_y_vuelta_a_candidato(revisar, decision):
    a = art()
    d = a_producto_y_observacion(a, producto_lista_id=7, puntuacion=83.5, revisar=revisar)
    assert d.match.producto_lista_id == 7 and d.match.puntuacion == 83.5
    assert d.match.decision is decision and d.match.nivel is None
    assert d.match.revisado_manualmente is False
    assert d.match.product_ref == d.producto.ref
    assert a_candidato(d) == (a, 83.5, revisar)


def test_match_exige_los_tres_datos_juntos():
    with pytest.raises(ValueError):
        a_producto_y_observacion(art(), producto_lista_id=7, puntuacion=80.0)
    with pytest.raises(ValueError):
        a_candidato(a_producto_y_observacion(art()))


def test_candidatos_reales_de_la_heuristica_dan_ida_y_vuelta():
    import csv
    import yaml
    from smart_shopping.domain.emparejar import candidatos, construir_reglas
    from smart_shopping.domain.modelo import ProductoLista
    reglas = construir_reglas(yaml.safe_load(
        (FIX / "nucleo/reglas/sinonimos.yaml").read_text(encoding="utf-8")))
    productos = [ProductoLista(d["id"], d["producto"], Cantidad(*d["cantidad"]), d["seccion"],
                               None, True, "") for d in _de_json("nucleo/lista.json")]
    n = 0
    for p in productos:
        for a, punt, rev in candidatos(reglas, p, _nucleo()):
            d = a_producto_y_observacion(a, producto_lista_id=p.id, puntuacion=punt, revisar=rev)
            assert a_candidato(d) == (a, punt, rev)
            n += 1
    assert n > 10


# --- precio float <-> Decimal ---

def test_float_a_decimal_usa_el_valor_que_muestra_el_prototipo():
    d = a_producto_y_observacion(art(precio=0.1 + 0.2))
    assert d.observaciones[0].precio == Decimal("0.30000000000000004")  # sin redondeo oculto
    assert a_producto_y_observacion(art(precio=1.45)).observaciones[0].precio == Decimal("1.45")
    assert a_producto_y_observacion(art(precio=3)).observaciones[0].precio == Decimal("3")


def test_precio_float_ida_y_vuelta_exacta_en_miles_de_valores():
    rng = random.Random(20261202)
    valores = [rng.randint(0, 20000) / 100 for _ in range(3000)]       # céntimos
    valores += [rng.randint(0, 2000000) / 10000 for _ in range(3000)]  # 4 decimales (€/kg)
    valores += [rng.uniform(0, 500) for _ in range(3000)]              # floats arbitrarios
    valores += [0.0, 0.01, 0.005, 1e-9, 12345.67891]
    for v in valores:
        a = art(precio=v, precio_unidad_base=v, precio_socio=v)
        b = a_producto_y_observacion(a).a_articulo()
        assert (b.precio, b.precio_unidad_base, b.precio_socio) == (v, v, v)


@pytest.mark.parametrize("malo", [-0.01, float("nan"), float("inf")])
def test_precio_no_representable_falla(malo):
    with pytest.raises(ValueError):
        a_producto_y_observacion(art(precio=malo))


def test_redondeo_decimal_equivale_al_del_prototipo():
    """`redondear` (float) y Decimal HALF_UP dan los mismos céntimos para n * precio."""
    rng = random.Random(7)
    casos = 0
    for _ in range(5000):
        v = rng.randint(1, 3000000) / rng.choice([100, 1000, 10000])
        n = rng.randint(1, 12)
        d = a_producto_y_observacion(art(precio=v)).observaciones[0].precio
        esperado = (d * n).quantize(Decimal("0.01"), ROUND_HALF_UP)
        assert redondear(n * v) == float(esperado), (v, n)
        casos += 1
    assert casos == 5000


@pytest.mark.parametrize("precio,n,esperado", [(0.835, 1, 0.84), (3.585, 1, 3.59), (1.005, 1, 1.01),
                                               (0.285, 3, 0.86), (2.675, 1, 2.68)])
def test_redondeo_medio_centimo_sube(precio, n, esperado):
    d = a_producto_y_observacion(art(precio=precio)).observaciones[0].precio
    assert (d * n).quantize(Decimal("0.01"), ROUND_HALF_UP) == Decimal(str(esperado))
    assert redondear(n * precio) == esperado


# --- equivalencia de costes ---

NECESARIOS = [Cantidad(500, "g"), Cantidad(1500, "g"), Cantidad(250, "ml"), Cantidad(2000, "ml"),
              Cantidad(1, "ud"), Cantidad(3, "ud"), Cantidad(0, "g")]


@pytest.mark.parametrize("a", TODOS, ids=lambda a: f"{a.tienda}-{a.id_tienda}"[:60])
def test_coste_semana_identico_con_articulo_reconstruido(a):
    b = a_producto_y_observacion(a).a_articulo()
    for n in NECESARIOS:
        for unidad_lista in ("", "bote", "ud"):
            for vida in (1, 2, 8):
                assert (coste_semana(n, b, vida, {}, unidad_lista)
                        == coste_semana(n, a, vida, {}, unidad_lista))


def test_coste_con_precio_pasado_por_decimal_es_identico():
    """El importe calculado desde Decimal(precio) coincide con el del float original."""
    for a in TODOS:
        d = a_producto_y_observacion(a)
        b = dataclasses.replace(a, precio=float(d.observaciones[0].precio))
        assert coste_semana(Cantidad(1000, "g"), b, 2, {}) == coste_semana(Cantidad(1000, "g"), a, 2, {})


# --- supuestos de migración (D8) ---

def test_fecha_sin_zona_se_interpreta_en_madrid_y_se_documenta():
    d = a_producto_y_observacion(art(fecha="2026-12-01T10:00:00"))
    o = d.observaciones[0]
    assert o.observado_en == datetime(2026, 12, 1, 10, 0, tzinfo=timezone(timedelta(hours=1)))
    assert "zona_horaria_asumida" in d.supuestos
    assert ZONA_MIGRACION == "Europe/Madrid"


def test_horario_de_verano_en_madrid():
    d = a_producto_y_observacion(art(fecha="2026-07-15T10:00:00.123456"))
    assert d.observaciones[0].observado_en.utcoffset() == timedelta(hours=2)
    assert d.a_articulo().fecha == "2026-07-15T10:00:00.123456"


def test_fecha_con_zona_no_se_modifica():
    for texto, horas in (("2026-12-01T10:00:00+05:00", 5), ("2026-12-01T10:00:00Z", 0)):
        d = a_producto_y_observacion(art(fecha=texto))
        assert d.observaciones[0].observado_en.utcoffset() == timedelta(hours=horas)
        assert d.observaciones[0].observado_en.hour == 10
        assert "zona_horaria_asumida" not in d.supuestos
        assert d.a_articulo().fecha == texto


def test_fecha_solo_dia_se_marca_como_sin_hora():
    d = a_producto_y_observacion(art(fecha="2026-12-01"))
    assert "fecha_sin_hora" in d.supuestos and "zona_horaria_asumida" in d.supuestos
    assert d.observaciones[0].observado_en.isoformat() == "2026-12-01T00:00:00+01:00"
    assert d.a_articulo().fecha == "2026-12-01"


@pytest.mark.parametrize("texto", ["", "ayer", "01/12/2026", "2026-13-01", "2026-12-01 25:00"])
def test_fecha_ilegible_falla_sin_inventar(texto):
    with pytest.raises(ValueError):
        a_producto_y_observacion(art(fecha=texto))


@pytest.mark.parametrize("texto", ["2026-03-29T02:30:00", "2026-10-25T02:30:00"])
def test_fecha_ambigua_o_inexistente_por_cambio_de_hora_falla(texto):
    with pytest.raises(ValueError):
        a_producto_y_observacion(art(fecha=texto))


def test_moneda_eur_asumida_y_documentada():
    d = a_producto_y_observacion(art(precio_socio=0.5, precio_unidad_base=1.0))
    assert MONEDA_MIGRACION == "EUR"
    assert {o.moneda for o in d.observaciones} == {"EUR"}
    assert "moneda_eur_asumida" in d.supuestos


# --- zona horaria Europe/Madrid (reglas UE, sin depender de tzdata) ---

@pytest.mark.parametrize("naive,horas", [
    (datetime(2026, 1, 15, 12), 1), (datetime(2026, 3, 29, 1, 59), 1),
    (datetime(2026, 3, 29, 3, 0), 2), (datetime(2026, 7, 1, 12), 2),
    (datetime(2026, 10, 25, 1, 59), 2), (datetime(2026, 10, 25, 3, 0), 1),
    (datetime(2027, 3, 28, 3, 0), 2), (datetime(2027, 10, 31, 3, 0), 1),
])
def test_madrid_offsets_en_las_transiciones(naive, horas):
    assert madrid_a_aware(naive).utcoffset() == timedelta(hours=horas)


def test_madrid_conversion_desde_utc_en_las_transiciones():
    utc = timezone.utc
    m = madrid_ue()
    assert datetime(2026, 3, 29, 0, 59, tzinfo=utc).astimezone(m).hour == 1
    assert datetime(2026, 3, 29, 1, 0, tzinfo=utc).astimezone(m).hour == 3
    a = datetime(2026, 10, 25, 0, 30, tzinfo=utc).astimezone(m)
    b = datetime(2026, 10, 25, 1, 30, tzinfo=utc).astimezone(m)
    assert (a.hour, a.utcoffset()) == (2, timedelta(hours=2))
    assert (b.hour, b.utcoffset()) == (2, timedelta(hours=1)) and b.fold == 1


def test_madrid_rechaza_anios_anteriores_a_las_reglas_ue():
    with pytest.raises(ValueError):
        madrid_a_aware(datetime(1990, 7, 1))


# --- la vuelta es estricta: no descarta datos en silencio ---

def _desc(**cambios):
    return a_producto_y_observacion(art(precio_socio=0.8, precio_unidad_base=2.2, **cambios))


def _con(d, i, **cambios):
    obs = list(d.observaciones)
    obs[i] = dataclasses.replace(obs[i], **cambios)
    return d.producto, obs


@pytest.mark.parametrize("i", [0, 1, 2])
def test_vuelta_rechaza_moneda_distinta_de_eur(i):
    d = _desc()
    with pytest.raises(ValueError, match="moneda"):
        a_articulo(*_con(d, i, moneda="USD"))


@pytest.mark.parametrize("campo,valor", [
    ("zona", "08830"), ("valido_hasta", datetime(2027, 1, 1, tzinfo=timezone.utc)),
    ("proveedor", "otro"), ("referencia_origen", "http://x")])
@pytest.mark.parametrize("i", [0, 1, 2])
def test_vuelta_rechaza_datos_no_representables(i, campo, valor):
    d = _desc()
    with pytest.raises(ValueError, match=campo):
        a_articulo(*_con(d, i, **{campo: valor}))


@pytest.mark.parametrize("i", [1, 2])
def test_vuelta_rechaza_promocion_en_socio_o_base(i):
    d = _desc()
    with pytest.raises(ValueError, match="promocion"):
        a_articulo(*_con(d, i, promocion="2x1"))


@pytest.mark.parametrize("campo,valor", [
    ("observado_en", datetime(2020, 1, 1, tzinfo=timezone.utc)), ("disponible", False)])
@pytest.mark.parametrize("i", [1, 2])
def test_vuelta_rechaza_socio_o_base_incoherente(i, campo, valor):
    d = _desc()
    with pytest.raises(ValueError, match=campo):
        a_articulo(*_con(d, i, **{campo: valor}))


def test_vuelta_usd_con_zona_y_valido_hasta_no_devuelve_articulo():
    d = _desc()
    with pytest.raises(ValueError):
        a_articulo(*_con(d, 0, moneda="USD", zona="08830",
                         valido_hasta=datetime(2027, 1, 1, tzinfo=timezone.utc)))
