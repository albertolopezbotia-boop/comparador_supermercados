"""Base de tiendas: protocolo, pausas, navegador y consulta con aislamiento de fallos."""

import html as _html
import json
import random
import re
import time
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator, Protocol

from comparador.almacen import Almacen
from comparador.emparejar import sinonimos_de_busqueda
from comparador.modelo import Articulo, Ficha

MOTIVO_VERIFICACION = "verificación anti-robot sin resolver"


class VerificacionPendiente(Exception):
    """La tienda muestra una verificación anti-robot que debe resolver la persona."""


class TiendaFallida(Exception):
    """La tienda no se puede usar en esta ejecución."""


class TiendaBloqueada(TiendaFallida):
    """Fallo que inutiliza la tienda de inmediato (verificación anti-robot sin resolver)."""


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


def post_json(solicitante, url: str, cuerpo: dict) -> dict:
    """POST con cuerpo JSON por el cliente HTTP del navegador (`contexto.request`).

    403/429 -> VerificacionPendiente; cualquier otro estado distinto de 200 o una
    respuesta que no sea un objeto JSON -> TiendaFallida.
    """
    resp = solicitante.post(url, data=cuerpo, headers={"content-type": "application/json"})
    clasificar_estado(resp)
    if resp.status != 200:
        raise TiendaFallida(f"la web respondió {resp.status}")
    try:
        datos = resp.json()
    except ValueError:
        raise TiendaFallida("la web no devolvió JSON") from None
    if not isinstance(datos, dict):
        raise TiendaFallida("la web devolvió JSON inesperado")
    return datos


class Pausador:
    """Pausa aleatoria entre peticiones a una misma tienda.

    Con `esperar(tienda)` la pausa se cuenta desde el fin de la última petición
    a esa tienda (`registrar(tienda)`): al alternar tiendas, las pausas se solapan.
    Sin tienda, `esperar()` duerme la pausa completa (sondeo de verificaciones).
    """

    def __init__(self, min_s: float, max_s: float, dormir: Callable[[float], None] = time.sleep,
                 reloj: Callable[[], float] = time.monotonic):
        self.min_s = min_s
        self.max_s = max_s
        self._dormir = dormir
        self._reloj = reloj
        self._ultima: dict[str, float] = {}

    def esperar(self, tienda: str | None = None) -> None:
        objetivo = random.uniform(self.min_s, self.max_s)
        if tienda is None:
            self._dormir(objetivo)
            return
        ultima = self._ultima.get(tienda)
        if ultima is None:
            return
        resto = objetivo - (self._reloj() - ultima)
        if resto > 0:
            self._dormir(resto)

    def registrar(self, tienda: str) -> None:
        self._ultima[tienda] = self._reloj()


TIEMPO_NAVEGACION_MS = 20_000
MAX_ERRORES_SEGUIDOS = 3


@contextmanager
def abrir_navegador(dir_perfil: Path) -> Iterator:
    """Navegador Chromium visible con perfil persistente (navegación limitada a 20 s)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        contexto = p.chromium.launch_persistent_context(
            str(dir_perfil), headless=False, locale="es-ES")
        contexto.set_default_navigation_timeout(TIEMPO_NAVEGACION_MS)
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
    busquedas_cache: int = 0
    busquedas_red: int = 0


def _motivo(exc: Exception) -> str:
    return str(exc) or type(exc).__name__


def navegador_cerrado(exc: Exception) -> bool:
    """Error de Playwright por página, contexto o navegador cerrados (p. ej. ventana cerrada)."""
    return (type(exc).__name__ == "TargetClosedError"
            or "has been closed" in str(exc) or "Target closed" in str(exc))


class _Errores:
    """Errores seguidos por tienda: el navegador cerrado o 3 seguidos rompen la tienda."""

    def __init__(self):
        self._seguidos: dict[str, int] = {}

    def acierto(self, nombre: str) -> None:
        self._seguidos[nombre] = 0

    def fallo(self, nombre: str, exc: Exception) -> TiendaFallida | None:
        """TiendaFallida si el error deja la tienda inservible; None si es un error suelto."""
        if navegador_cerrado(exc):
            return TiendaFallida(f"navegador cerrado: {_motivo(exc)}")
        n = self._seguidos.get(nombre, 0) + 1
        self._seguidos[nombre] = n
        if n >= MAX_ERRORES_SEGUIDOS:
            return TiendaFallida(f"{n} errores seguidos: {_motivo(exc)}")
        return None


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
            raise TiendaBloqueada(MOTIVO_VERIFICACION)
        pausador.esperar()
    try:
        return llamada()
    except VerificacionPendiente:
        raise TiendaBloqueada(MOTIVO_VERIFICACION)


_UNIDADES = {"g", "gr", "kg", "mg", "l", "lt", "ml", "cl", "ud", "uds", "x"}


def _sin_cifras(termino: str) -> list[str]:
    """Palabras sin cifras ni «%», y sin la unidad que sigue a una cifra («500 g»)."""
    palabras, previa_cifra = [], False
    for p in termino.split():
        cifra = any(c.isdigit() or c == "%" for c in p)
        if not cifra and not (previa_cifra and p.lower() in _UNIDADES):
            palabras.append(p)
        previa_cifra = cifra
    return palabras


def simplificar(termino: str) -> str:
    """Sin palabras con cifras o «%» y con las 3 primeras palabras («Queso fresco batido 0 %»)."""
    return " ".join(_sin_cifras(termino)[:3])


_RELLENO_FINAL = {"de", "del", "la", "el", "los", "las", "y", "e", "o", "en", "al", "a",
                  "para", "con", "sin", "por"}
MAX_REINTENTOS = 2  # peticiones extra por término y tienda cuando no hay resultados


def _sin_acentos(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in t if not unicodedata.combining(c))


def alternativas(termino: str) -> list[str]:
    """«Merluza o dorada» -> [«Merluza», «dorada»]; sin « o » devuelve el término."""
    partes = [p.strip() for p in re.split(r"\s+o\s+", termino, flags=re.IGNORECASE)]
    return partes if len(partes) > 1 and all(partes) else [termino]


def cadena_reintentos(termino: str) -> list[str]:
    """Versiones cada vez más simples de un término sin resultados, en orden de prueba.

    1) sin palabras con cifras o «%» y con las 3 primeras palabras; 2) sin la última
    palabra (y sin palabras de relleno finales: «mozzarella para»), conservando al
    menos una; 3) sin acentos («cuscús» -> «cuscus»). Sin repetidos ni el propio término.
    """
    palabras = _sin_cifras(termino)
    recortadas = palabras[:-1]
    while len(recortadas) > 1 and _sin_acentos(recortadas[-1]).lower() in _RELLENO_FINAL:
        recortadas.pop()
    pasos = [simplificar(termino), " ".join(recortadas) if palabras[:-1] else "",
             _sin_acentos(" ".join(palabras))]
    cadena: list[str] = []
    for paso in pasos:
        if paso and paso != termino and paso not in cadena:
            cadena.append(paso)
    return cadena


def _fundir(resultados) -> list[Articulo] | None:
    """Une listas de artículos sin repetir (por id de tienda); None si alguna búsqueda falló."""
    unidos: dict[str, Articulo] = {}
    for r in resultados:
        if r is None:
            return None
        for a in r:
            unidos.setdefault(a.id_tienda, a)
    return list(unidos.values())


def consultar(tiendas: list[Tienda], terminos: list[str], almacen: Almacen,
              refrescar: bool, contexto=None, *, max_horas: float = 12,
              pausador: Pausador | None = None, espera_verificacion_s: float = 120,
              reloj: Callable[[], float] = time.monotonic,
              progreso: Callable[[str], None] | None = None) -> Consulta:
    """Busca cada término en cada tienda; un fallo en una tienda no afecta a las demás.

    Una tienda queda fallida por TiendaFallida, por el navegador cerrado o por 3
    errores seguidos; sus términos restantes usan la última búsqueda guardada.
    `progreso`, si se da, recibe una línea de texto por término.
    """
    pausador = pausador or Pausador(1.5, 3.0)
    consulta = Consulta()
    errores = _Errores()

    def usar_antiguo(nombre: str, termino: str) -> None:
        previo = almacen.ultima_busqueda(nombre, termino)
        if previo is None:
            consulta.articulos[(nombre, termino)] = []
        else:
            consulta.articulos[(nombre, termino)] = previo[0]
            consulta.antiguos.add((nombre, termino))

    def buscar_en_red(tienda, q: str, original: str | None = None) -> list[Articulo] | None:
        """Una búsqueda con pausa y control de fallos; None si la tienda falló."""
        nombre, original = tienda.nombre, original or q
        clave = (nombre, original)
        pausador.esperar(nombre)
        consulta.busquedas_red += 1
        try:
            resultado = _con_verificacion(tienda, lambda: tienda.buscar(q), pausador,
                                          espera_verificacion_s, reloj)
        except TiendaBloqueada as exc:
            consulta.fallidas[nombre] = _motivo(exc)
            usar_antiguo(nombre, original)
            return None
        except Exception as exc:
            # una TiendaFallida suelta (404, estructura rara en un término) cuenta como
            # error normal: aviso y 3 seguidos rompen la tienda
            rota = errores.fallo(nombre, exc)
            if rota is not None:
                consulta.fallidas[nombre] = _motivo(rota)
                usar_antiguo(nombre, original)
            else:
                consulta.articulos[clave] = []
                consulta.avisos.append(f"{nombre}: error al buscar «{q}»: {_motivo(exc)}")
            return None
        finally:
            pausador.registrar(nombre)
        errores.acierto(nombre)
        return resultado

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
                    consulta.busquedas_cache += 1
                    continue
            if nombre not in consulta.fallidas and nombre not in consulta.preparadas:
                try:
                    tienda.preparar(contexto)
                    consulta.preparadas.add(nombre)
                except Exception as exc:
                    consulta.fallidas[nombre] = _motivo(exc)
            if nombre in consulta.fallidas:
                usar_antiguo(nombre, termino)
                continue
            solo_ofertas = getattr(tienda, "solo_ofertas", False)
            partes = alternativas(termino)
            resultado = _fundir(buscar_en_red(tienda, q, termino) for q in partes)
            if resultado is None:
                continue
            agotada = True
            if not resultado and not solo_ofertas:
                # Un buscador sin resultados con términos largos, con cifras o con acentos:
                # se reintenta con versiones más simples (como mucho MAX_REINTENTOS peticiones
                # extra) y el resultado se guarda bajo el término original.
                # primero las versiones con sinónimos («cous cous integral»), luego las simples
                cadena = [c for q in partes for c in sinonimos_de_busqueda(q)]
                cadena += [c for q in partes for c in cadena_reintentos(q)]
                cadena = list(dict.fromkeys(c for c in cadena if c not in partes))
                agotada = len(cadena) <= MAX_REINTENTOS
                for q in cadena[:MAX_REINTENTOS]:
                    resultado = buscar_en_red(tienda, q, termino)
                    if resultado is None or resultado:
                        break
                if resultado is None:
                    continue
            almacen.guardar_busqueda(nombre, termino, resultado, agotada=agotada)
            consulta.articulos[clave] = resultado
    return consulta


class LectorFichas:
    """Fichas de artículos por la misma pestaña y con las mismas pausas que las búsquedas.

    Usa la caché de fichas del almacén (30 días; `refrescar` la ignora). Un fallo
    nunca para la ejecución: `leer` devuelve None y deja un aviso en `consulta.avisos`.
    Si una tienda se rompe al pedir fichas (TiendaFallida, navegador cerrado o 3
    errores seguidos), no se le piden más en esta ejecución, pero sus precios siguen
    valiendo. A las tiendas fallidas en la búsqueda no se les piden fichas (solo caché).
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
        self.fichas_cache = 0
        self.fichas_red = 0
        self._errores = _Errores()

    def _anular(self, nombre: str, exc: Exception) -> None:
        self.sin_fichas[nombre] = _motivo(exc)
        self.consulta.avisos.append(f"{nombre}: no se pudieron leer más fichas: {_motivo(exc)}")

    def leer(self, tienda: Tienda, articulo: Articulo, red: bool = True) -> Ficha | None:
        """Ficha del artículo; con `red=False` solo se mira la caché."""
        nombre = tienda.nombre
        if not self.refrescar or not red:
            cache = self.almacen.ficha_reciente(nombre, articulo.id_tienda, self.max_dias,
                                                articulo.nombre, articulo.formato)
            if cache is not None:
                self.fichas_cache += 1
                return cache
        if not red or nombre in self.consulta.fallidas or nombre in self.sin_fichas:
            return None
        if nombre not in self.consulta.preparadas:
            try:
                tienda.preparar(self.contexto)
            except Exception as exc:
                self._anular(nombre, exc)
                return None
            self.consulta.preparadas.add(nombre)
        self.pausador.esperar(nombre)
        self.fichas_red += 1
        try:
            ficha = _con_verificacion(tienda, lambda: tienda.ficha(articulo), self.pausador,
                                      self.espera_verificacion_s, self.reloj)
        except TiendaFallida as exc:
            self._anular(nombre, exc)
            return None
        except Exception as exc:
            rota = self._errores.fallo(nombre, exc)
            if rota is not None:
                self._anular(nombre, rota)
            else:
                self.consulta.avisos.append(
                    f"{nombre}: no se pudo leer la ficha de «{articulo.nombre}»: {_motivo(exc)}")
            return None
        finally:
            self.pausador.registrar(nombre)
        self._errores.acierto(nombre)
        self.almacen.guardar_ficha(nombre, articulo.id_tienda, ficha, articulo.nombre,
                                   articulo.formato)
        return ficha
