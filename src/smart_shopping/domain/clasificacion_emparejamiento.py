"""Emparejamiento por niveles (H2-03): clasificación, confianza y decisión por separado.

Capa nueva que consume la salida de `emparejar.candidatos` (puntuación, revisar); no la cambia.
  (a) clasificación: qué tipo de coincidencia es (`NivelEmparejamiento`), por un `Clasificador`;
  (b) confianza: la puntuación 0-100 de la heurística actual, **experimental** (no calibrada);
  (c) decisión: aceptar, revisar o rechazar, por una `PoliticaDecision`.
Los cortes no son reglas de negocio aprobadas: las clases «Experimental» los reciben explícitos,
sin valores por defecto. Un `ProductMatch` apunta siempre a un único `Product` (D2): no hay
emparejamiento global ni entre retailers.
"""

from dataclasses import dataclass, replace
from enum import Enum
from typing import Protocol

from smart_shopping.domain.modelo import ProductoLista
from smart_shopping.domain.productos import (
    DecisionEmparejamiento, NivelEmparejamiento, Product, ProductMatch)


@dataclass(frozen=True)
class Candidato:
    """Un producto de un retailer propuesto para un producto de la lista."""
    producto_lista: ProductoLista
    product: Product
    puntuacion: float  # heurística actual de `emparejar` (experimental)
    aproximado: bool = False  # la heurística marcó `revisar` (sinónimo o erratas)

    def __post_init__(self):
        if not isinstance(self.producto_lista, ProductoLista):
            raise TypeError("producto_lista debe ser un ProductoLista")
        if not isinstance(self.product, Product):
            raise TypeError("product debe ser un Product")


@dataclass(frozen=True)
class Clasificacion:
    nivel: NivelEmparejamiento
    motivo: str


class Clasificador(Protocol):
    def clasificar(self, candidato: Candidato) -> Clasificacion: ...


class PoliticaDecision(Protocol):
    def decidir(self, puntuacion: float, nivel: NivelEmparejamiento) -> DecisionEmparejamiento: ...


class ClasificadorExperimental:
    """EXPERIMENTAL: cortes explícitos, sin evidencia que los respalde. Solo de ejemplo."""
    EXPERIMENTAL = True

    def __init__(self, *, corte_exacta: float, corte_equivalente: float):
        if corte_exacta < corte_equivalente:
            raise ValueError("corte_exacta no puede ser menor que corte_equivalente")
        self.corte_exacta = corte_exacta
        self.corte_equivalente = corte_equivalente

    def clasificar(self, candidato: Candidato) -> Clasificacion:
        p = candidato.puntuacion
        if p >= self.corte_exacta and not candidato.aproximado:
            return Clasificacion(NivelEmparejamiento.EXACTA, "puntuación alta sin aproximaciones")
        if p >= self.corte_equivalente:
            motivo = ("coincidencia aproximada (sinónimo o erratas)" if candidato.aproximado
                      else "puntuación intermedia")
            return Clasificacion(NivelEmparejamiento.EQUIVALENTE, motivo)
        return Clasificacion(NivelEmparejamiento.ALTERNATIVA, "puntuación baja")


class PoliticaExperimental:
    """EXPERIMENTAL: aceptar/revisar/rechazar por puntuación con cortes explícitos."""
    EXPERIMENTAL = True

    def __init__(self, *, aceptar_desde: float, revisar_desde: float):
        if aceptar_desde < revisar_desde:
            raise ValueError("aceptar_desde no puede ser menor que revisar_desde")
        self.aceptar_desde = aceptar_desde
        self.revisar_desde = revisar_desde

    def decidir(self, puntuacion: float, nivel: NivelEmparejamiento) -> DecisionEmparejamiento:
        if puntuacion >= self.aceptar_desde:
            return DecisionEmparejamiento.ACEPTADA
        if puntuacion >= self.revisar_desde:
            return DecisionEmparejamiento.REVISAR
        return DecisionEmparejamiento.RECHAZADA


def crear_match(candidato: Candidato, clasificador: Clasificador,
                politica: PoliticaDecision) -> ProductMatch:
    c = clasificador.clasificar(candidato)
    decision = politica.decidir(candidato.puntuacion, c.nivel)
    return ProductMatch(
        producto_lista_id=candidato.producto_lista.id, product_ref=candidato.product.ref,
        puntuacion=candidato.puntuacion,
        motivo=f"{c.motivo} (puntuación experimental {candidato.puntuacion:g})",
        nivel=c.nivel, decision=decision)


def crear_matches(candidatos: list[Candidato], clasificador: Clasificador,
                  politica: PoliticaDecision) -> list[ProductMatch]:
    """Un match por candidato y por (producto de la lista, producto del retailer), sin fusionar."""
    vistos = set()
    for c in candidatos:
        clave = (c.producto_lista.id, c.product.ref)
        if clave in vistos:
            raise ValueError(f"candidato duplicado: {clave}")
        vistos.add(clave)
    return [crear_match(c, clasificador, politica) for c in candidatos]


class AccionRevision(Enum):
    ACEPTAR = "aceptar"
    RECHAZAR = "rechazar"
    CAMBIAR_NIVEL = "cambiar_nivel"


@dataclass(frozen=True)
class Revision:
    accion: AccionRevision
    nivel: NivelEmparejamiento | None = None  # solo con CAMBIAR_NIVEL

    def __post_init__(self):
        if not isinstance(self.accion, AccionRevision):
            raise TypeError("accion debe ser una AccionRevision")
        if (self.accion is AccionRevision.CAMBIAR_NIVEL) != (self.nivel is not None):
            raise ValueError("el nivel se indica solo (y siempre) con CAMBIAR_NIVEL")


def aplicar_revision(match: ProductMatch, revision: Revision) -> ProductMatch:
    """Devuelve un match nuevo revisado a mano; el producto y la puntuación no cambian.

    Cambiar el nivel implica aceptar el match con ese nivel.
    """
    if revision.accion is AccionRevision.RECHAZAR:
        cambios = {"decision": DecisionEmparejamiento.RECHAZADA}
    elif revision.accion is AccionRevision.ACEPTAR:
        cambios = {"decision": DecisionEmparejamiento.ACEPTADA}
    else:
        cambios = {"decision": DecisionEmparejamiento.ACEPTADA, "nivel": revision.nivel}
    return replace(match, revisado_manualmente=True,
                   motivo=f"{match.motivo}; revisión manual: {revision.accion.value}", **cambios)


def reevaluar(match: ProductMatch, candidato: Candidato, clasificador: Clasificador,
              politica: PoliticaDecision) -> ProductMatch:
    """Recalcula con otra política o clasificador; una revisión manual prevalece y se conserva."""
    if match.revisado_manualmente:
        return match
    return crear_match(candidato, clasificador, politica)
