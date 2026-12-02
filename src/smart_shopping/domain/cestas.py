"""Opciones por producto (normal, TM7, casera) y construcción de cestas."""

import math
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal, Protocol

from smart_shopping.domain.costes import Coste, cantidad_envase, coste_semana, normalizar_texto, redondear
from smart_shopping.domain.emparejar import ReglasEmparejamiento, candidatos
from smart_shopping.domain.modelo import Articulo, Cantidad, ProductoLista
from smart_shopping.domain.valorar import Valoracion

Modo = Literal["barata", "saludable"]
MODOS: tuple[Modo, ...] = ("barata", "saludable")
_SIN_DATOS = Valoracion(None, "sin_datos", [])


class DescuentoCesta(Protocol):
    """Punto de extensión de `construir_cestas`: descuento externo sobre el subtotal de una
    tienda (un vale de la capa personal). El dominio solo lee estos atributos."""

    @property
    def tienda(self) -> str: ...

    @property
    def descripcion(self) -> str: ...

    @property
    def minimo(self) -> float | None: ...

    @property
    def valor(self) -> float: ...


@dataclass
class Opcion:
    producto_id: int
    tienda: str
    articulo: Articulo
    tipo: Literal["normal", "tm7", "casera"]
    coste: Coste
    valoracion: Valoracion
    preparacion: str | None = None
    importe_por_lote: float | None = None  # solo caseras: coste exacto de un lote de receta
    rendimiento: float | None = None  # solo caseras: unidades que salen de un lote
    revisar_emparejado: bool = False  # el emparejado no fue exacto (puntuación < 100 o sinónimo)
    cupon: object | None = None  # origen opaco del ajuste externo candidato (aplicado si coste.cupon)


@dataclass
class Cesta:
    lineas: list[Opcion]
    total: float
    valoracion_media: float | None
    faltan: list[int]
    vales: list[tuple[str, str, float]] = field(default_factory=list)  # (tienda, texto, €)
    cupones_vale: list[DescuentoCesta] = field(default_factory=list)  # el descuento externo de cada vale aplicado


@dataclass
class Cestas:
    por_tienda: dict[str, dict[Modo, Cesta]]
    combinada: dict[Modo, Cesta]
    etiquetas: dict[str, list[str]]  # clave «tienda:modo» o «combinada:modo»
    ofertas_solo: list[Opcion] = field(default_factory=list)
    con_coche: frozenset[str] | set[str] = frozenset()  # tiendas con cesta propia, fuera de la combinada
    vales: list[DescuentoCesta] = field(default_factory=list)  # vales de cesta vigentes (aplicados o no)

    def elegibles(self) -> list[tuple[str, str]]:
        """Cestas que Alberto puede elegir: combinada y cada tienda completa, en orden estable.

        La combinada solo reúne las tiendas cercanas; las «con coche» van al final, cada una sola.
        """
        cercanas = [t for t in self.por_tienda if t not in self.con_coche]
        orden = [t for t in ("dia", "condis") if t in cercanas]
        orden += sorted(t for t in cercanas if t not in orden)
        nombres = [t.capitalize() for t in orden]
        res = [("combinada", " + ".join(nombres) if nombres else "Combinada")]
        res += [(t, f"Solo {n}") for t, n in zip(orden, nombres)]
        return res + [(t, f"Solo {t.capitalize()} (con coche)")
                      for t in sorted(self.por_tienda) if t in self.con_coche]


@dataclass(frozen=True)
class Transformacion:
    producto: str
    alternativa: str  # término con el que se buscan los artículos
    preparacion: str


# --- Alternativas -----------------------------------------------------------------

def _palabras(texto: str) -> list[str]:
    return normalizar_texto(texto).split()


def transformacion_para(producto: ProductoLista,
                    transformaciones: list[Transformacion]) -> Transformacion | None:
    """Fila del csv cuyo producto es el de la lista (mismas palabras, o empieza por ellas)."""
    p = _palabras(producto.producto)
    for t in transformaciones:
        q = _palabras(t.producto)
        if p and q[:len(p)] == p:
            return t
    return None


def _mas_barato_por_tienda(articulos: list[Articulo], necesario: Cantidad, vida: float,
                           pesos: dict | None, unidad_lista: str = "") -> dict[str, tuple[Articulo, Coste]]:
    mejores: dict[str, tuple[Articulo, Coste]] = {}
    for a in articulos:
        if not a.disponible:
            continue
        c = coste_semana(necesario, a, vida, pesos, unidad_lista)
        if a.tienda not in mejores or c.importe < mejores[a.tienda][1].importe:
            mejores[a.tienda] = (a, c)
    return mejores


def _peor(valoraciones: list[Valoracion]) -> Valoracion:
    if not valoraciones or any(v.puntuacion is None for v in valoraciones):
        return _SIN_DATOS
    return min(valoraciones, key=lambda v: v.puntuacion)


def _que_casan(reglas: ReglasEmparejamiento, termino: str,
               articulos: list[Articulo]) -> list[Articulo]:
    """Artículos que el emparejado acepta para el término («a/b» vale con cualquiera de sus partes)."""
    buenos: list[Articulo] = []
    for parte in (p.strip() for p in termino.split("/")):
        if not parte:
            continue
        pseudo = ProductoLista(0, parte, Cantidad(1, "ud"), "", None, True, "")
        for a, _, _ in candidatos(reglas, pseudo, articulos, maximo=len(articulos)):
            if a not in buenos:
                buenos.append(a)
    return buenos


def opciones_alternativas(
    producto: ProductoLista,
    articulos_por_termino: dict[str, list[Articulo]],
    recetas: dict[str, dict],
    transformaciones: list[Transformacion],
    pesos: dict | None = None,
    vida_util_semanas: float = 1.0,
    valorar_articulo: Callable[[Articulo], Valoracion] | None = None,
    *,
    reglas_emparejamiento: ReglasEmparejamiento,
) -> list[Opcion]:
    """Opciones TM7 y caseras del producto, una por tienda que tenga todo lo necesario.

    Contrato de `articulos_por_termino` (término buscado en las tiendas -> artículos):
    - TM7: el término es `producto.alternativa_tm7` si está informado; si no, el
      `alternativa` de la fila de `transformaciones.csv` que corresponda al producto
      (mismo nombre normalizado o empezando por él). El csv aporta además el texto
      de preparación («rallar en TM7»).
    - Casera: un término por ingrediente de la receta (clave de `recetas.yaml`).
    """
    valorar_articulo = valorar_articulo or (lambda a: _SIN_DATOS)
    nombre = producto.producto.lower()
    opciones: list[Opcion] = []
    t = transformacion_para(producto, transformaciones)
    termino = producto.alternativa_tm7 or (t.alternativa if t else None)
    if termino:
        preparacion = t.preparacion if t else "preparar en TM7"
        mejores = _mas_barato_por_tienda(_que_casan(reglas_emparejamiento, termino,
                                                articulos_por_termino.get(termino, [])),
                                         producto.cantidad, vida_util_semanas, pesos,
                                         producto.unidad_lista)
        for tienda, (a, c) in mejores.items():
            opciones.append(Opcion(producto.id, tienda, a, "tm7", c,
                                   valorar_articulo(a), preparacion))
    for clave, receta in recetas.items():
        if clave.lower() in nombre and receta["unidad"] == producto.cantidad.unidad:
            opciones += _casera(producto, receta, articulos_por_termino, valorar_articulo,
                                reglas_emparejamiento)
    return opciones


def _casera(producto, receta, articulos_por_termino, valorar_articulo,
            reglas_emparejamiento) -> list[Opcion]:
    lotes = max(1, math.ceil(round(producto.cantidad.valor / receta["rendimiento"], 9)))
    por_ingrediente = []  # por ingrediente: {tienda: (articulo, coste del lote)}
    for ing in receta["ingredientes"]:
        mejores: dict[str, tuple[Articulo, float]] = {}
        for a in _que_casan(reglas_emparejamiento, ing["termino"],
                               articulos_por_termino.get(ing["termino"], [])):
            envase = cantidad_envase(ing["unidad"], a)
            if not a.disponible or a.al_peso or not envase:
                continue
            coste = a.precio * ing["cantidad"] / envase  # prorrateado
            if a.tienda not in mejores or coste < mejores[a.tienda][1]:
                mejores[a.tienda] = (a, coste)
        por_ingrediente.append(mejores)
    tiendas = set.intersection(*(set(m) for m in por_ingrediente)) if por_ingrediente else set()
    opciones = []
    for tienda in sorted(tiendas):
        elegidos = [m[tienda] for m in por_ingrediente]
        importe = redondear(lotes * sum(c for _, c in elegidos))
        aviso = "Hay que prepararlo en casa: " + receta["preparacion"]
        opciones.append(Opcion(
            producto.id, tienda, elegidos[0][0], "casera",
            Coste(lotes, importe, None, None, aviso, False),
            _peor([valorar_articulo(a) for a, _ in elegidos]), receta["preparacion"],
            importe_por_lote=sum(c for _, c in elegidos),
            rendimiento=float(receta["rendimiento"]),
        ))
    return opciones


# --- Cestas -----------------------------------------------------------------------

def _clave(modo: Modo, o: Opcion) -> tuple:
    sin = o.valoracion.puntuacion is None
    punt = -(o.valoracion.puntuacion or 0)
    if modo == "barata":
        return (o.coste.importe, sin, punt)
    return (sin, punt, o.coste.importe)


def _sin_revisar_si_hay_otra(opciones: list[Opcion] | None) -> list[Opcion] | None:
    """Si alguna opción tiene el emparejado exacto (de esta tienda o, en la combinada, de
    cualquiera), solo compiten esas; las de emparejado dudoso (p. ej. verdura congelada)
    compiten si no hay otra. La incertidumbre solo del coste («1 unidad = 1 envase») no cuenta."""
    if not opciones:
        return opciones
    return [o for o in opciones if not o.revisar_emparejado] or opciones


def elegir_linea(opciones: list[Opcion] | None, modo: Modo) -> Opcion | None:
    """La opción que entra en una cesta para un producto (la regla de las cestas), o None."""
    opciones = _sin_revisar_si_hay_otra(opciones)
    return min(opciones, key=lambda o: _clave(modo, o)) if opciones else None


def _aplicar_vales(lineas: list[Opcion], vales: list[DescuentoCesta]
                   ) -> tuple[list[tuple[str, str, float]], list[DescuentoCesta]]:
    """Vales de cesta que valen: el subtotal de la tienda (antes del vale) llega al mínimo."""
    aplicados: list[tuple[str, str, float]] = []
    usados: list[DescuentoCesta] = []
    for v in vales:
        sub = round(sum(o.coste.importe for o in lineas if o.tienda == v.tienda), 2)
        restante = round(sub - sum(i for t, _, i in aplicados if t == v.tienda), 2)
        if sub > 0 and sub >= (v.minimo or 0) and restante > 0:
            aplicados.append((v.tienda, v.descripcion, round(min(v.valor, restante), 2)))
            usados.append(v)
    return aplicados, usados


def _cesta(productos: list[ProductoLista], por_producto: dict[int, list[Opcion]],
           modo: Modo, vales: list[DescuentoCesta] | tuple = ()) -> Cesta:
    lineas, faltan = [], []
    for p in productos:
        linea = elegir_linea(por_producto.get(p.id), modo)
        if linea:
            lineas.append(linea)
        else:
            faltan.append(p.id)
    notas = [o.valoracion.puntuacion for o in lineas if o.valoracion.puntuacion is not None]
    aplicados, cupones_vale = _aplicar_vales(lineas, list(vales))
    return Cesta(
        lineas, round(sum(o.coste.importe for o in lineas) - sum(i for _, _, i in aplicados), 2),
        round(sum(notas) / len(notas), 2) if notas else None, faltan, aplicados, cupones_vale,
    )


def _eur(x: float) -> str:
    return f"{x:.2f}".replace(".", ",") + " €"


def _etiquetar(cestas: dict[str, Cesta], modo: Modo) -> dict[str, list[str]]:
    """Etiquetas de las cestas de un modo; `cestas` va de «tienda|combinada» a Cesta."""
    etiquetas: dict[str, list[str]] = {f"{k}:{modo}": [] for k in cestas}
    if not cestas:
        return etiquetas
    barata = min(cestas, key=lambda k: (len(cestas[k].faltan), cestas[k].total))
    saludable = min(cestas, key=lambda k: (
        cestas[k].valoracion_media is None, -(cestas[k].valoracion_media or 0),
        len(cestas[k].faltan), cestas[k].total))
    for k, c in cestas.items():
        et = etiquetas[f"{k}:{modo}"]
        if modo == "barata":
            if k == barata:
                et.append("la más barata")
            else:
                dif = round(c.total - cestas[barata].total, 2)
                if dif > 0:
                    et.append(f"{_eur(dif)} más cara que la más barata")
        elif k == saludable and c.valoracion_media is not None:
            et.append("la más saludable")
        if c.valoracion_media is not None:
            et.append(f"valoración {c.valoracion_media:.1f}/10".replace(".", ","))
    return etiquetas


def construir_cestas(
    productos: list[ProductoLista],
    opciones: list[Opcion],
    tiendas_solo_ofertas: set[str] | frozenset[str] = frozenset(),
    tiendas_con_coche: set[str] | frozenset[str] = frozenset(),
    vales: list[DescuentoCesta] | tuple = (),
) -> Cestas:
    productos = [p for p in productos if p.comprar and not p.en_casa]
    ids = {p.id for p in productos}
    # Las alternativas (TM7, casera) son solo sugerencias: no entran en ninguna cesta.
    normales = [o for o in opciones if o.producto_id in ids and o.tienda not in tiendas_solo_ofertas
                and o.tipo not in ("tm7", "casera")]
    tiendas = sorted({o.tienda for o in normales})
    por_tienda: dict[str, dict[Modo, Cesta]] = {}
    for t in tiendas:
        agrupadas: dict[int, list[Opcion]] = defaultdict(list)
        for o in normales:
            if o.tienda == t:
                agrupadas[o.producto_id].append(o)
        por_tienda[t] = {m: _cesta(productos, agrupadas, m, vales) for m in MODOS}
    cercanas = [t for t in tiendas if t not in tiendas_con_coche]
    todas: dict[int, list[Opcion]] = defaultdict(list)
    for o in normales:
        if o.tienda not in tiendas_con_coche:  # la combinada son solo las tiendas cercanas
            todas[o.producto_id].append(o)
    combinada = {m: _cesta(productos, todas, m, vales) for m in MODOS}
    etiquetas: dict[str, list[str]] = {}
    for m in MODOS:
        cestas = {t: por_tienda[t][m] for t in cercanas}
        if cercanas:
            cestas["combinada"] = combinada[m]
        etiquetas.update(_etiquetar(cestas, m))
        for t in tiendas:  # las de coche no compiten con las cercanas: solo su valoración
            if t in tiendas_con_coche:
                media = por_tienda[t][m].valoracion_media
                etiquetas[f"{t}:{m}"] = ([] if media is None else
                                         [f"valoración {media:.1f}/10".replace(".", ",")])
    solo: dict[int, Opcion] = {}
    for o in opciones:
        if o.producto_id in ids and o.tienda in tiendas_solo_ofertas:
            if o.producto_id not in solo or o.coste.importe < solo[o.producto_id].coste.importe:
                solo[o.producto_id] = o
    return Cestas(por_tienda, combinada, etiquetas, list(solo.values()),
                  frozenset(t for t in tiendas if t in tiendas_con_coche), list(vales))
