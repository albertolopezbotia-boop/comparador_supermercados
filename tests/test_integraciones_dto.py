"""DTO de proveedor: invariantes de ProductoProveedor y ObservacionPrecio."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from smart_shopping.domain.modelo import Cantidad
from smart_shopping.integrations.dto import (
    ObservacionPrecio, Origen, ProductoProveedor, TipoPrecio,
)

AHORA = datetime(2026, 12, 2, 10, 30, tzinfo=timezone.utc)


def _obs(**cambios):
    datos = dict(id_proveedor="p", id_externo="1", tienda="dia", zona="08830",
                 precio=Decimal("1.49"), moneda="EUR", tipo_precio=TipoPrecio.LINEAL,
                 promocion=None, observado_en=AHORA, origen=Origen("p", "req-1"))
    datos.update(cambios)
    return ObservacionPrecio(**datos)


def test_producto_minimo_deja_los_opcionales_a_none():
    p = ProductoProveedor(id_proveedor="p", id_externo="1", nombre="Leche")
    assert (p.ean, p.marca, p.formato, p.cantidad) == (None, None, None, None)
    assert p.atributos == {}


def test_producto_interpreta_el_formato_con_el_dominio():
    p = ProductoProveedor("p", "1", "Leche", formato="6 x 1 l")
    assert p.cantidad == Cantidad(6000, "ml")
    assert p.al_peso is False


def test_producto_con_formato_a_granel_marca_al_peso():
    p = ProductoProveedor("p", "1", "Manzana", formato="A granel")
    assert p.cantidad is None and p.al_peso is True


def test_producto_respeta_la_cantidad_explicita():
    p = ProductoProveedor("p", "1", "X", formato="500 g", cantidad=Cantidad(1, "ud"))
    assert p.cantidad == Cantidad(1, "ud")


def test_formato_ininterpretable_deja_cantidad_none_sin_inventar():
    assert ProductoProveedor("p", "1", "X", formato="una bolsa").cantidad is None


@pytest.mark.parametrize("campo", ["id_proveedor", "id_externo", "nombre"])
def test_producto_exige_textos_no_vacios(campo):
    datos = dict(id_proveedor="p", id_externo="1", nombre="Leche")
    datos[campo] = " "
    with pytest.raises(ValueError):
        ProductoProveedor(**datos)


@pytest.mark.parametrize("ean", ["", "123", "abcdefghijklmn"])
def test_producto_rechaza_ean_mal_formado(ean):
    with pytest.raises(ValueError):
        ProductoProveedor("p", "1", "X", ean=ean)


def test_producto_acepta_gtin_8_12_13_y_14():
    for ean in ("12345670", "123456789012", "8410000000017", "01234567890128"):
        assert ProductoProveedor("p", "1", "X", ean=ean).ean == ean


def test_observacion_valida():
    o = _obs()
    assert o.precio == Decimal("1.49") and o.moneda == "EUR"


def test_precio_cero_es_valido_y_negativo_no():
    assert _obs(precio=Decimal("0")).precio == 0
    with pytest.raises(ValueError):
        _obs(precio=Decimal("-0.01"))


def test_precio_debe_ser_decimal_finito():
    for malo in (1.5, "1.5", Decimal("NaN"), Decimal("Infinity")):
        with pytest.raises((TypeError, ValueError)):
            _obs(precio=malo)


@pytest.mark.parametrize("moneda", ["", "eur", "EU", "EURO", "XYZ"])
def test_moneda_debe_ser_iso_4217(moneda):
    with pytest.raises(ValueError):
        _obs(moneda=moneda)


def test_observado_en_exige_zona_horaria():
    with pytest.raises(ValueError):
        _obs(observado_en=datetime(2026, 12, 2, 10, 30))


def test_tipo_precio_debe_ser_el_enum():
    with pytest.raises(TypeError):
        _obs(tipo_precio="lineal")
    assert {t.value for t in TipoPrecio} >= {"lineal", "oferta", "socio", "por_unidad_medida"}


def test_zona_y_origen_son_opcionales_pero_no_vacios():
    o = _obs(zona=None, origen=None)
    assert o.zona is None and o.origen is None
    with pytest.raises(ValueError):
        _obs(zona="")


def test_los_dto_son_inmutables():
    with pytest.raises(Exception):
        _obs().precio = Decimal("2")
