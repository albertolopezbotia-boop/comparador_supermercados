"""Proveedor falso alimentado por la lista de referencia: carga y simulaciones."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from smart_shopping.domain.modelo import Cantidad
from smart_shopping.integrations.contrato import (
    CacheProveedor, Capacidad, ContadorConsultas, GroceryProvider, LimiteExcedido,
    NoDisponible, NoSoportado, PoliticaConsulta, TiempoAgotado,
)
from smart_shopping.integrations.dto import TipoPrecio
from smart_shopping.integrations.falso import ProveedorReferencia, cargar_referencia

RAIZ = Path(__file__).resolve().parent.parent
MINIMA = (Path(__file__).parent / "fixtures" / "proveedor" / "referencia_minima.csv").read_text(
    encoding="utf-8")


def _proveedor(**opciones):
    return ProveedorReferencia(cargar_referencia(MINIMA), **opciones)


def test_el_cargador_recibe_texto_y_descarta_las_filas_no_encontradas():
    filas = cargar_referencia(MINIMA)
    assert len(filas) == 9
    assert {f.tienda for f in filas} == {"dia", "condis", "lidl", "mercadona"}
    assert all(f.id_tienda and f.precio_envase > 0 for f in filas)


def test_el_cargador_rechaza_un_csv_sin_columnas_esperadas():
    with pytest.raises(ValueError):
        cargar_referencia("a,b\n1,2\n")


def test_es_un_groceryprovider_con_capacidades_declaradas():
    p = _proveedor()
    assert isinstance(p, GroceryProvider)
    assert p.id_proveedor == "referencia"
    assert p.capacidades == {Capacidad.BUSQUEDA, Capacidad.DETALLE, Capacidad.PRECIO_POR_ZONA}


def test_busca_sin_acentos_ni_mayusculas_y_filtra_por_tienda():
    p = _proveedor()
    res = p.buscar_productos("PLATANO", zona="08830", limite=10)
    assert [r.producto.nombre for r in res] == ["Plátano ecológico"]
    res = p.buscar_productos("tomate cherry", zona="08830", tienda="condis", limite=10)
    assert [r.observacion.tienda for r in res] == ["condis"]


def test_traduce_a_dto_sin_inventar():
    r = _proveedor().buscar_productos("tomate cherry", zona="08830", tienda="lidl", limite=5)[0]
    assert (r.producto.id_externo, r.producto.ean, r.producto.marca) == ("11151088", None, None)
    assert r.producto.cantidad == Cantidad(500, "g")
    o = r.observacion
    assert (o.precio, o.moneda, o.tipo_precio, o.promocion) == (
        Decimal("1.95"), "EUR", TipoPrecio.OFERTA, None)
    assert o.zona == "08830"
    assert o.observado_en == datetime(2026, 12, 2, tzinfo=timezone.utc)
    assert o.origen.proveedor == "referencia" and "lista_referencia" in o.origen.referencia


def test_producto_a_granel_se_marca_al_peso():
    r = _proveedor().buscar_productos("platano", zona="08830", limite=1)[0]
    assert r.producto.al_peso is True and r.producto.cantidad is None


def test_zona_sin_datos_devuelve_lista_vacia():
    assert _proveedor().buscar_productos("tomate", zona="08001", limite=5) == []


def test_obtener_producto_y_no_encontrado():
    p = _proveedor()
    r = p.obtener_producto("69117", zona="08830")
    assert r.producto.nombre == "Rabanitos"
    with pytest.raises(NoDisponible):
        p.obtener_producto("no-existe", zona="08830")


def test_contador_de_consultas_lanza_limite_excedido():
    p = _proveedor(politica=PoliticaConsulta(contador=ContadorConsultas(2)))
    p.buscar_productos("tomate", zona="08830", limite=5)
    p.obtener_producto("69117", zona="08830")
    with pytest.raises(LimiteExcedido):
        p.buscar_productos("tomate", zona="08830", limite=5)


def test_latencia_simulada_mayor_que_el_timeout_lanza_tiempo_agotado_sin_dormir():
    p = _proveedor(politica=PoliticaConsulta(timeout_s=1.0), latencia_s=5.0)
    with pytest.raises(TiempoAgotado):
        p.buscar_productos("tomate", zona="08830", limite=5)
    _proveedor(politica=PoliticaConsulta(timeout_s=10.0), latencia_s=5.0).buscar_productos(
        "tomate", zona="08830", limite=5)


def test_fallo_configurado_se_lanza_y_cuenta_como_consulta():
    politica = PoliticaConsulta(contador=ContadorConsultas(5))
    p = _proveedor(politica=politica, fallo=NoDisponible("caído"))
    with pytest.raises(NoDisponible):
        p.buscar_productos("tomate", zona="08830", limite=5)
    assert politica.contador.consumido == 1


def test_capacidades_restringidas_dan_no_soportado():
    p = _proveedor(capacidades=frozenset({Capacidad.BUSQUEDA}))
    with pytest.raises(NoSoportado):
        p.obtener_producto("69117", zona="08830")
    p = _proveedor(capacidades=frozenset({Capacidad.DETALLE}))
    with pytest.raises(NoSoportado):
        p.buscar_productos("tomate", zona="08830", limite=5)


def test_la_cache_evita_consumir_consultas():
    politica = PoliticaConsulta(contador=ContadorConsultas(10))
    p = _proveedor(politica=politica, cache=CacheProveedor(ttl=timedelta(hours=12)))
    a = p.buscar_productos("tomate", zona="08830", limite=5)
    b = p.buscar_productos("Tomate ", zona="08830", limite=5)
    assert a == b and politica.contador.consumido == 1


@pytest.mark.prototipo
def test_carga_la_lista_de_referencia_real():
    texto = (RAIZ / "docs" / "poc" / "lista_referencia.csv").read_text(encoding="utf-8")
    filas = cargar_referencia(texto)
    assert len(filas) == 73  # filas con encontrado = si de las 92
    p = ProveedorReferencia(filas)
    assert p.buscar_productos("huevos", zona="08830", tienda="dia", limite=3)
