"""Base de tiendas: protocolo, pausas, navegador y consulta con aislamiento de fallos."""

import random
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator, Protocol

from comparador.almacen import Almacen
from comparador.modelo import Articulo, Ficha

MOTIVO_VERIFICACION = "verificación anti-robot sin resolver"
_PASO_VERIFICACION_S = 2.0


class VerificacionPendiente(Exception):
    """La tienda muestra una verificación anti-robot que debe resolver la persona."""


class TiendaFallida(Exception):
    """La tienda no se puede usar en esta ejecución."""


class Tienda(Protocol):
    nombre: str

    def preparar(self, pagina) -> None:
        """Abre la web, rechaza cookies y fija el código postal."""

    def buscar(self, termino: str) -> list[Articulo]: ...

    def ficha(self, articulo: Articulo) -> Ficha: ...


class Pausador:
    """Pausa aleatoria entre peticiones a una misma tienda."""

    def __init__(self, min_s: float, max_s: float, dormir: Callable[[float], None] = time.sleep):
        self.min_s = min_s
        self.max_s = max_s
        self._dormir = dormir

    def esperar(self) -> None:
        self._dormir(random.uniform(self.min_s, self.max_s))


@contextmanager
def abrir_navegador(dir_perfil: Path) -> Iterator:
    """Navegador Chromium visible con perfil persistente."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        contexto = p.chromium.launch_persistent_context(
            str(dir_perfil), headless=False, locale="es-ES")
        try:
            yield contexto
        finally:
            contexto.close()


@dataclass
class Consulta:
    articulos: dict[tuple[str, str], list[Articulo]] = field(default_factory=dict)
    fallidas: dict[str, str] = field(default_factory=dict)
    antiguos: set[tuple[str, str]] = field(default_factory=set)
    avisos: list[str] = field(default_factory=list)


def _motivo(exc: Exception) -> str:
    return str(exc) or type(exc).__name__


def consultar(tiendas: list[Tienda], terminos: list[str], almacen: Almacen,
              refrescar: bool, pagina=None, *, max_horas: float = 12,
              pausador: Pausador | None = None, espera_verificacion_s: float = 120,
              reloj: Callable[[], float] = time.monotonic,
              dormir: Callable[[float], None] = time.sleep) -> Consulta:
    """Busca cada término en cada tienda; un fallo en una tienda no afecta a las demás."""
    pausador = pausador or Pausador(1.5, 3.0)
    consulta = Consulta()
    preparadas: set[str] = set()
    con_peticion: set[str] = set()

    def buscar_con_verificacion(tienda: Tienda, termino: str) -> list[Articulo]:
        try:
            return tienda.buscar(termino)
        except VerificacionPendiente:
            pass
        # Nunca se intenta resolver: se espera a que la persona lo haga en la ventana.
        inicio = reloj()
        while True:
            restante = espera_verificacion_s - (reloj() - inicio)
            if restante <= 0:
                raise TiendaFallida(MOTIVO_VERIFICACION)
            dormir(min(_PASO_VERIFICACION_S, restante))
            try:
                return tienda.buscar(termino)
            except VerificacionPendiente:
                continue

    def usar_antiguo(nombre: str, termino: str) -> None:
        previo = almacen.ultima_busqueda(nombre, termino)
        if previo is None:
            consulta.articulos[(nombre, termino)] = []
        else:
            consulta.articulos[(nombre, termino)] = previo[0]
            consulta.antiguos.add((nombre, termino))

    for termino in terminos:
        for tienda in tiendas:
            nombre = tienda.nombre
            clave = (nombre, termino)
            if nombre not in consulta.fallidas and not refrescar:
                cache = almacen.busqueda_reciente(nombre, termino, max_horas)
                if cache is not None:
                    consulta.articulos[clave] = cache
                    continue
            if nombre not in consulta.fallidas and nombre not in preparadas:
                try:
                    tienda.preparar(pagina)
                    preparadas.add(nombre)
                except Exception as exc:
                    consulta.fallidas[nombre] = _motivo(exc)
            if nombre in consulta.fallidas:
                usar_antiguo(nombre, termino)
                continue
            if nombre in con_peticion:
                pausador.esperar()
            con_peticion.add(nombre)
            try:
                resultado = buscar_con_verificacion(tienda, termino)
            except TiendaFallida as exc:
                consulta.fallidas[nombre] = _motivo(exc)
                usar_antiguo(nombre, termino)
                continue
            except Exception as exc:
                consulta.articulos[clave] = []
                consulta.avisos.append(f"{nombre}: error al buscar «{termino}»: {_motivo(exc)}")
                continue
            almacen.guardar_busqueda(nombre, termino, resultado)
            consulta.articulos[clave] = resultado
    return consulta
