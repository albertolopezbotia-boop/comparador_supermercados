"""Tipos nuevos del Hito 2: Product, PriceObservation y ProductMatch (validación y construcción)."""

import dataclasses
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from smart_shopping.domain.modelo import Cantidad
from smart_shopping.domain.productos import (
    DecisionEmparejamiento, NivelEmparejamiento, PriceObservation, Product, ProductMatch,
    ReferenciaProducto, TipoPrecio,
)

UTC = timezone.utc
AHORA = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def producto(**cambios):
    base = dict(id="dia:1", retailer="dia", id_externo="1", nombre="Tomate frito")
    base.update(cambios)
    return Product(**base)


def observacion(**cambios):
    base = dict(product_ref=ReferenciaProducto("dia", "1"), retailer="dia",
                precio=Decimal("0.89"), moneda="EUR", tipo_precio=TipoPrecio.LINEAL,
                observado_en=AHORA)
    base.update(cambios)
    return PriceObservation(**base)


# --- Product ---

def test_producto_minimo_y_valores_por_defecto():
    p = producto()
    assert (p.marca, p.formato, p.formato_texto, p.ean, p.url, p.categoria) == (None,) * 6
    assert p.al_peso is False
    assert p.ref == ReferenciaProducto("dia", "1")


def test_producto_completo():
    p = producto(marca="Hacendado", formato=Cantidad(400, "g"), formato_texto="400 g",
                 ean="8480000123456", url="https://x/1", categoria="Conservas")
    assert p.formato == Cantidad(400, "g") and p.ean == "8480000123456"


def test_producto_es_inmutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        producto().nombre = "otro"


@pytest.mark.parametrize("campo", ["id", "retailer", "id_externo", "nombre"])
@pytest.mark.parametrize("valor", ["", "   ", None, 3])
def test_producto_campos_obligatorios(campo, valor):
    with pytest.raises((ValueError, TypeError)):
        producto(**{campo: valor})


@pytest.mark.parametrize("campo", ["marca", "formato_texto", "url", "categoria", "ean"])
def test_producto_opcionales_no_pueden_ser_vacios(campo):
    with pytest.raises(ValueError):
        producto(**{campo: "  "})


@pytest.mark.parametrize("ean", ["8480000", "848000012345678", "abcdefgh", "84800 0012345"])
def test_producto_ean_invalido(ean):
    with pytest.raises(ValueError):
        producto(ean=ean)


@pytest.mark.parametrize("ean", ["12345678", "123456789012", "1234567890123", "12345678901234"])
def test_producto_ean_valido(ean):
    assert producto(ean=ean).ean == ean


def test_producto_formato_debe_ser_cantidad():
    with pytest.raises(TypeError):
        producto(formato="400 g")


def test_identidad_es_retailer_e_id_externo():
    assert producto().ref == producto(id="otro", nombre="Otro nombre").ref
    assert producto().ref != producto(retailer="lidl").ref


# --- PriceObservation ---

def test_observacion_minima():
    o = observacion()
    assert (o.zona, o.promocion, o.valido_hasta, o.proveedor, o.referencia_origen,
            o.disponible) == (None,) * 6


def test_observacion_inmutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        observacion().precio = Decimal("1")


@pytest.mark.parametrize("precio", [0.89, "0.89", 1, None])
def test_observacion_precio_debe_ser_decimal(precio):
    with pytest.raises(TypeError):
        observacion(precio=precio)


@pytest.mark.parametrize("precio", [Decimal("-0.01"), Decimal("NaN"), Decimal("Infinity"),
                                    Decimal("-Infinity")])
def test_observacion_precio_finito_y_no_negativo(precio):
    with pytest.raises(ValueError):
        observacion(precio=precio)


def test_observacion_precio_cero_valido():
    assert observacion(precio=Decimal("0")).precio == 0


@pytest.mark.parametrize("moneda", ["", "eur", "XXX", "EURO", None])
def test_observacion_moneda_iso(moneda):
    with pytest.raises((ValueError, TypeError)):
        observacion(moneda=moneda)


def test_observacion_tipo_precio_enum():
    with pytest.raises(TypeError):
        observacion(tipo_precio="lineal")
    assert {t.name for t in TipoPrecio} == {"LINEAL", "OFERTA", "SOCIO", "POR_UNIDAD_MEDIDA"}


def test_tipo_precio_es_el_mismo_que_usa_la_integracion():
    from smart_shopping.integrations.dto import TipoPrecio as TipoDto
    assert TipoDto is TipoPrecio


def test_observacion_exige_zona_horaria():
    with pytest.raises(ValueError):
        observacion(observado_en=datetime(2026, 12, 1, 10, 0))
    with pytest.raises(TypeError):
        observacion(observado_en="2026-12-01")


def test_observacion_valido_hasta_con_zona_y_no_anterior():
    assert observacion(valido_hasta=AHORA + timedelta(days=1)).valido_hasta
    with pytest.raises(ValueError):
        observacion(valido_hasta=datetime(2026, 12, 2))
    with pytest.raises(ValueError):
        observacion(valido_hasta=AHORA - timedelta(seconds=1))


def test_observacion_retailer_coherente_con_la_referencia():
    with pytest.raises(ValueError):
        observacion(retailer="lidl")


@pytest.mark.parametrize("campo", ["zona", "promocion", "proveedor", "referencia_origen"])
def test_observacion_opcionales_no_vacios(campo):
    with pytest.raises(ValueError):
        observacion(**{campo: ""})


def test_observacion_disponible_es_bool_o_none():
    assert observacion(disponible=False).disponible is False
    with pytest.raises(TypeError):
        observacion(disponible="si")


# --- ProductMatch ---

def match(**cambios):
    base = dict(producto_lista_id=3, product_ref=ReferenciaProducto("dia", "1"),
                puntuacion=87.5, motivo="cobertura 100 %")
    base.update(cambios)
    return ProductMatch(**base)


def test_match_minimo_con_nivel_y_decision_sin_clasificar():
    m = match()
    assert m.nivel is None and m.decision is None and m.revisado_manualmente is False


def test_match_completo_y_enums():
    m = match(nivel=NivelEmparejamiento.EXACTA, decision=DecisionEmparejamiento.ACEPTADA,
              revisado_manualmente=True)
    assert m.nivel.name == "EXACTA" and m.decision.name == "ACEPTADA"
    assert {n.name for n in NivelEmparejamiento} == {"EXACTA", "EQUIVALENTE", "ALTERNATIVA"}
    assert {d.name for d in DecisionEmparejamiento} == {"ACEPTADA", "REVISAR", "RECHAZADA"}


def test_match_inmutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        match().motivo = "x"


@pytest.mark.parametrize("p", [-1, 100.1, float("nan"), float("inf")])
def test_match_puntuacion_en_rango(p):
    with pytest.raises(ValueError):
        match(puntuacion=p)


def test_match_tipos():
    with pytest.raises(TypeError):
        match(nivel="exacta")
    with pytest.raises(TypeError):
        match(decision="aceptada")
    with pytest.raises(TypeError):
        match(product_ref=("dia", "1"))
    with pytest.raises(ValueError):
        match(motivo=" ")
