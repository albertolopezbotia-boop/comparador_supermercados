"""Base de tiendas: protocolo, pausas, navegador y consulta con aislamiento de fallos."""

import html as _html
import json
import random
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator, Protocol

from comparador.almacen import Almacen
from comparador.modelo import Articulo, Ficha

MOTIVO_VERIFICACION = "verificación anti-robot sin resolver"


class VerificacionPendiente(Exception):
    """La tienda muestra una verificación anti-robot que debe resolver la persona."""


class TiendaFallida(Exception):
    """La tienda no se puede usar en esta ejecución."""


class Tienda(Protocol):
    nombre: str

    def preparar(self, contexto) -> None:
        """Abre la pestaña propia de la tienda y la deja lista.

        Recibe el BrowserContext de Playwright (None en tests). Cada tienda abre
        y conserva su propia pestaña (`contexto.new_page()`); `buscar` y `ficha`
        usan esa pestaña guardada. Aquí se abre la web, se rechazan las cookies
        y se fija el código postal.
        """

    def buscar(self, termino: str) -> list[Articulo]: ...

    def ficha(self, articulo: Articulo) -> Ficha: ...

    def verificacion_resuelta(self) -> bool:
        """True si la verificación anti-robot ya no está en la pestaña actual.

        Solo inspecciona la página actual; nunca navega ni recarga.
        """


BOTON_RECHAZAR = "#onetrust-reject-all-handler"
ESTADOS_BLOQUEO = (403, 429)
JS_FETCH = """async (url) => {
    const r = await fetch(url);
    return {status: r.status, texto: await r.text()};
}"""


def rechazar_cookies(pagina, selector: str = BOTON_RECHAZAR) -> None:
    """Pulsa «Rechazar» en el banner de cookies (OneTrust por defecto); sin banner no hace nada."""
    try:
        pagina.wait_for_selector(selector, state="visible", timeout=5000)
    except Exception:
        return
    pagina.click(selector)


def texto_html(fragmento: str) -> str:
    """HTML mínimo a texto plano: los bloques separan con espacio, las etiquetas en línea no."""
    bloques = re.sub(r"</?(?:p|br|li|ul|ol|div|h\d)\b[^>]*>", " ", fragmento, flags=re.IGNORECASE)
    sin_etiquetas = re.sub(r"<[^>]+>", "", bloques)
    texto = _html.unescape(sin_etiquetas).replace("\xa0", " ")
    texto = re.sub(r"\s+", " ", texto).strip()
    return re.sub(r"\s+([,.;:)])", r"\1", texto)


def clasificar_estado(respuesta) -> None:
    """403/429 -> VerificacionPendiente; 404 y >=500 -> TiendaFallida; si no, nada."""
    estado = getattr(respuesta, "status", 200)
    if estado in ESTADOS_BLOQUEO:
        raise VerificacionPendiente(f"la web respondió {estado}")
    if estado >= 500 or estado == 404:
        raise TiendaFallida(f"la web respondió {estado}")


def fetch_json(pagina, url: str) -> dict | None:
    """GET desde la propia página; None si falla, no es 200 o no es un objeto JSON."""
    try:
        resp = pagina.evaluate(JS_FETCH, url)
    except Exception:
        return None
    if not isinstance(resp, dict) or resp.get("status") != 200:
        return None
    try:
        datos = json.loads(resp.get("texto") or "")
    except ValueError:
        return None
    return datos if isinstance(datos, dict) else None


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
    preparadas: set[str] = field(default_factory=set)  # tiendas con la pestaña abierta
    con_peticion: set[str] = field(default_factory=set)  # tiendas que ya recibieron una petición


def _motivo(exc: Exception) -> str:
    return str(exc) or type(exc).__name__


def _con_verificacion(tienda: Tienda, llamada: Callable[[], object], pausador: Pausador,
                      espera_verificacion_s: float, reloj: Callable[[], float]):
    """Ejecuta `llamada`; ante una verificación anti-robot espera a la persona y repite una vez."""
    try:
        return llamada()
    except VerificacionPendiente:
        pass
    # Nunca se intenta resolver: se espera a que la persona lo haga en la
    # ventana, sin navegar, y solo entonces se repite la petición una vez.
    inicio = reloj()
    while not tienda.verificacion_resuelta():
        if reloj() - inicio >= espera_verificacion_s:
            raise TiendaFallida(MOTIVO_VERIFICACION)
        pausador.esperar()
    try:
        return llamada()
    except VerificacionPendiente:
        raise TiendaFallida(MOTIVO_VERIFICACION)


def consultar(tiendas: list[Tienda], terminos: list[str], almacen: Almacen,
              refrescar: bool, contexto=None, *, max_horas: float = 12,
              pausador: Pausador | None = None, espera_verificacion_s: float = 120,
              reloj: Callable[[], float] = time.monotonic,
              progreso: Callable[[str], None] | None = None) -> Consulta:
    """Busca cada término en cada tienda; un fallo en una tienda no afecta a las demás.

    `progreso`, si se da, recibe una línea de texto por término.
    """
    pausador = pausador or Pausador(1.5, 3.0)
    consulta = Consulta()
    preparadas = consulta.preparadas
    con_peticion = consulta.con_peticion

    def buscar_con_verificacion(tienda: Tienda, termino: str) -> list[Articulo]:
        return _con_verificacion(tienda, lambda: tienda.buscar(termino), pausador,
                                 espera_verificacion_s, reloj)

    def usar_antiguo(nombre: str, termino: str) -> None:
        previo = almacen.ultima_busqueda(nombre, termino)
        if previo is None:
            consulta.articulos[(nombre, termino)] = []
        else:
            consulta.articulos[(nombre, termino)] = previo[0]
            consulta.antiguos.add((nombre, termino))

    for i, termino in enumerate(terminos, start=1):
        if progreso is not None:
            progreso(f"Buscando «{termino}» ({i}/{len(terminos)})")
        for tienda in tiendas:
            nombre = tienda.nombre
            clave = (nombre, termino)
            if not refrescar:
                cache = almacen.busqueda_reciente(nombre, termino, max_horas)
                if cache is not None:
                    consulta.articulos[clave] = cache
                    continue
            if nombre not in consulta.fallidas and nombre not in preparadas:
                try:
                    tienda.preparar(contexto)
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


class LectorFichas:
    """Fichas de artículos por la misma pestaña y con las mismas pausas que las búsquedas.

    Usa la caché de fichas del almacén (30 días; `refrescar` la ignora). Un fallo
    nunca para la ejecución: `leer` devuelve None y deja un aviso en `consulta.avisos`.
    Si una tienda falla del todo al pedir fichas (TiendaFallida), no se le piden más
    en esta ejecución, pero sus precios siguen valiendo. A las tiendas fallidas en
    la búsqueda no se les piden fichas (solo se usa la caché).
    """

    def __init__(self, consulta: Consulta, almacen: Almacen, contexto=None, *,
                 max_dias: float = 30, refrescar: bool = False,
                 pausador: Pausador | None = None, espera_verificacion_s: float = 120,
                 reloj: Callable[[], float] = time.monotonic):
        self.consulta = consulta
        self.almacen = almacen
        self.contexto = contexto
        self.max_dias = max_dias
        self.refrescar = refrescar
        self.pausador = pausador or Pausador(1.5, 3.0)
        self.espera_verificacion_s = espera_verificacion_s
        self.reloj = reloj
        self.sin_fichas: dict[str, str] = {}

    def _anular(self, nombre: str, exc: Exception) -> None:
        self.sin_fichas[nombre] = _motivo(exc)
        self.consulta.avisos.append(f"{nombre}: no se pudieron leer más fichas: {_motivo(exc)}")

    def leer(self, tienda: Tienda, articulo: Articulo) -> Ficha | None:
        nombre = tienda.nombre
        if not self.refrescar:
            cache = self.almacen.ficha_reciente(nombre, articulo.id_tienda, self.max_dias,
                                                articulo.nombre, articulo.formato)
            if cache is not None:
                return cache
        if nombre in self.consulta.fallidas or nombre in self.sin_fichas:
            return None
        if nombre not in self.consulta.preparadas:
            try:
                tienda.preparar(self.contexto)
            except Exception as exc:
                self._anular(nombre, exc)
                return None
            self.consulta.preparadas.add(nombre)
        if nombre in self.consulta.con_peticion:
            self.pausador.esperar()
        self.consulta.con_peticion.add(nombre)
        try:
            ficha = _con_verificacion(tienda, lambda: tienda.ficha(articulo), self.pausador,
                                      self.espera_verificacion_s, self.reloj)
        except TiendaFallida as exc:
            self._anular(nombre, exc)
            return None
        except Exception as exc:
            self.consulta.avisos.append(
                f"{nombre}: no se pudo leer la ficha de «{articulo.nombre}»: {_motivo(exc)}")
            return None
        self.almacen.guardar_ficha(nombre, articulo.id_tienda, ficha, articulo.nombre,
                                   articulo.formato)
        return ficha
