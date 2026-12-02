"""Interpretación de los textos de oferta de las tiendas."""

import re
from dataclasses import dataclass
from typing import Literal

Tipo = Literal["multiunidad", "descuento_unidad", "informativa", "desconocida"]

_NXM = re.compile(r"^(\d+)\s*x\s*(\d+)$")
_SEGUNDA = re.compile(r"^(?:segunda\s+unidad|2\s*[ªaº]\s*(?:u|unidad))\s*(\d+(?:[.,]\d+)?)\s*%")
_DESCUENTO = re.compile(r"^dto\.?\s*(\d+(?:[.,]\d+)?)\s*€?\s*en la unidad")
_INFORMATIVA = re.compile(r"^-?\d+(?:[.,]\d+)?\s*%|bajada permanente|^antes\s*\d")


@dataclass(frozen=True)
class Oferta:
    tipo: Tipo
    texto: str
    unidades: int = 1  # envases del grupo (multiunidad)
    pago: float = 1.0  # precios completos que se pagan por el grupo (multiunidad)
    descuento: float = 0.0  # € menos por unidad (descuento_unidad)


def _num(t: str) -> float:
    return float(t.replace(",", "."))


def parsear_oferta(texto: str | None) -> Oferta | None:
    """None si no hay oferta (vacío o «Novedad»); tipo «desconocida» si no se entiende."""
    if not texto or not texto.strip():
        return None
    original = texto.strip()
    t = original.lower()
    if t == "novedad":
        return None
    if m := _NXM.match(t):
        return Oferta("multiunidad", original, int(m.group(1)), float(m.group(2)))
    if m := _SEGUNDA.match(t):
        return Oferta("multiunidad", original, 2, 2 - _num(m.group(1)) / 100)
    if m := _DESCUENTO.match(t):
        return Oferta("descuento_unidad", original, descuento=_num(m.group(1)))
    if _INFORMATIVA.search(t):
        return Oferta("informativa", original)
    return Oferta("desconocida", original)
