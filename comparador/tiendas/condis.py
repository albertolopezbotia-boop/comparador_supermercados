"""Tienda Condis (compraonline.condis.es): búsqueda por la API de Empathy y fichas.

La API (otro origen, api.empathy.co) se llama con `fetch` desde la propia página de
Condis; si el navegador lo bloquea (CORS), se repite la misma URL con
`pagina.request.get`, que no está sujeto a CORS.
"""

import json
import re
from datetime import datetime
from types import SimpleNamespace
from urllib.parse import quote

from comparador.formatos import interpretar_contenido, interpretar_formato, interpretar_precio
from comparador.modelo import Articulo, Ficha
from comparador.tiendas.base import (
    JS_FETCH, TiendaFallida, VerificacionPendiente, clasificar_estado,
    rechazar_cookies, texto_html,
)

BASE = "https://compraonline.condis.es"
ID_TIENDA_EMPATHY = "718"  # centro de picking por defecto de la web
API_BUSQUEDA = "https://api.empathy.co/search/v1/query/condis/search"
BOTON_COOKIEBOT = "#CybotCookiebotDialogBodyButtonDecline"
_RE_TITULO = re.compile(r"<title[^>]*>(.*?)</title>", re.DOTALL | re.IGNORECASE)
_RE_SCRIPT_NEXT = re.compile(r"<script[^>]*>\s*self\.__next_f\.push\((.*?)\)\s*</script>", re.DOTALL)
_RE_PUM = re.compile(r"€\s*/\s*([a-záéíóú]+)", re.IGNORECASE)
_UNIDADES_PUM = {"kilo", "kg", "litro", "l", "lt", "docena", "unidad", "ud"}
_RE_APROX = re.compile(r"\baprox\b", re.IGNORECASE)
_SIN_INGREDIENTES = {"", "ver en el embalaje"}
_ERRORES_ESTRUCTURA = (KeyError, TypeError, AttributeError, ValueError, IndexError)


def _precio_unidad_base(pum) -> float | None:
    if not isinstance(pum, str):
        return None
    m = _RE_PUM.search(pum)
    if not m or m.group(1).lower() not in _UNIDADES_PUM:
        return None
    try:
        return interpretar_precio(pum)
    except ValueError:
        return None


def _oferta(item: dict, precio: dict) -> tuple[bool, str | None]:
    if item.get("on_promotion"):
        texto = " ".join(str(item.get("promotion_text") or "").split())
        return True, texto or None
    if item.get("on_sale"):
        regular = precio.get("regular")
        texto = f"Antes {regular:.2f} €".replace(".", ",") if regular else None
        return True, texto
    return False, None


def _a_articulo(item: dict, fecha: str) -> Articulo:
    precio = item["price"]
    actual = float(precio["current"])
    if actual <= 0:
        raise ValueError("precio no positivo")
    nombre = " ".join(item["description"].split())
    contenido, al_peso = interpretar_formato(nombre)
    precio_unidad_base = _precio_unidad_base(item.get("pum"))
    if al_peso:  # «granel»: con peso en el nombre es un envase
        contenido = interpretar_contenido(nombre)
        al_peso = contenido is None
    if contenido is None and not al_peso and (
            item.get("variable_weight") == 1 or _RE_APROX.search(nombre)):
        al_peso = True  # peso variable sin peso en el nombre
    if al_peso:
        # Contrato de Articulo: con al_peso, precio es el €/kg real.
        if precio_unidad_base is None:
            raise ValueError("pieza al peso sin precio por kilo")
        actual = precio_unidad_base
    marca = (item.get("brand") or "").strip()
    en_oferta, texto_oferta = _oferta(item, precio)
    categoria = item.get("category")
    if isinstance(categoria, list) and categoria:
        categoria = " > ".join(reversed(categoria))
    else:
        categoria = item.get("family")
    return Articulo(
        tienda="condis",
        id_tienda=str(item["id"]),
        nombre=nombre,
        marca=None if not marca or marca.upper() == "SIN MARCA" else marca,
        formato=nombre,
        contenido=contenido,
        al_peso=al_peso,
        precio=actual,
        precio_unidad_base=precio_unidad_base,
        en_oferta=en_oferta,
        texto_oferta=texto_oferta,
        precio_socio=None,
        disponible=item.get("state") == "ACTIVE",
        url=BASE + item["url"],
        categoria=categoria,
        ean=None,
        fecha=fecha,
    )


def extraer_articulos_json(datos: dict, fecha: str) -> list[Articulo]:
    """Artículos de la respuesta de la API; un item mal formado se descarta."""
    contenido = datos.get("catalog", {}).get("content") if isinstance(datos, dict) and isinstance(
        datos.get("catalog"), dict) else None
    if not isinstance(contenido, list):
        raise TiendaFallida("condis: respuesta de la API inesperada")
    articulos = []
    for item in contenido:
        try:
            articulos.append(_a_articulo(item, fecha))
        except _ERRORES_ESTRUCTURA:
            continue
    if contenido and not articulos:
        raise TiendaFallida("condis: la búsqueda no trae productos utilizables")
    return articulos


def _titulo(html: str) -> str:
    m = _RE_TITULO.search(html)
    return m.group(1).strip() if m else ""


def _producto(html: str) -> dict | None:
    """productInformation del estado Next.js (cadenas JSON escapadas en los scripts)."""
    clave = '"productInformation":'
    for m in _RE_SCRIPT_NEXT.finditer(html):
        try:
            argumento = json.loads(m.group(1))
            texto = argumento[1]
            i = texto.find(clave)
            if i < 0:
                continue
            objeto, _ = json.JSONDecoder().raw_decode(texto, i + len(clave))
        except _ERRORES_ESTRUCTURA:
            continue
        if isinstance(objeto, dict):
            return objeto
    return None


def extraer_ficha(html: str) -> Ficha:
    producto = _producto(html)
    if producto is None:
        titulo = _titulo(html)
        if re.search(r"condis", titulo, re.IGNORECASE):
            raise TiendaFallida(f"condis: página «{titulo}» sin productInformation")
        raise VerificacionPendiente(f"condis: título inesperado «{titulo}»")
    bruto = producto.get("ingredients")
    ingredientes = texto_html(bruto) if isinstance(bruto, str) else ""
    if ingredientes.lower() in _SIN_INGREDIENTES:
        ingredientes = None
    return Ficha(ingredientes=ingredientes, ean=None, fuente="condis.es")


class Condis:
    nombre = "condis"
    solo_ofertas = False

    def __init__(self):
        self._pagina = None

    def preparar(self, contexto) -> None:
        self._pagina = contexto.new_page()
        self._pagina.goto(BASE + "/")
        # Un 403/429 aquí no es fallo: la primera búsqueda lo detecta y se
        # espera a la persona en la ventana.
        rechazar_cookies(self._pagina, BOTON_COOKIEBOT)

    def _get(self, url: str) -> str:
        """Texto de un GET con fetch desde la página; clasifica el estado HTTP."""
        try:
            resp = self._pagina.evaluate(JS_FETCH, url)
        except Exception:
            resp = None
        if not isinstance(resp, dict) or "status" not in resp:
            # fetch bloqueado (CORS) o roto: misma URL por el cliente HTTP de Playwright
            try:
                r = self._pagina.request.get(url)
                resp = {"status": r.status, "texto": r.text()}
            except Exception as exc:
                raise TiendaFallida(f"condis: no se pudo consultar ({exc})") from None
        try:
            clasificar_estado(SimpleNamespace(status=resp["status"]))
        except (VerificacionPendiente, TiendaFallida) as exc:
            raise type(exc)(f"condis: {exc}") from None
        if resp["status"] != 200:
            raise TiendaFallida(f"condis: la web respondió {resp['status']}")
        return resp.get("texto") or ""

    def buscar(self, termino: str) -> list[Articulo]:
        fecha = datetime.now().isoformat()
        url = (f"{API_BUSQUEDA}?lang=es&start=0&rows=24&query={quote(termino)}"
               f"&store={ID_TIENDA_EMPATHY}")
        try:
            datos = json.loads(self._get(url))
        except ValueError:
            raise TiendaFallida("condis: la API no devolvió JSON") from None
        return extraer_articulos_json(datos, fecha)

    def ficha(self, articulo: Articulo) -> Ficha:
        # La API da la URL con «%» sin codificar («100%integral»): la web responde 400
        return extraer_ficha(self._get(re.sub(r"%(?![0-9A-Fa-f]{2})", "%25", articulo.url)))

    def verificacion_resuelta(self) -> bool:
        return "condis" in (self._pagina.title() or "").lower()
