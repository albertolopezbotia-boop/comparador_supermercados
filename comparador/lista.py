"""Adaptador de la lista: lee y crea `lista.csv` y `pesos_medios.csv`; el parseo vive en `smart_shopping.domain.lista`."""

import csv
from pathlib import Path

from smart_shopping.domain.lista import *  # noqa: F401,F403
from smart_shopping.domain.lista import pesos_desde_filas, productos_desde_filas

EJEMPLO = Path(__file__).resolve().parent.parent / "lista.ejemplo.csv"


def crear_lista_si_falta(ruta: Path, ejemplo: Path = EJEMPLO) -> bool:
    """Crea lista.csv copiando lista.ejemplo.csv si no existe; True si la ha creado."""
    ruta = Path(ruta)
    if ruta.exists():
        return False
    try:
        ruta.write_text(Path(ejemplo).read_text(encoding="utf-8"), encoding="utf-8")
    except OSError:
        return False
    return True


def cargar_pesos(ruta: Path) -> dict[str, float]:
    """Lee pesos_medios.csv (producto,gramos) con claves en minúsculas."""
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return pesos_desde_filas(csv.DictReader(f))


def leer_lista(ruta: Path, pesos: dict[str, float], avisos: list[str] | None = None):
    """Lee lista.csv; los ids son correlativos desde 1.

    Si se pasa `avisos`, se añaden ahí los valores de `en_casa` que no son si/no (se tratan como no).
    """
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return productos_desde_filas(csv.DictReader(f), pesos, avisos)
