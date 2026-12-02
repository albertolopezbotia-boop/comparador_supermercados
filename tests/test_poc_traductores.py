"""Traductores de la PoC con respuestas SINTÉTICAS (inventadas con la forma documentada).

Ningún dato de estas respuestas es real: nombres, ids, EAN y precios son ficticios.
"""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from smart_shopping.integrations.contrato import RespuestaInvalida
from smart_shopping.integrations.dto import ProductoObservado, TipoPrecio
from smart_shopping.integrations.poc import reefapi, superfudis

AHORA = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)

# SINTÉTICO
MERCADONA = {
    "postal_code": "08830",
    "results": [
        {"id": "S-1", "name": "Producto sintético A", "ean": "00000000",
         "price": "1.25", "size": "1 l", "brand": "MarcaX"},
        {"id": "S-2", "display_name": "Producto sintético B", "price": 2.5,
         "original_price": 3.0, "ean": "no-es-ean"},
        {"name": "sin id", "price": 1},
        {"id": "S-4", "name": "sin precio"},
    ],
    "meta": {"credits": {"charged": 1}},
}
# SINTÉTICO
ALCAMPO_POR_DEFECTO = {
    "store_defaulted": True,
    "data": {"products": [{"sku": "A-9", "title": "Sintético alcampo", "price": {"amount": "4.10"}}]},
}
# SINTÉTICO
LIDL = {"items": [{"product_id": "L-1", "name": "Sintético lidl", "price": 0.99, "gtin": None}]}
# SINTÉTICO
SUPER = {"products": [
    {"id": "1", "name": "Sintético uno", "store": "mercadona", "price": 1.5},
    {"id": "2", "name": "Sintético dos", "price": 2.0},
]}


def test_mercadona_traduce_a_dto_validos_sin_inventar():
    r = reefapi.traducir(MERCADONA, tienda="mercadona", zona="08830", ahora=AHORA)
    assert len(r.productos) == 2 and r.descartados == 2
    a, b = r.productos
    assert isinstance(a, ProductoObservado)
    assert a.producto.ean == "00000000" and a.producto.marca == "MarcaX"
    assert a.observacion.precio == Decimal("1.25") and a.observacion.tipo_precio is TipoPrecio.LINEAL
    assert a.observacion.zona == "08830" and a.observacion.tienda == "mercadona"
    assert b.producto.ean is None and b.observacion.tipo_precio is TipoPrecio.OFERTA
    assert b.observacion.promocion is None
    assert r.zona_respetada is True
    assert r.creditos_cobrados == 1
    assert {"id", "name", "price"} <= r.campos
    assert r.con_ean == 1


def test_alcampo_por_defecto_no_afirma_zona():
    r = reefapi.traducir(ALCAMPO_POR_DEFECTO, tienda="alcampo", zona="08830", ahora=AHORA)
    assert len(r.productos) == 1
    assert r.productos[0].observacion.zona is None
    assert r.zona_respetada is False


def test_lidl_sin_zona_y_gtin_nulo():
    r = reefapi.traducir(LIDL, tienda="lidl", zona=None, ahora=AHORA)
    p = r.productos[0]
    assert p.producto.ean is None and p.observacion.zona is None
    assert r.zona_respetada is None


def test_forma_desconocida_es_respuesta_invalida():
    with pytest.raises(RespuestaInvalida):
        reefapi.traducir({"algo": "raro"}, tienda="lidl", zona=None, ahora=AHORA)


def test_meta_credits_entero_es_ambiguo_y_no_ajusta():
    r = reefapi.traducir({"results": [], "meta": {"credits": 950}},
                         tienda="lidl", zona=None, ahora=AHORA)
    assert r.creditos_cobrados is None and r.meta_credits_crudo == 950


def test_superfudis_usa_la_tienda_del_producto_y_descarta_sin_tienda():
    r = superfudis.traducir(SUPER, ahora=AHORA)
    assert [p.observacion.tienda for p in r.productos] == ["mercadona"]
    assert r.descartados == 1
