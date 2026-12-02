"""Adaptador de cestas: lee `recetas.yaml` y `transformaciones.csv`; la lógica vive en `smart_shopping.domain.cestas`."""

import csv
from pathlib import Path

import yaml

from comparador import emparejar as _emparejar
from smart_shopping.domain import cestas as _nucleo
from smart_shopping.domain.cestas import *  # noqa: F401,F403
from smart_shopping.domain.cestas import Transformacion


def cargar_recetas(ruta: Path) -> dict[str, dict]:
    return yaml.safe_load(Path(ruta).read_text(encoding="utf-8")) or {}


def cargar_transformaciones(ruta: Path) -> list[Transformacion]:
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return [Transformacion(r["producto"].strip().lower(), r["alternativa"].strip(),
                               r["preparacion"].strip()) for r in csv.DictReader(f)]


def opciones_alternativas(producto, articulos_por_termino, recetas, transformaciones,
                          pesos=None, vida_util_semanas=1.0, valorar_articulo=None):
    return _nucleo.opciones_alternativas(
        producto, articulos_por_termino, recetas, transformaciones, pesos, vida_util_semanas,
        valorar_articulo, reglas_emparejamiento=_emparejar.reglas())


opciones_alternativas.__doc__ = _nucleo.opciones_alternativas.__doc__
