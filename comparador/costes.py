"""Adaptador de costes: lee `vida_util.csv`; la lógica vive en `smart_shopping.domain.costes`."""

import csv
from pathlib import Path

from smart_shopping.domain.costes import *  # noqa: F401,F403
from smart_shopping.personal.cupones import coste_semana  # noqa: F401  (acepta cupon=)
from smart_shopping.domain.costes import ReglaVida, normalizar_texto, reglas_vida_desde_filas  # noqa: F401


def cargar_vida_util(ruta: Path) -> list[ReglaVida]:
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return reglas_vida_desde_filas(csv.DictReader(r for r in f if not r.lstrip().startswith("#")))
