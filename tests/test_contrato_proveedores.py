"""Ejecuta la batería de contrato común sobre el proveedor falso."""

from pathlib import Path

from smart_shopping.integrations.contrato import (
    Capacidad, ContadorConsultas, PoliticaConsulta,
)
from smart_shopping.integrations.falso import ProveedorReferencia, cargar_referencia
from tests.contrato_proveedor import ContratoProveedor

_CSV = (Path(__file__).parent / "fixtures" / "proveedor" / "referencia_minima.csv").read_text(
    encoding="utf-8")


def _falso(limite_consultas, timeout_s, latencia_s, **extra):
    politica = PoliticaConsulta(timeout_s=timeout_s, contador=ContadorConsultas(limite_consultas))
    return ProveedorReferencia(cargar_referencia(_CSV), politica=politica,
                               latencia_s=latencia_s, **extra)


class TestContratoProveedorReferencia(ContratoProveedor):
    def crear_proveedor(self, *, limite_consultas=None, timeout_s=10.0, latencia_s=0.0):
        return _falso(limite_consultas, timeout_s, latencia_s)


class TestContratoReferenciaSoloBusqueda(ContratoProveedor):
    def crear_proveedor(self, *, limite_consultas=None, timeout_s=10.0, latencia_s=0.0):
        return _falso(limite_consultas, timeout_s, latencia_s,
                      capacidades=frozenset({Capacidad.BUSQUEDA}))


class TestContratoReferenciaSoloDetalle(ContratoProveedor):
    def crear_proveedor(self, *, limite_consultas=None, timeout_s=10.0, latencia_s=0.0):
        return _falso(limite_consultas, timeout_s, latencia_s,
                      capacidades=frozenset({Capacidad.DETALLE}))


class _SinLimite(ProveedorReferencia):
    """Defectuoso a propósito: ignora el límite de resultados y no deja trazabilidad."""

    def buscar_productos(self, consulta, *, zona, tienda=None, limite):
        return super().buscar_productos(consulta, zona=zona, tienda=tienda, limite=100)


class _SinOrigen(ProveedorReferencia):
    def buscar_productos(self, consulta, *, zona, tienda=None, limite):
        import dataclasses
        return [dataclasses.replace(r, observacion=dataclasses.replace(r.observacion, origen=None))
                for r in super().buscar_productos(consulta, zona=zona, tienda=tienda,
                                                  limite=limite)]


def _defectuoso(clase):
    class Bateria(ContratoProveedor):
        def crear_proveedor(self, *, limite_consultas=None, timeout_s=10.0, latencia_s=0.0):
            politica = PoliticaConsulta(timeout_s=timeout_s,
                                        contador=ContadorConsultas(limite_consultas))
            return clase(cargar_referencia(_CSV), politica=politica, latencia_s=latencia_s)

    return Bateria()


def test_la_bateria_detecta_un_proveedor_que_ignora_el_limite():
    import pytest
    with pytest.raises(AssertionError):
        _defectuoso(_SinLimite).test_la_busqueda_respeta_el_limite()


def test_la_bateria_detecta_un_proveedor_sin_trazabilidad():
    import pytest
    with pytest.raises(AssertionError):
        _defectuoso(_SinOrigen).test_trazabilidad_completa()
