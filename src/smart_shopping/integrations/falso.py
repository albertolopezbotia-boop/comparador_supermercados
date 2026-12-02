"""Proveedor falso alimentado por `docs/poc/lista_referencia.csv` (sin red, sin rutas).

El CSV describe el artículo que elige hoy el comparador por producto y tienda para el CP 08830.
Solo contiene la fecha del precio (sin hora): se toma 00:00 UTC. No trae EAN, marca ni
condiciones de promoción: esos campos quedan a `None`.
"""

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal

from smart_shopping.domain.texto import normalizar_texto
from smart_shopping.integrations.contrato import (
    CacheProveedor, Capacidad, ErrorProveedor, NoDisponible, NoSoportado, PoliticaConsulta,
    TiempoAgotado, clave_cache,
)
from smart_shopping.integrations.dto import (
    ObservacionPrecio, Origen, ProductoObservado, ProductoProveedor, TipoPrecio,
)

ZONA_REFERENCIA = "08830"
_COLUMNAS = {"producto", "tienda", "encontrado", "articulo", "id_tienda", "formato",
             "precio_envase", "en_oferta", "fecha_precio"}
_CAPACIDADES = frozenset({Capacidad.BUSQUEDA, Capacidad.DETALLE, Capacidad.PRECIO_POR_ZONA})


@dataclass(frozen=True)
class FilaReferencia:
    linea: int
    producto: str
    tienda: str
    articulo: str
    id_tienda: str
    formato: str | None
    precio_envase: Decimal
    en_oferta: bool
    fecha_precio: date


def cargar_referencia(texto: str) -> list[FilaReferencia]:
    """Filas con `encontrado = si` de un CSV de referencia recibido como texto."""
    lector = csv.DictReader(io.StringIO(texto))
    if not _COLUMNAS <= set(lector.fieldnames or ()):
        raise ValueError(f"faltan columnas: {sorted(_COLUMNAS - set(lector.fieldnames or ()))}")
    filas = []
    for fila in lector:
        if fila["encontrado"] != "si":
            continue
        filas.append(FilaReferencia(
            linea=lector.line_num, producto=fila["producto"], tienda=fila["tienda"],
            articulo=fila["articulo"], id_tienda=fila["id_tienda"],
            formato=fila["formato"] or None, precio_envase=Decimal(fila["precio_envase"]),
            en_oferta=fila["en_oferta"] == "si",
            fecha_precio=date.fromisoformat(fila["fecha_precio"])))
    return filas


class ProveedorReferencia:
    id_proveedor = "referencia"

    def __init__(self, filas: list[FilaReferencia], *, politica: PoliticaConsulta | None = None,
                 latencia_s: float = 0.0, fallo: ErrorProveedor | None = None,
                 cache: CacheProveedor | None = None,
                 capacidades: frozenset[Capacidad] = _CAPACIDADES):
        self._filas = filas
        self._politica = politica or PoliticaConsulta()
        self._latencia_s = latencia_s  # simulada: no se duerme
        self._fallo = fallo
        self._cache = cache
        self.capacidades = frozenset(capacidades)

    def _consultar(self) -> None:
        self._politica.reservar()
        if self._fallo is not None:
            raise self._fallo
        if self._latencia_s > self._politica.timeout_s:
            raise TiempoAgotado(
                f"{self._latencia_s} s supera el timeout de {self._politica.timeout_s} s")

    def _exigir(self, capacidad: Capacidad) -> None:
        if capacidad not in self.capacidades:
            raise NoSoportado(f"{self.id_proveedor} no declara {capacidad.value}")

    @staticmethod
    def _traducir(fila: FilaReferencia) -> ProductoObservado:
        producto = ProductoProveedor(
            id_proveedor="referencia", id_externo=fila.id_tienda, nombre=fila.articulo,
            formato=fila.formato)
        observacion = ObservacionPrecio(
            id_proveedor="referencia", id_externo=fila.id_tienda, tienda=fila.tienda,
            zona=ZONA_REFERENCIA, precio=fila.precio_envase, moneda="EUR",
            tipo_precio=TipoPrecio.OFERTA if fila.en_oferta else TipoPrecio.LINEAL,
            observado_en=datetime(fila.fecha_precio.year, fila.fecha_precio.month,
                                  fila.fecha_precio.day, tzinfo=timezone.utc),
            origen=Origen("referencia", f"lista_referencia.csv:linea {fila.linea}"))
        return ProductoObservado(producto, observacion)

    def buscar_productos(self, consulta: str, *, zona: str, tienda: str | None = None,
                         limite: int) -> list[ProductoObservado]:
        self._exigir(Capacidad.BUSQUEDA)
        if limite < 1:
            raise ValueError("el límite debe ser >= 1")

        def buscar():
            self._consultar()
            return self._buscar(consulta, zona, tienda)

        if self._cache is None:
            res = buscar()
        else:
            res = self._cache.obtener_o_consultar(
                clave_cache(self.id_proveedor, consulta, zona, tienda), buscar)
        return list(res[:limite])

    def _buscar(self, consulta, zona, tienda) -> list[ProductoObservado]:
        if zona != ZONA_REFERENCIA:
            return []
        palabras = normalizar_texto(consulta).split()
        vistos, res = set(), []
        for fila in self._filas:
            if tienda is not None and fila.tienda != tienda:
                continue
            texto = normalizar_texto(f"{fila.producto} {fila.articulo}")
            if not palabras or not all(p in texto for p in palabras):
                continue
            if (fila.tienda, fila.id_tienda) in vistos:
                continue
            vistos.add((fila.tienda, fila.id_tienda))
            res.append(self._traducir(fila))
        return res

    def obtener_producto(self, id_externo: str, *, zona: str,
                         tienda: str | None = None) -> ProductoObservado:
        self._exigir(Capacidad.DETALLE)
        self._consultar()
        if zona == ZONA_REFERENCIA:
            for fila in self._filas:
                if fila.id_tienda == id_externo and tienda in (None, fila.tienda):
                    return self._traducir(fila)
        raise NoDisponible(f"producto {id_externo!r} no encontrado en {zona}")
