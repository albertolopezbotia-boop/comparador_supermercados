"""Proceso completo: lista -> tiendas -> emparejar -> fichas -> costes -> cestas -> página.

`ejecutar` no sabe nada del navegador (recibe las tiendas y, si hace falta, el
contexto), así que se prueba con tiendas falsas. `main` es el comando
`python -m comparador`.
"""

import argparse
import re
import sys
import time
import tomllib
import webbrowser
from contextlib import ExitStack
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from comparador.alertas import Alerta, detectar, resumen_habituales, semanas_minimo
from comparador.almacen import Almacen
from comparador.cestas import (
    MODOS, Opcion, cargar_recetas, cargar_transformaciones, construir_cestas, opciones_alternativas,
    transformacion_para,
)
from comparador.cupones import (
    Cupon, EstadoCupon, normalizar_nombre, cargar_cupones, casa_con, crear_si_falta, motivo_no_vigente,
)
from comparador.costes import cargar_vida_util, coste_semana, vida_util_para
from comparador.emparejar import candidatos, normalizar
from comparador.historico import ids_texto
from comparador.lista import cargar_pesos, crear_lista_si_falta, leer_lista, marcar_en_casa
from comparador.modelo import Articulo, ProductoLista
from comparador.rutas import dir_datos
from comparador.salida import escribir_csv
from comparador.salud.open_food_facts import _http_urllib, buscar_ingredientes_off_detalle
from comparador.salud.valorar import Valoracion, cargar_reglas, es_fresco, valorar
from comparador.tiendas.base import (
    LectorFichas, Pausador, Tienda, abrir_navegador, consultar,
)
from comparador.web.generar import Informe, generar_pagina
from comparador.web.movil import generar_lista_movil

RAIZ = Path(__file__).resolve().parent.parent
DIR_CONFIG = RAIZ / "config"
DIR_SALIDAS = RAIZ / "salidas"
LISTA_DEFECTO = RAIZ / "lista.csv"
CUPONES_DEFECTO = RAIZ / "cupones.csv"
FICHAS_POR_PRODUCTO = 3  # candidatos por producto y tienda con ficha de la web
MOTIVO_OFF = "ingredientes según Open Food Facts"


# --- Proceso sin navegador ------------------------------------------------------------

def _eur_es(x: float) -> str:
    return f"{x:.2f}".replace(".", ",") + " €"


class _Cupones:
    """Cupones manuales de una ejecución: elige el mejor por artículo y lleva su estado."""

    def __init__(self, cupones: list[Cupon], ahora: datetime, consultadas: list[str],
                 fallidas: dict, nombres_lista: list[str]):
        self.estados = {c.linea: EstadoCupon(c) for c in cupones}
        self.vigentes: list[Cupon] = []
        self.casan: set[int] = set()
        self.motivos: dict[int, list[str]] = {c.linea: [] for c in cupones}
        self.consultadas, self.fallidas = consultadas, fallidas
        self.lista = {normalizar_nombre(n) for n in nombres_lista}
        for c in cupones:
            motivo = motivo_no_vigente(c, ahora.date())
            if motivo:
                self.estados[c.linea].motivo = motivo
            else:
                self.vigentes.append(c)

    def coste(self, tienda: str, p: ProductoLista, a: Articulo, calcular):
        """(coste, cupón candidato): `calcular(cupon | None)` da el Coste con ese cupón."""
        cands = [c for c in self.vigentes if c.tipo != "importe_fijo"
                 and casa_con(c, tienda, p.producto, a.nombre, a.marca)]
        if not cands:
            return calcular(None), None
        res = [(c, calcular(c)) for c in cands]
        self.casan.update(c.linea for c in cands)
        aplicados = [(c, r) for c, r in res if r.cupon]
        if not aplicados:
            for c, r in res:
                self.motivos[c.linea].append(r.cupon_motivo)
            return res[0][1], res[0][0]
        mejor, coste = min(aplicados, key=lambda x: x[1].importe)
        for c, _ in aplicados:
            if c is not mejor:
                self.motivos[c.linea].append(f"otro cupón ahorra más en «{a.nombre}»")
        return coste, mejor

    def vales(self) -> list[Cupon]:
        return [c for c in self.vigentes if c.tipo == "importe_fijo"]

    def cerrar(self, cestas, solo_ofertas: set[str]) -> list[EstadoCupon]:
        """Estados finales, en el orden del fichero (decide también los vales de cesta)."""
        usados = self._usados(cestas)
        for e in self.estados.values():
            c = e.cupon
            tienda = c.tienda.capitalize()
            if e.motivo:  # ya fuera de vigencia
                continue
            if c.tipo == "importe_fijo":
                self._vale(e, cestas, solo_ofertas)
            elif usados.get(c.linea):
                e.articulos = list(usados[c.linea].values())
                e.aplicado = True
            elif c.linea in self.casan:
                e.motivo = next((m for m in self.motivos[c.linea] if m),
                                "ninguna cesta usa un artículo con este cupón")
            elif c.tienda not in self.consultadas:
                e.motivo = f"{tienda} no se ha consultado en esta ejecución"
            elif c.tienda in self.fallidas:
                e.motivo = f"{tienda} ha fallado en esta ejecución"
            elif normalizar_nombre(c.producto) not in self.lista:
                e.motivo = f"el producto «{c.producto}» no está en lista.csv"
            else:
                texto = f" y el texto «{c.articulo}»" if c.articulo else ""
                e.motivo = f"ningún artículo de {tienda} casa con el producto{texto}"
        return list(self.estados.values())

    @staticmethod
    def _usados(cestas) -> dict[int, dict[tuple, str]]:
        """Cupón (línea) -> {(tienda, artículo): texto} de los artículos que llevan alguna cesta."""
        lineas = list(cestas.ofertas_solo)
        for modos in (*cestas.por_tienda.values(), cestas.combinada):
            for m in MODOS:
                lineas += modos[m].lineas
        usados: dict[int, dict[tuple, str]] = {}
        for o in lineas:
            if o.coste.cupon is None or o.cupon is None:
                continue
            c = o.coste
            texto = (f"{o.articulo.nombre} (−{_eur_es(c.descuento_cupon)})"
                     if c.cupon_mas_hoy is None else
                     f"{o.articulo.nombre} (compras {c.envases}, "
                     f"{'+' if c.cupon_mas_hoy >= 0 else '−'}{_eur_es(abs(c.cupon_mas_hoy))} hoy, "
                     f"ahorras {_eur_es(c.descuento_cupon)} a medio plazo)")
            usados.setdefault(o.cupon.linea, {})[(o.tienda, o.articulo.id_tienda)] = texto
        return usados

    def _vale(self, e: EstadoCupon, cestas, solo_ofertas: set[str]) -> None:
        c, tienda = e.cupon, e.cupon.tienda.capitalize()
        if c.tienda in solo_ofertas:
            e.info = True
            e.motivo = f"{tienda} no tiene cesta: se muestra solo como información"
        elif c.tienda not in cestas.por_tienda:
            e.motivo = (f"{tienda} ha fallado en esta ejecución" if c.tienda in self.fallidas
                        else f"{tienda} no se ha consultado en esta ejecución")
        elif any(v.linea == c.linea
                 for m in MODOS for v in cestas.por_tienda[c.tienda][m].cupones_vale):
            e.aplicado = True
        else:
            sub = sum(o.coste.importe for o in cestas.por_tienda[c.tienda]["barata"].lineas)
            e.motivo = (f"no se llega al mínimo de {_eur_es(c.minimo or 0)} "
                        f"(la cesta de {tienda} lleva {_eur_es(sub)})")


def _terminos(productos: list[ProductoLista], recetas: dict, transformaciones: list) -> list[str]:
    """Términos pedidos: producto, alternativa TM7 e ingredientes de recetas (con repetidos)."""
    terminos: list[str] = []
    for p in productos:
        terminos.append(p.producto)
        t = transformacion_para(p, transformaciones)
        tm7 = p.alternativa_tm7 or (t.alternativa if t else None)
        if tm7:
            terminos.append(tm7)
    for p in productos:
        nombre = p.producto.lower()
        for clave, receta in recetas.items():
            if clave.lower() in nombre and receta["unidad"] == p.cantidad.unidad:
                terminos += [ing["termino"] for ing in receta["ingredientes"]]
    return terminos


def _sin_repetir(terminos: list[str]) -> dict[str, str]:
    """Término pedido -> término que se busca (el primero con el mismo texto normalizado)."""
    representante: dict[str, str] = {}
    buscado: dict[str, str] = {}
    for t in terminos:
        # «0 %» -> «0%»: con el espacio, las búsquedas de las tiendas no encuentran nada
        buscado[t] = representante.setdefault(normalizar(t), re.sub(r"(\d)\s+%", r"\1%", t))
    return buscado


@dataclass
class Estadisticas:
    """Recuento de la ejecución para el resumen final."""
    busquedas_cache: int = 0
    busquedas_red: int = 0
    fichas_cache: int = 0
    fichas_red: int = 0
    llamadas_off: int = 0

    @property
    def primera_ejecucion(self) -> bool:
        """Se han leído fichas de la web: la ejecución tarda más que con la caché llena."""
        return self.fichas_red > 0


class _Valorador:
    """Valoración de artículos con ingredientes de la ficha o, si falta, de Open Food Facts.

    Con `red=False` solo se usa la caché de fichas (sin web ni OFF). Se lee como
    mucho una vez por artículo y ejecución (o dos, si primero fue solo de caché).
    En las tiendas de solo ofertas (Lidl, sin ingredientes en su web) no se pide la
    ficha si el artículo ya trae EAN: se va directamente a Open Food Facts.
    """

    def __init__(self, tiendas: dict[str, Tienda], lector: LectorFichas, almacen: Almacen,
                 reglas, buscar_off: Callable):
        self.tiendas = tiendas
        self.lector = lector
        self.almacen = almacen
        self.reglas = reglas
        self.buscar_off = buscar_off
        self._ingredientes: dict[tuple[str, str], tuple[str | None, bool, bool]] = {}

    def _leer_ingredientes(self, articulo: Articulo, red: bool) -> tuple[str | None, bool]:
        """(ingredientes, de_off)."""
        clave = (articulo.tienda, articulo.id_tienda)
        previo = self._ingredientes.get(clave)
        if previo is not None and (previo[2] or not red):
            return previo[0], previo[1]
        tienda = self.tiendas.get(articulo.tienda)
        ficha = None
        solo_ofertas = getattr(tienda, "solo_ofertas", False)
        if tienda is not None and not (solo_ofertas and articulo.ean):
            ficha = self.lector.leer(tienda, articulo, red=red)
        ingredientes = ficha.ingredientes if ficha else None
        de_off = False
        if not ingredientes and red:
            ean = (ficha.ean if ficha else None) or articulo.ean
            ingredientes, fuente = self.buscar_off(ean, articulo.nombre, self.almacen)
            de_off = bool(ingredientes and fuente)
        self._ingredientes[clave] = (ingredientes, de_off, red)
        return ingredientes, de_off

    def valorar(self, articulo: Articulo, producto: ProductoLista, red: bool = True) -> Valoracion:
        integral = "integral" in normalizar(producto.producto)
        if es_fresco(articulo, producto, self.reglas):
            return valorar(None, True, self.reglas, esperado_integral=integral)
        ingredientes, de_off = self._leer_ingredientes(articulo, red)
        v = valorar(ingredientes, False, self.reglas, esperado_integral=integral)
        if de_off and v.puntuacion is not None:
            v = Valoracion(v.puntuacion, v.nivel, [*v.motivos, MOTIVO_OFF])
        return v


def _off_contado(buscar_off: Callable | None, estadisticas: Estadisticas) -> Callable:
    """Envuelve la búsqueda en OFF para contar llamadas.

    Con la real se cuentan las peticiones HTTP (las respuestas en caché no cuentan);
    con una inyectada (tests), cada llamada.
    """
    if buscar_off is not None:
        def contada(ean, nombre, almacen):
            estadisticas.llamadas_off += 1
            return buscar_off(ean, nombre, almacen)
        return contada

    def http(url, cabeceras, timeout):
        estadisticas.llamadas_off += 1
        return _http_urllib(url, cabeceras, timeout)

    return lambda ean, nombre, almacen: buscar_ingredientes_off_detalle(
        ean, nombre, almacen, http)


def ejecutar(lista: Path, tiendas: list[Tienda], almacen: Almacen, ajustes: dict,
             refrescar: bool, *, contexto=None, buscar_off: Callable | None = None,
             dir_config: Path = DIR_CONFIG,
             progreso: Callable[[str], None] | None = print,
             estadisticas: Estadisticas | None = None,
             ahora: datetime | None = None,
             en_casa: list[str] | None = None,
             conjunto_habitual: bool = True,
             cupones: Path | None = None) -> Informe:
    """Todo el proceso sin navegador: devuelve el informe para la página y el CSV.

    `buscar_off(ean, nombre, almacen) -> (ingredientes, fuente)` permite sustituir
    Open Food Facts en los tests; `progreso` recibe líneas de texto para mostrar;
    `estadisticas`, si se da, se rellena con los recuentos de la ejecución;
    `ahora` inyecta el reloj (por defecto, la hora actual); `en_casa` marca productos
    como «ya los tengo» solo en esta ejecución (se buscan, pero no entran en las cestas);
    `conjunto_habitual=False` (tiendas distintas de las de ajustes.toml) marca la ejecución
    como no comparable con las semanas anteriores; `cupones` es el cupones.csv (None: sin
    cupones manuales). Los totales se guardan con `guardar_totales`.
    """
    ahora = ahora or datetime.now()
    est = estadisticas if estadisticas is not None else Estadisticas()
    avisar = progreso or (lambda texto: None)
    buscar_off = _off_contado(buscar_off, est)
    pesos = cargar_pesos(dir_config / "pesos_medios.csv")
    reglas = cargar_reglas(dir_config / "penalizaciones.yaml")
    reglas_vida = cargar_vida_util(dir_config / "vida_util.csv")
    recetas = cargar_recetas(dir_config / "recetas.yaml")
    transformaciones = cargar_transformaciones(dir_config / "transformaciones.csv")
    fichas_por_producto = int(ajustes.get("fichas_por_producto", FICHAS_POR_PRODUCTO))
    maximo = ajustes.get("maximo_candidatos")  # None: el valor de config/sinonimos.yaml

    avisos_en_casa: list[str] = []
    todos = leer_lista(lista, pesos, avisos_en_casa)
    if en_casa:
        todos, desconocidos = marcar_en_casa(todos, en_casa)
        avisos_en_casa += [f"--en-casa: «{n}» no está en la lista; se ignora."
                          for n in desconocidos]
    for aviso in avisos_en_casa:
        avisar(aviso)
    lista_cupones, avisos_cupones = cargar_cupones(cupones) if cupones else ([], [])
    if cupones and not Path(cupones).exists():
        avisos_cupones.append(f"El fichero de cupones {cupones} no existe: se sigue sin cupones.")
    productos = [p for p in todos if p.comprar]
    basicos = [p for p in todos if not p.comprar]

    pausador = Pausador(ajustes.get("pausa_min", 1.5), ajustes.get("pausa_max", 3.0))
    espera = ajustes.get("espera_verificacion_s", 120)
    buscado = _sin_repetir(_terminos(productos, recetas, transformaciones))
    terminos = list(dict.fromkeys(buscado.values()))
    avisar(f"Consultando {len(terminos)} términos en {len(tiendas)} tiendas...")
    consulta = consultar(tiendas, terminos, almacen, refrescar, contexto,
                         max_horas=ajustes.get("cache_precios_horas", 12), pausador=pausador,
                         espera_verificacion_s=espera, progreso=progreso)
    for nombre, motivo in consulta.fallidas.items():
        avisar(f"La tienda {nombre} ha fallado: {motivo}")

    lector = LectorFichas(consulta, almacen, contexto,
                          max_dias=ajustes.get("cache_salud_dias", 30), refrescar=refrescar,
                          pausador=pausador, espera_verificacion_s=espera)
    valorador = _Valorador({t.nombre: t for t in tiendas}, lector, almacen, reglas, buscar_off)
    solo_ofertas = {t.nombre for t in tiendas if getattr(t, "solo_ofertas", False)}
    con_coche = {t.nombre for t in tiendas if getattr(t, "con_coche", False)}

    por_termino: dict[str, list[Articulo]] = {
        pedido: [a for t in tiendas for a in consulta.articulos.get((t.nombre, real), [])]
        for pedido, real in buscado.items()}
    antiguos = {(tienda, a.id_tienda) for (tienda, termino) in consulta.antiguos
                for a in consulta.articulos.get((tienda, termino), [])}
    manuales = _Cupones(lista_cupones, ahora, [t.nombre for t in tiendas], consulta.fallidas,
                        [p.producto for p in todos])
    alertas: dict[tuple[str, str], list[Alerta]] = {}
    opciones: list[Opcion] = []
    for i, p in enumerate(productos, start=1):
        avisar(f"Fichas y costes de «{p.producto}» ({i}/{len(productos)})")
        vida = vida_util_para(p.seccion, None, p.producto, reglas_vida)
        for t in tiendas:
            articulos = [a for a in consulta.articulos.get((t.nombre, buscado[p.producto]), [])
                         if a.disponible]
            elegidos = candidatos(p, articulos, maximo=maximo)
            for a, _, _ in elegidos:  # alertas solo de candidatos, no de cada resultado
                clave = (t.nombre, a.id_tienda)
                if clave in alertas or clave in antiguos:  # un precio antiguo no es de hoy
                    continue
                historial = almacen.historial_precio(
                    t.nombre, a.id_tienda, ahora - timedelta(weeks=semanas_minimo(ajustes)), ahora)
                encontradas = detectar(historial, a.precio, ahora, ajustes, tienda=t.nombre,
                                       id_tienda=a.id_tienda, en_oferta_hoy=a.en_oferta)
                if encontradas:
                    alertas[clave] = encontradas
            costes, usados = [], []
            for n, (a, _, revisar) in enumerate(elegidos):
                vida_a = vida_util_para(p.seccion, a.categoria, a.nombre, reglas_vida)
                coste, usado = manuales.coste(
                    t.nombre, p, a, lambda cup, a=a, vida_a=vida_a: coste_semana(
                        p.cantidad, a, vida_a, pesos, unidad_lista=p.unidad_lista, cupon=cup))
                if revisar and not coste.revisar:  # todo candidato que necesitó revisión
                    coste = replace(coste, revisar=True)
                costes.append(coste)
                usados.append(usado)
            if t.nombre in solo_ofertas:
                # solo el más barato puede salir en «Ofertas de Lidl»
                con_red = ({min(range(len(costes)), key=lambda k: costes[k].importe)}
                           if costes else set())
            else:
                con_red = set(range(min(fichas_por_producto, len(costes))))
            for n, ((a, _, dudoso), coste, usado) in enumerate(zip(elegidos, costes, usados)):
                opciones.append(Opcion(p.id, t.nombre, a, "normal", coste,
                                       valorador.valorar(a, p, red=n in con_red),
                                       revisar_emparejado=dudoso, cupon=usado))
        opciones += opciones_alternativas(
            p, por_termino, recetas, transformaciones, pesos, vida,
            valorar_articulo=lambda a, p=p: valorador.valorar(a, p))

    est.busquedas_cache += consulta.busquedas_cache
    est.busquedas_red += consulta.busquedas_red
    est.fichas_cache += lector.fichas_cache
    est.fichas_red += lector.fichas_red
    cestas = construir_cestas(productos, opciones, tiendas_solo_ofertas=solo_ofertas,
                              tiendas_con_coche=con_coche, vales=manuales.vales())
    con_opcion = {o.producto_id for o in opciones if o.tienda not in solo_ofertas}
    historial, fiables = _leer_historial(cestas, almacen, ahora.date().isoformat(), antiguos,
                                         consulta.fallidas, conjunto_habitual)
    return Informe(
        fecha=ahora.date().isoformat(), tiendas=[t.nombre for t in tiendas],
        fallidas=dict(consulta.fallidas), productos=productos, opciones=opciones,
        cestas=cestas, no_encontrados=[p.id for p in productos if p.id not in con_opcion],
        basicos=basicos, avisos=list(consulta.avisos) + avisos_en_casa + avisos_cupones, articulos_antiguos=antiguos,
        alertas=alertas, historial_cestas=historial, cestas_fiables=fiables,
        cupones=manuales.cerrar(cestas, solo_ofertas),
    )


def _clave_modo(clave: str, modo: str) -> str:
    return f"{clave}:{modo}"


def _cesta_de(cestas, clave: str, modo: str):
    origen = cestas.combinada if clave == "combinada" else cestas.por_tienda.get(clave, {})
    return origen.get(modo)


def _leer_historial(cestas, almacen: Almacen, fecha: str, antiguos: set, fallidas: dict,
                    conjunto_habitual: bool) -> tuple[dict, dict]:
    """(totales anteriores, si el total de hoy es comparable) por cesta elegible con líneas.

    Es comparable solo si no ha fallado ninguna tienda, la cesta no usa precios antiguos y
    las tiendas son las habituales (sin `--tiendas`).
    """
    historial: dict[str, list] = {}
    fiables: dict[str, bool] = {}
    for clave, _ in cestas.elegibles():
        for modo in MODOS:
            cesta = _cesta_de(cestas, clave, modo)
            if cesta is None or not cesta.lineas:  # sin nada comprable el total no dice nada
                continue
            k = _clave_modo(clave, modo)
            historial[k] = almacen.totales_anteriores(clave, modo, fecha)
            fiables[k] = (not fallidas and conjunto_habitual and not any(
                (o.tienda, o.articulo.id_tienda) in antiguos for o in cesta.lineas))
    return historial, fiables


def guardar_totales(informe: Informe, almacen: Almacen) -> None:
    """Guarda el total de hoy de cada cesta (el del mismo día se reemplaza, salvo que una
    ejecución no fiable pise a una fiable). Se llama cuando las salidas ya están escritas."""
    for k, fiable in informe.cestas_fiables.items():
        clave, modo = k.split(":")
        cesta = _cesta_de(informe.cestas, clave, modo)
        if cesta is not None:
            almacen.guardar_total_cesta(
                informe.fecha, clave, modo, cesta.total,
                ids_texto(o.producto_id for o in cesta.lineas), fiable=fiable)


def escribir_salidas(informe: Informe, directorio: Path,
                     dir_config: Path = DIR_CONFIG) -> tuple[Path, Path]:
    """Escribe comparador_, lista_movil_ (.html) y resultado_ (.csv) con la fecha AAAA-MM-DD en `directorio`."""
    directorio = Path(directorio)
    directorio.mkdir(parents=True, exist_ok=True)
    html = generar_pagina(informe, directorio / f"comparador_{informe.fecha}.html",
                           dir_config=dir_config)
    generar_lista_movil(informe, directorio / f"lista_movil_{informe.fecha}.html")
    csv = escribir_csv(informe, directorio / f"resultado_{informe.fecha}.csv")
    return html, csv


# --- Comando --------------------------------------------------------------------------

def _tiendas_disponibles() -> dict[str, type]:
    from comparador.tiendas.condis import Condis
    from comparador.tiendas.dia import Dia
    from comparador.tiendas.lidl import Lidl
    from comparador.tiendas.mercadona import Mercadona
    return {"dia": Dia, "lidl": Lidl, "condis": Condis, "mercadona": Mercadona}


def crear_tiendas(nombres: list[str]) -> list[Tienda]:
    clases = _tiendas_disponibles()
    return [clases[n]() for n in nombres]


def cargar_ajustes() -> dict:
    with open(DIR_CONFIG / "ajustes.toml", "rb") as f:
        return tomllib.load(f)


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m comparador",
        description="Compara la lista de la compra en Dia, Lidl, Condis (y Mercadona con "
                    "--con-coche) y genera la página.")
    parser.add_argument("--lista", type=Path, default=LISTA_DEFECTO,
                        help="lista de la compra en CSV (por defecto, lista.csv; si no existe se crea copiando lista.ejemplo.csv)")
    parser.add_argument("--cupones", type=Path, default=None,
                        help="cupones y descuentos apuntados a mano, en CSV (por defecto, "
                             "cupones.csv; se crea con ejemplos la primera vez)")
    parser.add_argument("--refrescar", action="store_true",
                        help="no usar la caché de precios ni de fichas")
    parser.add_argument("--tiendas", help="tiendas separadas por comas (p. ej. dia,lidl,condis)")
    parser.add_argument("--con-coche", action="store_true",
                        help="incluir también las tiendas «con coche» de ajustes.toml (Mercadona)")
    parser.add_argument("--en-casa", help="productos que ya tienes en casa, separados por comas "
                        "(solo esta ejecución): se buscan pero no entran en las cestas")
    parser.add_argument("--sin-abrir", action="store_true",
                        help="no abrir la página al terminar")
    return parser.parse_args(argv)


def _minutos(segundos: float) -> str:
    m, s = divmod(round(segundos), 60)
    return f"{m} min {s} s" if m else f"{s} s"


def _eur(x: float) -> str:
    return f"{x:.2f}".replace(".", ",") + " €"


def _resumen(informe: Informe, tiendas: list[Tienda], html: Path, csv: Path,
             est: Estadisticas, segundos: float) -> list[str]:
    lineas = ["", f"Página: {html}", f"CSV: {csv}"]
    bien = [t.nombre for t in tiendas if t.nombre not in informe.fallidas]
    lineas.append(f"Tiendas consultadas: {', '.join(bien) or 'ninguna'}")
    for tienda, motivo in informe.fallidas.items():
        lineas.append(f"Tienda fallida: {tienda} ({motivo})")
    nombres_prod = {p.id: p.producto for p in informe.productos}
    if informe.no_encontrados:
        lineas.append("Sin encontrar: "
                      + ", ".join(nombres_prod[i] for i in informe.no_encontrados))
    if informe.avisos:
        lineas.append(f"Avisos ({len(informe.avisos)}):")
        lineas += [f"  - {aviso}" for aviso in informe.avisos]
    bajadas = resumen_habituales(informe)
    if bajadas:
        lineas.append(f"Bajadas de tus habituales ({len(bajadas)}), las {min(5, len(bajadas))} "
                      "que más ahorran:")
        for b in bajadas[:5]:
            extra = " (en oferta)" if b.en_oferta else ""
            lineas.append(f"  · {b.tienda}: {b.articulo}: {_eur(b.precio_anterior)} -> "
                          f"{_eur(b.precio)} ({b.variacion_pct:.0f} %){extra}")
    lineas.append(f"Búsquedas: {est.busquedas_cache} en caché, {est.busquedas_red} en la web")
    lineas.append(f"Fichas: {est.fichas_cache} en caché, {est.fichas_red} en la web")
    lineas.append(f"Consultas a Open Food Facts: {est.llamadas_off}")
    tiempo = f"Tiempo total: {_minutos(segundos)}"
    if est.primera_ejecucion:
        tiempo += " (primera ejecución: se han leído fichas nuevas de la web, por eso tarda más)"
    lineas.append(tiempo)
    return lineas


def consola_tolerante() -> None:
    """Que imprimir «−», «€» u otros no lance UnicodeEncodeError en una consola cp1252/cp850."""
    for flujo in (sys.stdout, sys.stderr):
        reconfigurar = getattr(flujo, "reconfigure", None)
        if reconfigurar is None:
            continue
        try:
            reconfigurar(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            try:
                reconfigurar(errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: list[str] | None = None,
         al_terminar: Callable[[Informe, Path], None] | None = None) -> int:
    """0 si se generó la página con al menos una tienda con cesta (no solo ofertas).

    1 si no se pueden leer los ajustes o la lista, si no arranca el navegador o si
    no funcionó ninguna tienda con cesta (la página se escribe igualmente);
    2 si se piden tiendas desconocidas.

    `al_terminar(informe, ruta_html)`, si se da, se llama al escribir la página
    (lo usa la tarea semanal para el aviso).
    """
    consola_tolerante()
    inicio = time.monotonic()
    args = _argumentos(argv)
    try:
        ajustes = cargar_ajustes()
    except (OSError, tomllib.TOMLDecodeError) as exc:
        print(f"No se pudieron leer los ajustes (config/ajustes.toml): {exc}")
        return 1
    nombres = ([n.strip().lower() for n in args.tiendas.split(",") if n.strip()]
               if args.tiendas else list(ajustes.get("tiendas", [])))
    if args.con_coche or ajustes.get("incluir_con_coche", False):
        nombres += [n for n in ajustes.get("con_coche", []) if n not in nombres]
    desconocidas = [n for n in nombres if n not in _tiendas_disponibles()]
    if desconocidas or not nombres:
        print(f"Tiendas desconocidas: {', '.join(desconocidas) or '(ninguna indicada)'}. "
              f"Disponibles: {', '.join(_tiendas_disponibles())}.")
        return 2
    if args.lista == LISTA_DEFECTO and crear_lista_si_falta(LISTA_DEFECTO):
        print(f"No había lista.csv: se ha creado {LISTA_DEFECTO} copiando lista.ejemplo.csv. "
              "Edítala con tu compra de la semana.")
    try:
        leer_lista(args.lista, cargar_pesos(DIR_CONFIG / "pesos_medios.csv"))
    except (OSError, ValueError, KeyError) as exc:
        print(f"No se pudo leer la lista {args.lista}: {exc}")
        return 1

    cupones = args.cupones or CUPONES_DEFECTO
    if args.cupones is None:
        crear_si_falta(cupones)
    datos = dir_datos()
    almacen = Almacen(datos / "comparador.sqlite")
    est = Estadisticas()
    tiendas = crear_tiendas(nombres)
    informe = salidas = None
    try:
        with ExitStack() as pila:
            try:
                contexto = pila.enter_context(abrir_navegador(datos / "perfil"))
            except Exception as exc:
                print(f"No se pudo abrir el navegador: {exc}")
                return 1
            informe = ejecutar(args.lista, tiendas, almacen, ajustes, args.refrescar,
                               contexto=contexto, estadisticas=est,
                               conjunto_habitual=not args.tiendas, cupones=cupones,
                               en_casa=[n for n in (args.en_casa or "").split(",") if n.strip()])
            # Se escribe antes de cerrar el navegador: un fallo al cerrar no la pierde.
            salidas = escribir_salidas(informe, DIR_SALIDAS)
            guardar_totales(informe, almacen)  # solo con las salidas ya escritas
    except Exception as exc:
        if salidas is None:
            raise
        print(f"Aviso: error al cerrar el navegador: {exc}")
    finally:
        almacen.cerrar()

    html, csv = salidas
    if al_terminar is not None:
        al_terminar(informe, html)
    if not args.sin_abrir:
        webbrowser.open(html.resolve().as_uri())
    for linea in _resumen(informe, tiendas, html, csv, est, time.monotonic() - inicio):
        print(linea)
    con_cesta = [t.nombre for t in tiendas if not getattr(t, "solo_ofertas", False)
                 and t.nombre not in informe.fallidas]
    if not con_cesta:
        pedidas = [t.nombre.capitalize() for t in tiendas
                   if not getattr(t, "solo_ofertas", False)]
        print(f"No ha funcionado ninguna tienda con cesta ({' o '.join(pedidas)}): "
              "la página solo tiene datos antiguos u ofertas.")
        return 1
    return 0
