"""Batería de contrato común para cualquier `GroceryProvider`.

Uso: heredar de `ContratoProveedor` en un módulo `test_*.py`, con un nombre que empiece por
`Test`, e implementar `crear_proveedor`. Ver docs/hito2/contrato_proveedores.md.
Los datos de la consulta (`consulta`, `zona`, `id_conocido`...) se ajustan por atributos de clase.
"""

import dataclasses
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from smart_shopping.integrations.contrato import (
    Capacidad, ErrorProveedor, GroceryProvider, LimiteExcedido, NoSoportado, TiempoAgotado,
)
from smart_shopping.integrations.dto import (
    MONEDAS_ISO_4217, ObservacionPrecio, ProductoObservado, ProductoProveedor, TipoPrecio,
)

_OPERACIONES = {
    Capacidad.BUSQUEDA: lambda p, c: p.buscar_productos(c.consulta, zona=c.zona, limite=3),
    Capacidad.DETALLE: lambda p, c: p.obtener_producto(c.id_conocido, zona=c.zona),
}


class ContratoProveedor:
    consulta = "tomate"
    consulta_sin_resultados = "zzz-sin-resultados-zzz"
    zona = "08830"
    id_conocido = "69117"

    def crear_proveedor(self, *, limite_consultas: int | None = None,
                        timeout_s: float = 10.0, latencia_s: float = 0.0) -> GroceryProvider:
        """Fábrica: devuelve un proveedor con ese límite operativo, timeout y latencia simulada."""
        raise NotImplementedError

    # -- ayudas ---------------------------------------------------------------------------
    def _exigir(self, proveedor, capacidad):
        if capacidad not in proveedor.capacidades:
            pytest.skip(f"{proveedor.id_proveedor} no declara {capacidad.value}")

    def _resultados(self, proveedor, limite=10) -> list[ProductoObservado]:
        self._exigir(proveedor, Capacidad.BUSQUEDA)
        res = proveedor.buscar_productos(self.consulta, zona=self.zona, limite=limite)
        assert res, "la consulta de la batería debe devolver algún resultado"
        return res

    def _todos(self, proveedor) -> list[ProductoObservado]:
        encontrados = []
        if Capacidad.BUSQUEDA in proveedor.capacidades:
            encontrados += proveedor.buscar_productos(self.consulta, zona=self.zona, limite=10)
        if Capacidad.DETALLE in proveedor.capacidades:
            encontrados.append(proveedor.obtener_producto(self.id_conocido, zona=self.zona))
        if not encontrados:
            pytest.skip("el proveedor no declara búsqueda ni detalle")
        return encontrados

    # -- identidad y capacidades ----------------------------------------------------------
    def test_cumple_el_protocolo_y_declara_capacidades(self):
        p = self.crear_proveedor()
        assert isinstance(p, GroceryProvider)
        assert isinstance(p.id_proveedor, str) and p.id_proveedor.strip()
        assert isinstance(p.capacidades, frozenset)
        assert all(isinstance(c, Capacidad) for c in p.capacidades)

    def test_operaciones_no_declaradas_lanzan_no_soportado(self):
        p = self.crear_proveedor()
        for capacidad, operacion in _OPERACIONES.items():
            if capacidad not in p.capacidades:
                with pytest.raises(NoSoportado):
                    operacion(p, self)

    def test_capacidades_declaradas_coherentes_con_los_datos(self):
        p = self.crear_proveedor()
        for r in self._todos(p):
            if Capacidad.EAN not in p.capacidades:
                assert r.producto.ean is None
            if Capacidad.PRECIO_POR_ZONA in p.capacidades:
                assert r.observacion.zona == self.zona
            if Capacidad.PROMOCIONES not in p.capacidades:
                assert r.observacion.promocion is None

    # -- DTO ---------------------------------------------------------------------------------
    def test_los_dto_cumplen_los_invariantes(self):
        p = self.crear_proveedor()
        for r in self._todos(p):
            assert isinstance(r, ProductoObservado)
            assert isinstance(r.producto, ProductoProveedor)
            assert isinstance(r.observacion, ObservacionPrecio)
            o = r.observacion
            assert isinstance(o.precio, Decimal) and o.precio.is_finite() and o.precio >= 0
            assert o.moneda in MONEDAS_ISO_4217
            assert isinstance(o.tipo_precio, TipoPrecio)
            assert o.observado_en.utcoffset() is not None
            assert o.tienda.strip()

    def test_producto_y_observacion_son_del_mismo_proveedor_y_articulo(self):
        p = self.crear_proveedor()
        for r in self._todos(p):
            assert r.producto.id_proveedor == r.observacion.id_proveedor == p.id_proveedor
            assert r.producto.id_externo == r.observacion.id_externo

    def test_no_se_inventan_datos_los_ausentes_son_none_no_vacios(self):
        p = self.crear_proveedor()
        for r in self._todos(p):
            for dto in (r.producto, r.observacion, r.observacion.origen):
                if dto is None:
                    continue
                for campo in dataclasses.fields(dto):
                    valor = getattr(dto, campo.name)
                    assert valor != "", f"{campo.name} vacío: debe ser None"
            assert all(k.strip() and v.strip() for k, v in r.producto.atributos.items())

    def test_trazabilidad_completa(self):
        p = self.crear_proveedor()
        ahora = datetime.now(timezone.utc)
        for r in self._todos(p):
            o = r.observacion
            assert o.id_proveedor == p.id_proveedor
            assert o.origen is not None and o.origen.proveedor == p.id_proveedor
            assert o.origen.referencia, "la referencia de origen (URL o id de petición) es obligatoria"
            assert o.observado_en <= ahora

    # -- búsqueda ---------------------------------------------------------------------------
    def test_la_busqueda_respeta_el_limite(self):
        p = self.crear_proveedor()
        self._exigir(p, Capacidad.BUSQUEDA)
        todos = p.buscar_productos(self.consulta, zona=self.zona, limite=10)
        assert len(todos) >= 2, "la consulta de la batería debe devolver al menos 2 resultados"
        assert len(p.buscar_productos(self.consulta, zona=self.zona, limite=1)) == 1
        assert len(p.buscar_productos(self.consulta, zona=self.zona, limite=2)) == 2

    def test_un_limite_no_positivo_es_error_de_uso(self):
        p = self.crear_proveedor()
        self._exigir(p, Capacidad.BUSQUEDA)
        with pytest.raises(ValueError):
            p.buscar_productos(self.consulta, zona=self.zona, limite=0)

    def test_sin_resultados_devuelve_lista_vacia(self):
        p = self.crear_proveedor()
        self._exigir(p, Capacidad.BUSQUEDA)
        assert p.buscar_productos(self.consulta_sin_resultados, zona=self.zona, limite=5) == []

    def test_filtra_por_tienda(self):
        p = self.crear_proveedor()
        tienda = self._resultados(p)[0].observacion.tienda
        for r in p.buscar_productos(self.consulta, zona=self.zona, tienda=tienda, limite=10):
            assert r.observacion.tienda == tienda

    # -- detalle ----------------------------------------------------------------------------
    def test_obtener_producto_devuelve_el_id_pedido(self):
        p = self.crear_proveedor()
        self._exigir(p, Capacidad.DETALLE)
        r = p.obtener_producto(self.id_conocido, zona=self.zona)
        assert r.producto.id_externo == self.id_conocido

    # -- errores, límites y timeouts --------------------------------------------------------
    def test_el_limite_operativo_lanza_limite_excedido(self):
        p = self.crear_proveedor(limite_consultas=2)
        self._exigir(p, Capacidad.BUSQUEDA)
        p.buscar_productos(self.consulta_sin_resultados + "1", zona=self.zona, limite=1)
        p.buscar_productos(self.consulta_sin_resultados + "2", zona=self.zona, limite=1)
        with pytest.raises(LimiteExcedido):
            p.buscar_productos(self.consulta_sin_resultados + "3", zona=self.zona, limite=1)

    def test_el_limite_excedido_no_pasa_en_silencio_en_el_detalle(self):
        p = self.crear_proveedor(limite_consultas=1)
        self._exigir(p, Capacidad.DETALLE)
        p.obtener_producto(self.id_conocido, zona=self.zona)
        with pytest.raises(LimiteExcedido):
            p.obtener_producto(self.id_conocido, zona=self.zona)

    def test_tiempo_agotado_si_la_latencia_supera_el_timeout(self):
        p = self.crear_proveedor(timeout_s=1.0, latencia_s=5.0)
        operaciones = [op for c, op in _OPERACIONES.items() if c in p.capacidades]
        if not operaciones:
            pytest.skip("el proveedor no declara búsqueda ni detalle")
        for operacion in operaciones:
            with pytest.raises(TiempoAgotado):
                operacion(p, self)

    def test_todos_los_errores_son_error_proveedor(self):
        p = self.crear_proveedor(limite_consultas=0)
        for capacidad, operacion in _OPERACIONES.items():
            if capacidad in p.capacidades:
                with pytest.raises(ErrorProveedor):
                    operacion(p, self)
