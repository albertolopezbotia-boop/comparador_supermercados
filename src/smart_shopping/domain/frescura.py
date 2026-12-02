"""Frescura y observación vigente (H2-04).

Las observaciones son históricas e inmutables: aquí nunca se modifican ni se borran; solo se
marcan. Sin valores temporales universales: el máximo de antigüedad lo fija quien construye la
`PoliticaFrescura`, por proveedor. Reglas completas en `docs/hito2/matching_y_frescura.md`.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Mapping, Protocol

from smart_shopping.domain.productos import PriceObservation, TipoPrecio


class EstadoFrescura(Enum):
    VIGENTE = "vigente"
    CADUCADA = "caducada"
    NO_APLICABLE = "no_aplicable"  # SOCIO: se conserva pero no se aplica a la cesta


@dataclass(frozen=True)
class Evaluacion:
    observacion: PriceObservation
    estado: EstadoFrescura


class PoliticaFrescura:
    """Antigüedad máxima por proveedor. Sin valor por defecto: un proveedor ausente no tiene máximo."""

    def __init__(self, maximos: Mapping[str, timedelta]):
        copia = {}
        for proveedor, maximo in maximos.items():
            if not isinstance(proveedor, str) or not proveedor.strip():
                raise ValueError("el proveedor debe ser un texto no vacío")
            if not isinstance(maximo, timedelta):
                raise TypeError("el máximo debe ser un timedelta")
            if maximo <= timedelta(0):
                raise ValueError("el máximo debe ser positivo")
            copia[proveedor] = maximo
        self._maximos = copia

    def maximo(self, proveedor: str | None) -> timedelta | None:
        return None if proveedor is None else self._maximos.get(proveedor)


class Reloj(Protocol):
    def ahora(self) -> datetime: ...


class RelojFijo:
    def __init__(self, instante: datetime):
        self._instante = instante

    def ahora(self) -> datetime:
        return self._instante


def _comprobar_ahora(ahora: datetime) -> None:
    if not isinstance(ahora, datetime) or ahora.tzinfo is None or ahora.utcoffset() is None:
        raise ValueError("ahora debe ser un datetime con zona horaria")


def _estado(o: PriceObservation, ahora: datetime, politica: PoliticaFrescura) -> EstadoFrescura:
    if o.tipo_precio is TipoPrecio.SOCIO:
        return EstadoFrescura.NO_APLICABLE
    if o.valido_hasta is not None:  # lo que dice el proveedor prevalece sobre el máximo
        vigente_ = ahora <= o.valido_hasta
    else:
        maximo = politica.maximo(o.proveedor)
        vigente_ = maximo is not None and ahora - o.observado_en <= maximo
    return EstadoFrescura.VIGENTE if vigente_ else EstadoFrescura.CADUCADA


def evaluar(observaciones, ahora: datetime, politica: PoliticaFrescura) -> list[Evaluacion]:
    """Marca cada observación, en el mismo orden; no las modifica ni las descarta."""
    _comprobar_ahora(ahora)
    return [Evaluacion(o, _estado(o, ahora, politica)) for o in observaciones]


# prioridad por tipo: la oferta pública prevalece; €/unidad de medida es dato derivado (al peso)
_PRIORIDAD = {TipoPrecio.OFERTA: 2, TipoPrecio.LINEAL: 1, TipoPrecio.POR_UNIDAD_MEDIDA: 0}
_MINIMO = datetime.min.replace(tzinfo=timezone.utc)


def _clave(o: PriceObservation):
    # más reciente; en empate de instante: valido_hasta mayor (None el menor), precio mayor
    # (prudente para el coste), proveedor y referencia de origen (texto) para ser determinista
    return (o.observado_en, o.valido_hasta or _MINIMO, o.precio, o.proveedor or "",
            o.referencia_origen or "")


def vigente(observaciones, ahora: datetime, politica: PoliticaFrescura, *,
            zona: str | None) -> PriceObservation | None:
    """La observación vigente de un producto en una zona, o None.

    Todas deben ser del mismo producto. La zona debe coincidir exactamente (None solo con None).
    Entre las vigentes gana el tipo de mayor prioridad (OFERTA > LINEAL > POR_UNIDAD_MEDIDA) y,
    dentro del tipo, la más reciente. SOCIO y las caducadas nunca se devuelven.
    """
    observaciones = list(observaciones)
    if len({o.product_ref for o in observaciones}) > 1:
        raise ValueError("las observaciones deben ser de un único producto")
    candidatas = [e.observacion for e in evaluar(observaciones, ahora, politica)
                  if e.estado is EstadoFrescura.VIGENTE and e.observacion.zona == zona]
    if not candidatas:
        return None
    return max(candidatas, key=lambda o: (_PRIORIDAD[o.tipo_precio], _clave(o)))


def vigente_ahora(observaciones, politica: PoliticaFrescura, reloj: Reloj, *,
                  zona: str | None) -> PriceObservation | None:
    return vigente(observaciones, reloj.ahora(), politica, zona=zona)
