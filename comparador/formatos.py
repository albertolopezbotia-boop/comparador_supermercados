"""Interpretación de formatos de envase y precios en texto."""

import re

from comparador.modelo import Cantidad

_NUM_TXT = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"
_NUM = rf"({_NUM_TXT})"
_UNIDAD = r"(kg|gramos?|gr?|ml|cl|dl|l|lt|litros?)(?![a-záéíóúñ])"
_RE_MULT = re.compile(rf"(\d+)\s*(?:unidades?\s*)?[x×]\s*{_NUM}\s*{_UNIDAD}", re.IGNORECASE)
_RE_MEDIDA = re.compile(rf"{_NUM}\s*{_UNIDAD}", re.IGNORECASE)
_RE_UDS = re.compile(r"(\d+)\s*(?:unidades|unidad|uds?|u)\b\.?", re.IGNORECASE)
_RE_DOCENA = re.compile(r"\bdocena\b", re.IGNORECASE)
_RE_GRANEL = re.compile(r"\b(?:a\s+granel|granel|al\s+peso)\b", re.IGNORECASE)

# unidad → (unidad base, factor)
_FACTORES = {
    "kg": ("g", 1000), "gramo": ("g", 1), "gramos": ("g", 1), "g": ("g", 1), "gr": ("g", 1),
    "l": ("ml", 1000), "lt": ("ml", 1000), "litro": ("ml", 1000),
    "litros": ("ml", 1000), "dl": ("ml", 100), "cl": ("ml", 10), "ml": ("ml", 1),
}


def _numero(texto: str) -> float:
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", texto):
        texto = texto.replace(".", "")
    return float(texto.replace(",", "."))


def _medida(valor: str, unidad: str, veces: int = 1) -> Cantidad:
    base, factor = _FACTORES[unidad.lower()]
    total = round(veces * _numero(valor) * factor, 6)
    return Cantidad(int(total) if total == int(total) else total, base)


def interpretar_contenido(texto: str) -> Cantidad | None:
    """Contenido del texto ignorando «granel»: peso/volumen antes que recuento."""
    if m := _RE_MULT.search(texto):
        return _medida(m.group(2), m.group(3), int(m.group(1)))
    if m := _RE_MEDIDA.search(texto):
        return _medida(m.group(1), m.group(2))
    if m := _RE_UDS.search(texto):
        return Cantidad(int(m.group(1)), "ud")
    if _RE_DOCENA.search(texto):
        return Cantidad(12, "ud")
    return None


def interpretar_formato(texto: str) -> tuple[Cantidad | None, bool]:
    """Devuelve (contenido, al_peso). El peso/volumen prevalece sobre el recuento."""
    if _RE_GRANEL.search(texto):
        return None, True
    return interpretar_contenido(texto), False


def interpretar_precio(texto: str) -> float:
    """Extrae el primer precio de '1.234,50 €', '2.29€' o '1,95 € 0,50 €/100g'."""
    m = re.search(_NUM_TXT, texto)
    if not m:
        raise ValueError(f"No se encontró ningún precio en el texto: {texto!r}")
    return _numero(m.group(0))
