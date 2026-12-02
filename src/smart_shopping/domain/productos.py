"""Tipos del Hito 2: producto, observación de precio y emparejamiento.

Conviven en paralelo con `Articulo` (que mezcla las tres cosas); nada del flujo actual los usa
todavía. Decisiones de Arquitectura que aplican: un `Product` por retailer, sin fusionar productos
de tiendas distintas (D2; el EAN es solo un atributo) y sin `household_id` (D11).
"""

import math
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum

from smart_shopping.domain.modelo import Cantidad

# Códigos ISO 4217 admitidos (monedas habituales); ampliable al añadir proveedores.
MONEDAS_ISO_4217 = frozenset({
    "EUR", "USD", "GBP", "CHF", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "RON", "BGN",
    "ISK", "CAD", "AUD", "NZD", "JPY", "CNY", "MXN", "BRL", "ARS", "CLP", "COP",
})
RE_EAN = re.compile(r"\d{8}|\d{12,14}")


class TipoPrecio(Enum):
    LINEAL = "lineal"                    # precio de etiqueta del envase
    OFERTA = "oferta"                    # precio rebajado público
    SOCIO = "socio"                      # precio de programa de fidelización (no se aplica)
    POR_UNIDAD_MEDIDA = "por_unidad_medida"  # €/kg, €/l o €/ud


class NivelEmparejamiento(Enum):
    EXACTA = "exacta"
    EQUIVALENTE = "equivalente"
    ALTERNATIVA = "alternativa"


class DecisionEmparejamiento(Enum):
    ACEPTADA = "aceptada"
    REVISAR = "revisar"
    RECHAZADA = "rechazada"


def _texto(nombre: str, valor) -> None:
    if not isinstance(valor, str):
        raise TypeError(f"{nombre} debe ser texto")
    if not valor.strip():
        raise ValueError(f"{nombre} no puede estar vacío")


def _texto_opcional(nombre: str, valor) -> None:
    if valor is not None:
        _texto(nombre, valor)


def _con_zona(nombre: str, valor) -> None:
    if not isinstance(valor, datetime):
        raise TypeError(f"{nombre} debe ser un datetime")
    if valor.tzinfo is None or valor.utcoffset() is None:
        raise ValueError(f"{nombre} debe llevar zona horaria")


@dataclass(frozen=True)
class ReferenciaProducto:
    """Identidad de un producto: (retailer, id_externo)."""
    retailer: str
    id_externo: str

    def __post_init__(self):
        _texto("retailer", self.retailer)
        _texto("id_externo", self.id_externo)


@dataclass(frozen=True)
class Product:
    """Identidad comercial de un producto de un retailer, sin precio."""
    id: str  # identificador interno y estable
    retailer: str
    id_externo: str
    nombre: str
    marca: str | None = None
    formato: Cantidad | None = None  # None si al peso o no interpretable
    formato_texto: str | None = None  # texto original del formato
    al_peso: bool = False
    ean: str | None = None
    url: str | None = None
    categoria: str | None = None  # categoría de la tienda, no global

    def __post_init__(self):
        for nombre in ("id", "retailer", "id_externo", "nombre"):
            _texto(nombre, getattr(self, nombre))
        for nombre in ("marca", "formato_texto", "url", "categoria", "ean"):
            _texto_opcional(nombre, getattr(self, nombre))
        if self.ean is not None and not RE_EAN.fullmatch(self.ean):
            raise ValueError(f"EAN/GTIN no válido: {self.ean!r}")
        if self.formato is not None and not isinstance(self.formato, Cantidad):
            raise TypeError("formato debe ser una Cantidad")
        if not isinstance(self.al_peso, bool):
            raise TypeError("al_peso debe ser bool")

    @property
    def ref(self) -> ReferenciaProducto:
        return ReferenciaProducto(self.retailer, self.id_externo)


@dataclass(frozen=True)
class PriceObservation:
    """Un precio observado en un momento dado; nunca se modifica."""
    product_ref: ReferenciaProducto
    retailer: str
    precio: Decimal
    moneda: str
    tipo_precio: TipoPrecio
    observado_en: datetime  # con zona horaria
    zona: str | None = None  # CP o región; None = desconocida, no se inventa
    promocion: str | None = None  # condiciones, tal como las da el proveedor
    valido_hasta: datetime | None = None
    proveedor: str | None = None
    referencia_origen: str | None = None
    disponible: bool | None = None  # None = el proveedor no lo dice

    def __post_init__(self):
        if not isinstance(self.product_ref, ReferenciaProducto):
            raise TypeError("product_ref debe ser una ReferenciaProducto")
        _texto("retailer", self.retailer)
        if self.retailer != self.product_ref.retailer:
            raise ValueError("el retailer no coincide con el de product_ref")
        for nombre in ("zona", "promocion", "proveedor", "referencia_origen"):
            _texto_opcional(nombre, getattr(self, nombre))
        if not isinstance(self.precio, Decimal):
            raise TypeError("el precio debe ser Decimal")
        if not self.precio.is_finite() or self.precio < 0:
            raise ValueError("el precio debe ser finito y >= 0")
        if not isinstance(self.moneda, str) or self.moneda not in MONEDAS_ISO_4217:
            raise ValueError(f"moneda no ISO 4217: {self.moneda!r}")
        if not isinstance(self.tipo_precio, TipoPrecio):
            raise TypeError("tipo_precio debe ser un TipoPrecio")
        _con_zona("observado_en", self.observado_en)
        if self.valido_hasta is not None:
            _con_zona("valido_hasta", self.valido_hasta)
            if self.valido_hasta < self.observado_en:
                raise ValueError("valido_hasta no puede ser anterior a observado_en")
        if self.disponible is not None and not isinstance(self.disponible, bool):
            raise TypeError("disponible debe ser bool o None")


@dataclass(frozen=True)
class ProductMatch:
    """Emparejamiento de un producto de la lista con un producto de un retailer.

    `puntuacion` es la de la heurística actual de `emparejar` (0-100): es **experimental**, no
    una probabilidad calibrada. `nivel` y `decision` quedan en None mientras no se clasifique.
    """
    producto_lista_id: int
    product_ref: ReferenciaProducto
    puntuacion: float
    motivo: str
    nivel: NivelEmparejamiento | None = None
    decision: DecisionEmparejamiento | None = None
    revisado_manualmente: bool = False

    def __post_init__(self):
        if not isinstance(self.producto_lista_id, int) or isinstance(self.producto_lista_id, bool):
            raise TypeError("producto_lista_id debe ser int")
        if not isinstance(self.product_ref, ReferenciaProducto):
            raise TypeError("product_ref debe ser una ReferenciaProducto")
        if isinstance(self.puntuacion, bool) or not isinstance(self.puntuacion, (int, float)):
            raise TypeError("puntuacion debe ser numérica")
        if not math.isfinite(self.puntuacion) or not 0 <= self.puntuacion <= 100:
            raise ValueError("puntuacion debe estar entre 0 y 100")
        _texto("motivo", self.motivo)
        if self.nivel is not None and not isinstance(self.nivel, NivelEmparejamiento):
            raise TypeError("nivel debe ser un NivelEmparejamiento")
        if self.decision is not None and not isinstance(self.decision, DecisionEmparejamiento):
            raise TypeError("decision debe ser una DecisionEmparejamiento")
        if not isinstance(self.revisado_manualmente, bool):
            raise TypeError("revisado_manualmente debe ser bool")
