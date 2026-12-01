"""Interpretación de formatos de envase y precios en texto."""

import re

from comparador.modelo import Cantidad

_NUM = r"(\d+(?:[.,]\d+)?)"
_UNIDAD = r"(kg|gr?|ml|cl|dl|l|lt|litros?)(?![a-záéíóúñ])"
_RE_MULT = re.compile(rf"(\d+)\s*[x×]\s*{_NUM}\s*{_UNIDAD}", re.IGNORECASE)
_RE_MEDIDA = re.compile(rf"{_NUM}\s*{_UNIDAD}", re.IGNORECASE)
_RE_UDS = re.compile(r"(\d+)\s*(?:unidades|unidad|uds?|u)\b\.?", re.IGNORECASE)
_RE_DOCENA = re.compile(r"\bdocena\b", re.IGNORECASE)
_RE_GRANEL = re.compile(r"\b(?:a\s+granel|granel|al\s+peso)\b", re.IGNORECASE)

# unidad → (unidad base, factor)
_FACTORES = {
    "kg": ("g", 1000), "g": ("g", 1), "gr": ("g", 1),
    "l": ("ml", 1000), "lt": ("ml", 1000), "litro": ("ml", 1000),
    "litros": ("ml", 1000), "dl": ("ml", 100), "cl": ("ml", 10), "ml": ("ml", 1),
}


def _numero(texto: str) -> float:
    return float(texto.replace(",", "."))


def _medida(valor: str, unidad: str, veces: int = 1) -> Cantidad:
    base, factor = _FACTORES[unidad.lower()]
    total = round(veces * _numero(valor) * factor, 6)
    return Cantidad(int(total) if total == int(total) else total, base)


def interpretar_formato(texto: str) -> tuple[Cantidad | None, bool]:
    """Devuelve (contenido, al_peso). El peso/volumen prevalece sobre el recuento."""
    if _RE_GRANEL.search(texto):
        return None, True
    if m := _RE_MULT.search(texto):
        return _medida(m.group(2), m.group(3), int(m.group(1))), False
    if m := _RE_MEDIDA.search(texto):
        return _medida(m.group(1), m.group(2)), False
    if m := _RE_UDS.search(texto):
        return Cantidad(int(m.group(1)), "ud"), False
    if _RE_DOCENA.search(texto):
        return Cantidad(12, "ud"), False
    return None, False


def interpretar_precio(texto: str) -> float:
    """Convierte '1.234,50 €' o '2.29€' en float."""
    limpio = re.sub(r"[^\d.,]", "", texto)
    if "," in limpio:
        limpio = limpio.replace(".", "").replace(",", ".")
    elif limpio.count(".") > 1:
        limpio = limpio.replace(".", "")
    return float(limpio)
