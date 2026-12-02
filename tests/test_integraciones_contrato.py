"""Contrato GroceryProvider: errores, contador de consultas, política y caché."""

from datetime import datetime, timedelta, timezone

import pytest

from smart_shopping.integrations.contrato import (
    CacheProveedor, Capacidad, ContadorConsultas, ErrorProveedor, GroceryProvider,
    LimiteExcedido, NoDisponible, NoSoportado, PoliticaConsulta, RespuestaInvalida,
    TiempoAgotado, clave_cache,
)


@pytest.mark.parametrize("subclase", [NoDisponible, LimiteExcedido, TiempoAgotado,
                                      NoSoportado, RespuestaInvalida])
def test_los_errores_cuelgan_de_error_proveedor(subclase):
    assert issubclass(subclase, ErrorProveedor)


def test_capacidades_declaradas():
    assert {c.name for c in Capacidad} >= {"BUSQUEDA", "DETALLE", "EAN", "PRECIO_POR_ZONA",
                                           "PROMOCIONES", "HISTORICO"}


def test_contador_lanza_al_superar_el_limite_operativo():
    c = ContadorConsultas(limite=2)
    c.reservar()
    c.reservar()
    assert (c.consumido, c.restante) == (2, 0)
    with pytest.raises(LimiteExcedido):
        c.reservar()
    assert c.consumido == 2  # la reserva rechazada no consume


def test_contador_admite_costes_mayores_que_uno():
    c = ContadorConsultas(limite=5)
    c.reservar(3)
    with pytest.raises(LimiteExcedido):
        c.reservar(3)
    c.reservar(2)
    assert c.restante == 0


def test_contador_sin_limite_nunca_lanza():
    c = ContadorConsultas(limite=None)
    for _ in range(100):
        c.reservar()
    assert c.restante is None


def test_contador_rechaza_valores_invalidos():
    with pytest.raises(ValueError):
        ContadorConsultas(limite=-1)
    with pytest.raises(ValueError):
        ContadorConsultas(limite=1).reservar(0)


def test_politica_valida_el_timeout():
    assert PoliticaConsulta(timeout_s=2.5).timeout_s == 2.5
    for malo in (0, -1):
        with pytest.raises(ValueError):
            PoliticaConsulta(timeout_s=malo)


def test_clave_de_cache_por_proveedor_consulta_zona_y_tienda():
    base = clave_cache("p", "Leche ", "08830", "dia")
    assert base == clave_cache("p", "leche", "08830", "dia")
    assert len({base, clave_cache("q", "leche", "08830", "dia"),
                clave_cache("p", "arroz", "08830", "dia"),
                clave_cache("p", "leche", "08001", "dia"),
                clave_cache("p", "leche", "08830", None)}) == 5


def test_cache_respeta_el_ttl():
    ahora = [datetime(2026, 12, 2, 10, tzinfo=timezone.utc)]
    cache = CacheProveedor(ttl=timedelta(hours=12), reloj=lambda: ahora[0])
    llamadas = []

    def consulta():
        llamadas.append(1)
        return ["x"]

    clave = clave_cache("p", "leche", "08830", None)
    assert cache.obtener_o_consultar(clave, consulta) == ["x"]
    assert cache.obtener_o_consultar(clave, consulta) == ["x"]
    assert len(llamadas) == 1
    ahora[0] += timedelta(hours=12, seconds=1)
    cache.obtener_o_consultar(clave, consulta)
    assert len(llamadas) == 2


def test_cache_no_guarda_los_errores():
    cache = CacheProveedor(ttl=timedelta(hours=1))
    clave = clave_cache("p", "x", "08830", None)

    def falla():
        raise NoDisponible("caído")

    with pytest.raises(NoDisponible):
        cache.obtener_o_consultar(clave, falla)
    assert cache.obtener_o_consultar(clave, lambda: [1]) == [1]


def test_cache_ttl_debe_ser_positivo():
    with pytest.raises(ValueError):
        CacheProveedor(ttl=timedelta(0))


def test_groceryprovider_es_un_protocolo_comprobable():
    class Minimo:
        id_proveedor = "m"
        capacidades = frozenset()

        def buscar_productos(self, consulta, *, zona, tienda=None, limite):
            return []

        def obtener_producto(self, id_externo, *, zona, tienda=None):
            raise NoSoportado("no")

    assert isinstance(Minimo(), GroceryProvider)
    assert not isinstance(object(), GroceryProvider)
