"""Plan de consultas de la PoC (PoC, no producción): cuántas peticiones y créditos."""

import csv
from dataclasses import dataclass
from pathlib import Path

from smart_shopping.integrations.poc import reefapi, superfudis

N_BUSQUEDAS = {"mercadona": 23, "alcampo": 10, "lidl": 10}
N_DETALLES = {"mercadona": 5, "alcampo": 3}
N_OFERTAS_LIDL = 2


@dataclass(frozen=True)
class Paso:
    grupo: str            # tienda (ReefAPI) o "superfudis"
    endpoint: str
    valor: str | None     # consulta, id o lista de productos; None si no aplica
    coste: int
    dependiente: bool = False  # el id se toma de una búsqueda previa de la misma tienda


def productos_referencia(ruta_csv: Path) -> list[str]:
    with open(ruta_csv, encoding="utf-8", newline="") as f:
        vistos = dict.fromkeys(fila["producto"] for fila in csv.DictReader(f))
    return list(vistos)


def _coste(grupo: str, endpoint: str) -> int:
    return reefapi.RUTAS[(grupo, endpoint)][2]


def plan_reefapi(productos: list[str], tiendas: tuple[str, ...] = ("mercadona", "alcampo", "lidl")
                 ) -> list[Paso]:
    plan: list[Paso] = []
    for g in tiendas:
        if g == "mercadona":
            plan.append(Paso(g, "lookup", None, _coste(g, "lookup")))
        plan += [Paso(g, "search", p, _coste(g, "search")) for p in productos[:N_BUSQUEDAS[g]]]
        plan += [Paso(g, "detail", None, _coste(g, "detail"), True)
                 for _ in range(N_DETALLES.get(g, 0))]
        if g == "lidl":
            plan += [Paso(g, "deals", None, _coste(g, "deals")) for _ in range(N_OFERTAS_LIDL)]
    return plan


def plan_superfudis(productos: list[str]) -> list[Paso]:
    n = superfudis.MAX_PRODUCTOS
    return [Paso("superfudis", "compare-basket", "\n".join(productos[i:i + n]), 1)
            for i in range(0, len(productos), n)]


def resumen_plan(plan: list[Paso]) -> dict:
    por_grupo: dict[str, int] = {}
    for p in plan:
        por_grupo[p.grupo] = por_grupo.get(p.grupo, 0) + p.coste
    return {"peticiones": len(plan), "creditos": sum(por_grupo.values()),
            "creditos_por_grupo": por_grupo}
