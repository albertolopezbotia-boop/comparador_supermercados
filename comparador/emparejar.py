"""Emparejamiento de productos de la lista con artículos de las tiendas."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml
from rapidfuzz import fuzz

from comparador.modelo import Articulo, ProductoLista

RUTA_SINONIMOS = Path(__file__).resolve().parent.parent / "config" / "sinonimos.yaml"
UMBRAL_REVISAR = 75.0
PENALIZACION_EXCLUYENTE = 50.0
BONUS_CATEGORIA = 5.0
TOPE_SIN_COINCIDENCIA = 30.0
_PALABRAS_VACIAS = {"de", "del", "la", "el", "los", "las", "con", "para", "y", "en", "a", "al"}
_UNIDADES = r"(?:kg|g|gr|mg|l|lt|ml|cl|ud|uds|unidad|unidades|pack|x)"
_FORMATO = re.compile(rf"(?<!\w)\d+(?:[.,]\d+)?\s*{_UNIDADES}(?!\w)|(?<!\w)\d+(?:[.,]\d+)?(?!\w)")


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos, sin símbolos y con espacios colapsados."""
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9\s.,]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _limpiar(texto: str) -> str:
    """Normaliza y quita pesos/formatos y palabras vacías."""
    t = _FORMATO.sub(" ", normalizar(texto))
    t = re.sub(r"[.,]", " ", t)
    return " ".join(p for p in t.split() if p not in _PALABRAS_VACIAS)


@lru_cache(maxsize=1)
def _config() -> tuple[dict[str, list[str]], list[str]]:
    datos = yaml.safe_load(RUTA_SINONIMOS.read_text(encoding="utf-8")) or {}
    sinonimos = {
        _limpiar(k): [_limpiar(v) for v in vs] for k, vs in (datos.get("sinonimos") or {}).items()
    }
    excluyentes = [normalizar(e) for e in datos.get("excluyentes") or []]
    return sinonimos, excluyentes


def _variantes(producto: str) -> list[str]:
    """El nombre del producto y sus versiones con sinónimos sustituidos."""
    limpio = _limpiar(producto)
    variantes = [limpio]
    for clave, alternativas in _config()[0].items():
        if clave and re.search(rf"(?<!\w){re.escape(clave)}(?!\w)", limpio):
            variantes += [re.sub(re.escape(clave), alt, limpio) for alt in alternativas]
    return variantes


def _contiene(texto: str, palabra: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(palabra)}", texto) is not None


def _hay_coincidencia(variante: str, nombre: str) -> bool:
    """Alguna palabra del producto aparece (casi) igual en el artículo."""
    return any(
        fuzz.ratio(a, b) >= 80 for a in variante.split() for b in nombre.split()
    )


def puntuar(producto: ProductoLista, articulo: Articulo) -> float:
    """Puntuación 0-100 de lo bien que el artículo corresponde al producto."""
    nombre = _limpiar(articulo.nombre)
    variantes = _variantes(producto.producto)
    mejor = 0.0
    for v in variantes:
        if not v or not nombre:
            continue
        s = fuzz.token_set_ratio(v, nombre)
        if not _hay_coincidencia(v, nombre):
            s = min(s, TOPE_SIN_COINCIDENCIA)
        mejor = max(mejor, s)
    base = " ".join(variantes)
    for exc in _config()[1]:
        if _contiene(nombre, exc) and not _contiene(base, exc):
            mejor -= PENALIZACION_EXCLUYENTE
    if articulo.categoria and mejor > 0:
        cat = normalizar(articulo.categoria)
        palabras = [p for p in variantes[0].split() if len(p) > 3]
        if any(p[:5] in cat for p in palabras):
            mejor += BONUS_CATEGORIA
    return max(0.0, min(100.0, mejor))


def candidatos(
    producto: ProductoLista, articulos: list[Articulo], umbral: float = 60.0, maximo: int = 5
) -> list[tuple[Articulo, float, bool]]:
    """Mejores artículos (artículo, puntuación, revisar), de mayor a menor puntuación."""
    puntuados = [(a, puntuar(producto, a)) for a in articulos]
    validos = [(a, s) for a, s in puntuados if s >= umbral]
    validos.sort(key=lambda x: -x[1])  # sort estable: empate conserva el orden de entrada
    return [(a, s, s < UMBRAL_REVISAR) for a, s in validos[:maximo]]
