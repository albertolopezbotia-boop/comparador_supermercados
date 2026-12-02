"""DTO normalizados de proveedor: producto y observación de precio.

Los campos opcionales son `None` cuando el proveedor no los da; nunca se inventan ni se
rellenan con cadenas vacías.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum

from smart_shopping.domain.formatos import interpretar_formato
from smart_shopping.domain.modelo import Cantidad

# Códigos ISO 4217 admitidos (monedas habituales); ampliable al añadir proveedores.
MONEDAS_ISO_4217 = frozenset({
    "EUR", "USD", "GBP", "CHF", "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "RON", "BGN",
    "ISK", "CAD", "AUD", "NZD", "JPY", "CNY", "MXN", "BRL", "ARS", "CLP", "COP",
})
_RE_EAN = re.compile(r"\d{8}|\d{12,14}")


class TipoPrecio(Enum):
    LINEAL = "lineal"                    # precio de etiqueta del envase
    OFERTA = "oferta"                    # precio rebajado público
    SOCIO = "socio"                      # precio de programa de fidelización (no se aplica)
    POR_UNIDAD_MEDIDA = "por_unidad_medida"  # €/kg, €/l o €/ud


def _texto_no_vacio(nombre: str, valor) -> None:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{nombre} es obligatorio y no puede estar vacío")


def _opcional_no_vacio(nombre: str, valor) -> None:
    if valor is not None:
        _texto_no_vacio(nombre, valor)


@dataclass(frozen=True)
class Origen:
    """Procedencia del dato: proveedor y referencia (URL o id de petición), si existe."""
    proveedor: str
    referencia: str | None = None

    def __post_init__(self):
        _texto_no_vacio("origen.proveedor", self.proveedor)
        _opcional_no_vacio("origen.referencia", self.referencia)


@dataclass(frozen=True)
class ProductoProveedor:
    id_proveedor: str
    id_externo: str
    nombre: str
    ean: str | None = None
    marca: str | None = None
    formato: str | None = None
    cantidad: Cantidad | None = None
    al_peso: bool = False
    atributos: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        for nombre in ("id_proveedor", "id_externo", "nombre"):
            _texto_no_vacio(nombre, getattr(self, nombre))
        _opcional_no_vacio("marca", self.marca)
        _opcional_no_vacio("formato", self.formato)
        if self.ean is not None and not _RE_EAN.fullmatch(self.ean):
            raise ValueError(f"EAN/GTIN no válido: {self.ean!r}")
        if self.formato is not None and self.cantidad is None:
            # Frontera con el dominio: el texto del formato se interpreta allí.
            cantidad, al_peso = interpretar_formato(self.formato)
            object.__setattr__(self, "cantidad", cantidad)
            object.__setattr__(self, "al_peso", al_peso)


@dataclass(frozen=True)
class ObservacionPrecio:
    id_proveedor: str
    id_externo: str
    tienda: str
    zona: str | None
    precio: Decimal
    moneda: str
    tipo_precio: TipoPrecio
    observado_en: datetime
    promocion: str | None = None
    origen: Origen | None = None

    def __post_init__(self):
        for nombre in ("id_proveedor", "id_externo", "tienda"):
            _texto_no_vacio(nombre, getattr(self, nombre))
        _opcional_no_vacio("zona", self.zona)
        _opcional_no_vacio("promocion", self.promocion)
        if not isinstance(self.precio, Decimal):
            raise TypeError("el precio debe ser Decimal")
        if not self.precio.is_finite() or self.precio < 0:
            raise ValueError("el precio debe ser finito y >= 0")
        if self.moneda not in MONEDAS_ISO_4217:
            raise ValueError(f"moneda no ISO 4217: {self.moneda!r}")
        if not isinstance(self.tipo_precio, TipoPrecio):
            raise TypeError("tipo_precio debe ser un TipoPrecio")
        if self.observado_en.tzinfo is None or self.observado_en.utcoffset() is None:
            raise ValueError("observado_en debe llevar zona horaria")


@dataclass(frozen=True)
class ProductoObservado:
    """Un producto con la observación de precio con la que se obtuvo."""
    producto: ProductoProveedor
    observacion: ObservacionPrecio

    def __post_init__(self):
        if (self.producto.id_proveedor, self.producto.id_externo) != (
                self.observacion.id_proveedor, self.observacion.id_externo):
            raise ValueError("producto y observación no corresponden al mismo artículo")
