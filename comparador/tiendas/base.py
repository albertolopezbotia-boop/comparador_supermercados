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


def _motivo(exc: Exception) -> str:
    return str(exc) or type(exc).__name__


def consultar(tiendas: list[Tienda], terminos: list[str], almacen: Almacen,
              refrescar: bool, contexto=None, *, max_horas: float = 12,
              pausador: Pausador | None = None, espera_verificacion_s: float = 120,
              reloj: Callable[[], float] = time.monotonic) -> Consulta:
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
        # Nunca se intenta resolver: se espera a que la persona lo haga en la
        # ventana, sin navegar, y solo entonces se repite la búsqueda una vez.
        inicio = reloj()
        while not tienda.verificacion_resuelta():
            if reloj() - inicio >= espera_verificacion_s:
                raise TiendaFallida(MOTIVO_VERIFICACION)
            pausador.esperar()
        try:
            return tienda.buscar(termino)
        except VerificacionPendiente:
            raise TiendaFallida(MOTIVO_VERIFICACION)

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
