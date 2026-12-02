"""Adaptador de la valoración: lee `penalizaciones.yaml`; la lógica vive en `smart_shopping.domain.valorar`."""

from pathlib import Path

import yaml

from comparador import emparejar as _emparejar
from smart_shopping.domain import valorar as _nucleo
from smart_shopping.domain.valorar import *  # noqa: F401,F403
from smart_shopping.domain.valorar import Reglas, construir_reglas_valoracion

RUTA_DEFECTO = Path(__file__).resolve().parent.parent.parent / "config" / "penalizaciones.yaml"
_reglas_defecto: Reglas | None = None


def cargar_reglas(ruta: Path) -> Reglas:
    return construir_reglas_valoracion(yaml.safe_load(Path(ruta).read_text(encoding="utf-8")))


def es_fresco(articulo, producto, reglas: Reglas | None = None) -> bool:
    """Sección fresca y nombre del artículo sin señales de elaboración."""
    global _reglas_defecto
    if reglas is None:
        if _reglas_defecto is None:
            _reglas_defecto = cargar_reglas(RUTA_DEFECTO)
        reglas = _reglas_defecto
    return _nucleo.es_fresco(articulo, producto, reglas, _emparejar.reglas())
