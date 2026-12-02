"""Adaptador del emparejamiento: carga `config/sinonimos.yaml` y llama al núcleo.

La lógica vive en `smart_shopping.domain.emparejar`, que recibe las reglas ya cargadas. Este módulo
conserva la API de siempre (sin parámetro de reglas) con la configuración en caché.
"""

from functools import lru_cache
from pathlib import Path

import yaml

from smart_shopping.domain import emparejar as _nucleo
from smart_shopping.domain.emparejar import ReglasEmparejamiento, construir_reglas, normalizar
from smart_shopping.domain.modelo import Articulo, ProductoLista

RUTA_SINONIMOS = Path(__file__).resolve().parent.parent / "config" / "sinonimos.yaml"


def cargar_reglas_emparejamiento(ruta: Path | str = RUTA_SINONIMOS) -> ReglasEmparejamiento:
    """Lee el YAML de reglas de emparejamiento y construye las reglas del núcleo."""
    return construir_reglas(yaml.safe_load(Path(ruta).read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def reglas() -> ReglasEmparejamiento:
    """Reglas por defecto (`RUTA_SINONIMOS`), cargadas una sola vez."""
    return cargar_reglas_emparejamiento(RUTA_SINONIMOS)


def puntuar(producto: ProductoLista, articulo: Articulo) -> float:
    return _nucleo.puntuar(reglas(), producto, articulo)


def candidatos(producto: ProductoLista, articulos: list[Articulo],
               umbral: float | None = None,
               maximo: int | None = None) -> list[tuple[Articulo, float, bool]]:
    return _nucleo.candidatos(reglas(), producto, articulos, umbral, maximo)


def categoria_excluida(categoria: str | None, seccion: str | None = None,
                       producto: str = "") -> bool:
    return _nucleo.categoria_excluida(reglas(), categoria, seccion, producto)


def sinonimos_de_busqueda(termino: str) -> list[str]:
    return _nucleo.sinonimos_de_busqueda(reglas(), termino)


puntuar.__doc__ = _nucleo.puntuar.__doc__
candidatos.__doc__ = _nucleo.candidatos.__doc__
categoria_excluida.__doc__ = _nucleo.categoria_excluida.__doc__
sinonimos_de_busqueda.__doc__ = _nucleo.sinonimos_de_busqueda.__doc__

__all__ = ["ReglasEmparejamiento", "RUTA_SINONIMOS", "candidatos", "categoria_excluida",
           "cargar_reglas_emparejamiento", "construir_reglas", "normalizar", "puntuar",
           "reglas", "sinonimos_de_busqueda"]
