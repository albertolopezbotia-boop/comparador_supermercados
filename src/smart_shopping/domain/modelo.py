"""Tipos compartidos del dominio (independientes de navegador, SQLite y ficheros)."""

from dataclasses import dataclass
from typing import Literal

Unidad = Literal["g", "ml", "ud"]


@dataclass(frozen=True)
class Cantidad:
    valor: float
    unidad: Unidad


@dataclass(frozen=True)
class ProductoLista:
    id: int
    producto: str
    cantidad: Cantidad
    seccion: str
    alternativa_tm7: str | None
    comprar: bool
    notas: str
    unidad_lista: str = ""  # palabra de unidad original de lista.csv (bote, ud, kg...)
    en_casa: bool = False  # ya está en la despensa: se busca y se muestra, pero no se compra


@dataclass(frozen=True)
class Articulo:
    tienda: str
    id_tienda: str
    nombre: str
    marca: str | None
    formato: str
    contenido: Cantidad | None  # None si al peso o no interpretable
    al_peso: bool
    precio: float  # precio del envase, o €/kg si al_peso
    precio_unidad_base: float | None  # €/kg, €/l o €/ud
    en_oferta: bool
    texto_oferta: str | None
    precio_socio: float | None
    disponible: bool
    url: str
    categoria: str | None
    ean: str | None
    fecha: str  # ISO 8601


@dataclass(frozen=True)
class Ficha:
    ingredientes: str | None
    ean: str | None
    fuente: str
