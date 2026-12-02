"""Conversión estricta entre unidades: solo dentro de una magnitud, o con transformación explícita.

masa (g, kg) y volumen (ml, cl, dl, l) no se convierten entre sí (no hay densidad). El
recuento (ud) solo pasa a masa con un peso de pieza explícito.
"""

from smart_shopping.domain.formatos import _FACTORES

_BASE_A_MAGNITUD = {"g": "masa", "ml": "volumen"}


class MagnitudIncompatible(ValueError):
    """Se intentó convertir entre magnitudes incompatibles sin una transformación válida."""


def magnitud(unidad: str) -> str:
    """«masa», «volumen» o «recuento» de una unidad (g, kg, ml, l, cl, dl, ud...)."""
    u = unidad.strip().lower()
    if u == "ud":
        return "recuento"
    if u in _FACTORES:
        return _BASE_A_MAGNITUD[_FACTORES[u][0]]
    raise ValueError(f"Unidad desconocida: {unidad!r}")


def _a_base(valor: float, unidad: str) -> float:
    return valor if unidad.strip().lower() == "ud" else valor * _FACTORES[unidad.strip().lower()][1]


def convertir(valor: float, origen: str, destino: str, peso_pieza: float | None = None) -> float:
    """`valor` de `origen` expresado en `destino`.

    `peso_pieza` (g por ud) es la transformación explícita que permite pasar entre recuento y
    masa. Masa↔volumen y recuento↔volumen lanzan `MagnitudIncompatible`.
    """
    m_origen, m_destino = magnitud(origen), magnitud(destino)
    if peso_pieza is not None and peso_pieza <= 0:
        raise ValueError(f"peso_pieza debe ser positivo, no {peso_pieza!r}")
    if m_origen == m_destino:
        if m_origen == "recuento":
            return valor
        return _a_base(valor, origen) / _FACTORES[destino.strip().lower()][1]
    pareja = {m_origen, m_destino}
    if pareja == {"masa", "recuento"} and peso_pieza is not None:
        if m_origen == "recuento":
            return valor * peso_pieza / _FACTORES[destino.strip().lower()][1]
        return _a_base(valor, origen) / peso_pieza
    if "recuento" in pareja and "volumen" not in pareja:
        raise MagnitudIncompatible(
            f"No se puede convertir {origen!r} a {destino!r} sin peso_pieza (transformación explícita)")
    raise MagnitudIncompatible(
        f"No se puede convertir {m_origen} ({origen!r}) a {m_destino} ({destino!r}): "
        "magnitudes incompatibles")
