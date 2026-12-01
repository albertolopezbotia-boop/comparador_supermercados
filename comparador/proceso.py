"""Proceso completo: lista -> tiendas -> emparejar -> fichas -> costes -> cestas -> página.

`ejecutar` no sabe nada del navegador (recibe las tiendas y, si hace falta, el
contexto), así que se prueba con tiendas falsas. `main` es el comando
`python -m comparador`.
"""

import argparse
import time
import tomllib
import webbrowser
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Callable

from comparador.almacen import Almacen
from comparador.cestas import (
    Opcion, _transformacion, cargar_recetas, cargar_transformaciones, construir_cestas,
    opciones_alternativas,
)
from comparador.costes import cargar_vida_util, coste_semana, vida_util_para
from comparador.emparejar import candidatos, normalizar
from comparador.lista import cargar_pesos, leer_lista
from comparador.modelo import Articulo, ProductoLista
from comparador.rutas import dir_datos
from comparador.salida import escribir_csv
from comparador.salud.open_food_facts import buscar_ingredientes_off_detalle
from comparador.salud.valorar import Valoracion, cargar_reglas, es_fresco, valorar
from comparador.tiendas.base import (
    LectorFichas, Pausador, Tienda, abrir_navegador, consultar,
)
from comparador.web.generar import Informe, generar_pagina

RAIZ = Path(__file__).resolve().parent.parent
DIR_CONFIG = RAIZ / "config"
DIR_SALIDAS = RAIZ / "salidas"
LISTA_DEFECTO = RAIZ / "lista.csv"
MAXIMO_CANDIDATOS = 5
MOTIVO_OFF = "ingredientes según Open Food Facts"


# --- Proceso sin navegador ------------------------------------------------------------

def _terminos(productos: list[ProductoLista], recetas: dict, transformaciones: list) -> list[str]:
    """Términos pedidos: producto, alternativa TM7 e ingredientes de recetas (con repetidos)."""
    terminos: list[str] = []
    for p in productos:
        terminos.append(p.producto)
        t = _transformacion(p, transformaciones)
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
        buscado[t] = representante.setdefault(normalizar(t), t)
    return buscado


class _Valorador:
    """Valoración de artículos con ingredientes de la ficha o, si falta, de Open Food Facts.

    Las fichas solo se piden cuando se valora un artículo (candidatos y artículos
    elegidos para las alternativas), una vez por artículo y ejecución.
    """

    def __init__(self, tiendas: dict[str, Tienda], lector: LectorFichas, almacen: Almacen,
                 reglas, buscar_off: Callable):
        self.tiendas = tiendas
        self.lector = lector
        self.almacen = almacen
        self.reglas = reglas
        self.buscar_off = buscar_off
        self._ingredientes: dict[tuple[str, str], tuple[str | None, bool]] = {}

    def _leer_ingredientes(self, articulo: Articulo) -> tuple[str | None, bool]:
        """(ingredientes, de_off)."""
        clave = (articulo.tienda, articulo.id_tienda)
        if clave not in self._ingredientes:
            tienda = self.tiendas.get(articulo.tienda)
            ficha = self.lector.leer(tienda, articulo) if tienda is not None else None
            ingredientes = ficha.ingredientes if ficha else None
            de_off = False
            if not ingredientes:
                ean = (ficha.ean if ficha else None) or articulo.ean
                ingredientes, fuente = self.buscar_off(ean, articulo.nombre, self.almacen)
                de_off = bool(ingredientes and fuente)
            self._ingredientes[clave] = (ingredientes, de_off)
        return self._ingredientes[clave]

    def valorar(self, articulo: Articulo, producto: ProductoLista) -> Valoracion:
        integral = "integral" in normalizar(producto.producto)
        if es_fresco(articulo, producto, self.reglas):
            return valorar(None, True, self.reglas, esperado_integral=integral)
        ingredientes, de_off = self._leer_ingredientes(articulo)
        v = valorar(ingredientes, False, self.reglas, esperado_integral=integral)
        if de_off and v.puntuacion is not None:
            v = Valoracion(v.puntuacion, v.nivel, [*v.motivos, MOTIVO_OFF])
        return v


def ejecutar(lista: Path, tiendas: list[Tienda], almacen: Almacen, ajustes: dict,
             refrescar: bool, *, contexto=None, buscar_off: Callable | None = None,
             dir_config: Path = DIR_CONFIG,
             progreso: Callable[[str], None] | None = print) -> Informe:
    """Todo el proceso sin navegador: devuelve el informe para la página y el CSV.

    `buscar_off(ean, nombre, almacen) -> (ingredientes, fuente)` permite sustituir
    Open Food Facts en los tests; `progreso` recibe líneas de texto para mostrar.
    """
    avisar = progreso or (lambda texto: None)
    buscar_off = buscar_off or buscar_ingredientes_off_detalle
    pesos = cargar_pesos(dir_config / "pesos_medios.csv")
    reglas = cargar_reglas(dir_config / "penalizaciones.yaml")
    reglas_vida = cargar_vida_util(dir_config / "vida_util.csv")
    recetas = cargar_recetas(dir_config / "recetas.yaml")
    transformaciones = cargar_transformaciones(dir_config / "transformaciones.csv")

    todos = leer_lista(lista, pesos)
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

    por_termino: dict[str, list[Articulo]] = {
        pedido: [a for t in tiendas for a in consulta.articulos.get((t.nombre, real), [])]
        for pedido, real in buscado.items()}
    opciones: list[Opcion] = []
    for i, p in enumerate(productos, start=1):
        avisar(f"Fichas y costes de «{p.producto}» ({i}/{len(productos)})")
        vida = vida_util_para(p.seccion, None, p.producto, reglas_vida)
        for t in tiendas:
            articulos = [a for a in consulta.articulos.get((t.nombre, buscado[p.producto]), [])
                         if a.disponible]
            for a, _, revisar in candidatos(p, articulos, maximo=MAXIMO_CANDIDATOS):
                coste = coste_semana(
                    p.cantidad, a, vida_util_para(p.seccion, a.categoria, a.nombre, reglas_vida),
                    pesos, unidad_lista=p.unidad_lista)
                if revisar and not coste.revisar:
                    coste = replace(coste, revisar=True)
                opciones.append(Opcion(p.id, t.nombre, a, "normal", coste,
                                       valorador.valorar(a, p)))
        opciones += opciones_alternativas(
            p, por_termino, recetas, transformaciones, pesos, vida,
            valorar_articulo=lambda a, p=p: valorador.valorar(a, p))

    solo_ofertas = {t.nombre for t in tiendas if getattr(t, "solo_ofertas", False)}
    cestas = construir_cestas(productos, opciones, tiendas_solo_ofertas=solo_ofertas)
    con_opcion = {o.producto_id for o in opciones if o.tienda not in solo_ofertas}
    antiguos = {(tienda, a.id_tienda) for (tienda, termino) in consulta.antiguos
                for a in consulta.articulos.get((tienda, termino), [])}
    return Informe(
        fecha=date.today().isoformat(), tiendas=[t.nombre for t in tiendas],
        fallidas=dict(consulta.fallidas), productos=productos, opciones=opciones,
        cestas=cestas, no_encontrados=[p.id for p in productos if p.id not in con_opcion],
        basicos=basicos, avisos=list(consulta.avisos), articulos_antiguos=antiguos,
    )


def escribir_salidas(informe: Informe, directorio: Path) -> tuple[Path, Path]:
    """Escribe comparador_AAAA-MM-DD.html y resultado_AAAA-MM-DD.csv en `directorio`."""
    directorio = Path(directorio)
    directorio.mkdir(parents=True, exist_ok=True)
    html = generar_pagina(informe, directorio / f"comparador_{informe.fecha}.html")
    csv = escribir_csv(informe, directorio / f"resultado_{informe.fecha}.csv")
    return html, csv


# --- Comando --------------------------------------------------------------------------

def _tiendas_disponibles() -> dict[str, type]:
    from comparador.tiendas.condis import Condis
    from comparador.tiendas.dia import Dia
    from comparador.tiendas.lidl import Lidl
    return {"dia": Dia, "lidl": Lidl, "condis": Condis}


def crear_tiendas(nombres: list[str]) -> list[Tienda]:
    clases = _tiendas_disponibles()
    return [clases[n]() for n in nombres]


def cargar_ajustes() -> dict:
    with open(DIR_CONFIG / "ajustes.toml", "rb") as f:
        return tomllib.load(f)


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m comparador",
        description="Compara la lista de la compra en Dia, Lidl y Condis y genera la página.")
    parser.add_argument("--lista", type=Path, default=LISTA_DEFECTO,
                        help="lista de la compra en CSV (por defecto, lista.csv)")
    parser.add_argument("--refrescar", action="store_true",
                        help="no usar la caché de precios ni de fichas")
    parser.add_argument("--tiendas", help="tiendas separadas por comas (p. ej. dia,lidl,condis)")
    parser.add_argument("--sin-abrir", action="store_true",
                        help="no abrir la página al terminar")
    return parser.parse_args(argv)


def _minutos(segundos: float) -> str:
    m, s = divmod(round(segundos), 60)
    return f"{m} min {s} s" if m else f"{s} s"


def main(argv: list[str] | None = None) -> int:
    """0 si se generó la página; 1 si no se pudo leer la lista o no funcionó ninguna tienda."""
    inicio = time.monotonic()
    args = _argumentos(argv)
    ajustes = cargar_ajustes()
    nombres = ([n.strip().lower() for n in args.tiendas.split(",") if n.strip()]
               if args.tiendas else list(ajustes.get("tiendas", [])))
    desconocidas = [n for n in nombres if n not in _tiendas_disponibles()]
    if desconocidas or not nombres:
        print(f"Tiendas desconocidas: {', '.join(desconocidas) or '(ninguna indicada)'}. "
              f"Disponibles: {', '.join(_tiendas_disponibles())}.")
        return 2
    try:
        leer_lista(args.lista, cargar_pesos(DIR_CONFIG / "pesos_medios.csv"))
    except (OSError, ValueError, KeyError) as exc:
        print(f"No se pudo leer la lista {args.lista}: {exc}")
        return 1

    datos = dir_datos()
    almacen = Almacen(datos / "comparador.sqlite")
    try:
        tiendas = crear_tiendas(nombres)
        with abrir_navegador(datos / "perfil") as contexto:
            informe = ejecutar(args.lista, tiendas, almacen, ajustes, args.refrescar,
                               contexto=contexto)
    finally:
        almacen.cerrar()

    html, csv = escribir_salidas(informe, DIR_SALIDAS)
    if not args.sin_abrir:
        webbrowser.open(html.resolve().as_uri())

    bien = [t for t in informe.tiendas if t not in informe.fallidas]
    print()
    print(f"Página: {html}")
    print(f"CSV: {csv}")
    print(f"Tiendas consultadas: {', '.join(bien) or 'ninguna'}")
    for tienda, motivo in informe.fallidas.items():
        print(f"Tienda fallida: {tienda} ({motivo})")
    nombres_prod = {p.id: p.producto for p in informe.productos}
    if informe.no_encontrados:
        print("Sin encontrar: " + ", ".join(nombres_prod[i] for i in informe.no_encontrados))
    if informe.avisos:
        print(f"Avisos ({len(informe.avisos)}):")
        for aviso in informe.avisos:
            print(f"  - {aviso}")
    print(f"Tiempo total: {_minutos(time.monotonic() - inicio)}")
    return 0 if bien else 1
