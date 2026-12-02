"""Alertas de precio a partir del histórico: bajadas, mínimos y subidas notables.

Solo cuentan precios de lineal (nunca el de socio). Todo es puro: recibe el historial
ya leído y el reloj, y devuelve las alertas del artículo.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

BAJADA_PCT = 10.0
SUBIDA_PCT = 15.0
DIAS_MINIMOS = 6
SEMANAS_MINIMO = 8
REGISTROS_MINIMOS = 3


@dataclass(frozen=True)
class Alerta:
    tienda: str
    id_tienda: str
    tipo: Literal["bajada", "minimo", "subida"]
    precio: float
    precio_anterior: float
    variacion_pct: float  # negativo si baja
    en_oferta: bool


def _fecha(valor) -> datetime:
    return valor if isinstance(valor, datetime) else datetime.fromisoformat(valor)


def _por_dia(historial, hasta_dia) -> list[tuple[datetime, float, bool]]:
    """Un registro por día (el último), solo de días anteriores a `hasta_dia`, ascendente."""
    dias: dict = {}
    for fecha, precio, oferta in sorted(((_fecha(f), p, o) for f, p, o in historial),
                                        key=lambda r: r[0]):
        if fecha.date() < hasta_dia:
            dias[fecha.date()] = (fecha, precio, oferta)
    return list(dias.values())


def semanas_minimo(ajustes: dict | None) -> int:
    """Semanas de historial mínimas (y ventana de consulta) según `ajustes["alertas"]`."""
    cfg = (ajustes or {}).get("alertas", {})
    return int(cfg.get("semanas_minimo", SEMANAS_MINIMO))


def detectar(historial, precio_hoy: float, ahora: datetime, ajustes: dict, *,
             tienda: str = "", id_tienda: str = "",
             en_oferta_hoy: bool = False) -> list[Alerta]:
    """Alertas de un artículo. `historial` = [(fecha, precio_lineal, en_oferta)].

    Los registros del propio día de `ahora` se ignoran (son los de la ejecución actual).
    Umbrales en `ajustes["alertas"]` (bajada_pct, subida_pct, dias_minimos,
    semanas_minimo, registros_minimos).
    """
    cfg = ajustes.get("alertas", {}) if ajustes else {}
    bajada_pct = float(cfg.get("bajada_pct", BAJADA_PCT))
    subida_pct = float(cfg.get("subida_pct", SUBIDA_PCT))
    dias_min = int(cfg.get("dias_minimos", DIAS_MINIMOS))
    semanas = semanas_minimo(ajustes)
    registros_min = int(cfg.get("registros_minimos", REGISTROS_MINIMOS))

    previos = _por_dia(historial, ahora.date())
    alertas: list[Alerta] = []

    def crear(tipo, anterior) -> Alerta:
        pct = round((precio_hoy - anterior) / anterior * 100, 2)
        return Alerta(tienda, id_tienda, tipo, precio_hoy, anterior, pct, en_oferta_hoy)

    referencia = next((p for f, p, _ in reversed(previos)
                       if (ahora.date() - f.date()).days >= dias_min), None)
    if referencia is not None and referencia > 0:
        pct = (precio_hoy - referencia) / referencia * 100
        if round(pct, 6) <= -bajada_pct:
            alertas.append(crear("bajada", referencia))
        elif round(pct, 6) >= subida_pct:
            alertas.append(crear("subida", referencia))

    ventana = [p for f, p, _ in previos if f >= ahora - timedelta(weeks=semanas)]
    if len(ventana) + 1 >= registros_min and ventana:
        minimo = min(ventana)
        if precio_hoy < minimo and minimo > 0:
            alertas.append(crear("minimo", minimo))
    return alertas
