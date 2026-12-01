"""Tienda Dia (dia.es): búsqueda por API JSON con respaldo en la página, y fichas."""

import html as _html
import json
import re
from datetime import datetime
from urllib.parse import quote

from comparador.formatos import interpretar_formato
from comparador.modelo import Articulo, Ficha
from comparador.tiendas.base import TiendaFallida, VerificacionPendiente

BASE = "https://www.dia.es"
_RE_CONTEXTO = re.compile(
    r'<script[^>]*\bid="vike_pageContext"[^>]*>(.*?)</script>', re.DOTALL)
_BOTON_RECHAZAR = "#onetrust-reject-all-handler"
_ESTADOS_BLOQUEO = (403, 429)
_JS_FETCH = """async (url) => {
    const r = await fetch(url);
    return {status: r.status, texto: await r.text()};
}"""


def _estado(html: str) -> dict:
    """INITIAL_STATE de la página; sin él se asume verificación anti-robot."""
    m = _RE_CONTEXTO.search(html)
    if not m:
        raise VerificacionPendiente("dia: la página no trae vike_pageContext")
    try:
        return json.loads(m.group(1))["INITIAL_STATE"]
    except (ValueError, KeyError, TypeError):
        raise TiendaFallida("dia: vike_pageContext ilegible") from None


def _a_articulo(item: dict, fecha: str) -> Articulo:
    precios = item["prices"]
    nombre = item["display_name"]
    contenido, al_peso = interpretar_formato(nombre)
    if not al_peso and re.search(r"\baprox\b", nombre, re.IGNORECASE):
        contenido, al_peso = None, True
    precio = precios["price"]
    precio_socio = None
    if precios.get("is_club_price"):
        precio_socio = precios["price"]
        if precios.get("strikethrough_price") is not None:
            precio = precios["strikethrough_price"]
    descuento = precios.get("discount_percentage") or 0
    return Articulo(
        tienda="dia",
        id_tienda=str(item["sku_id"]),
        nombre=nombre,
        marca=item.get("brand") or None,
        formato=nombre,
        contenido=contenido,
        al_peso=al_peso,
        precio=precio,
        precio_unidad_base=precios.get("price_per_unit"),
        en_oferta=bool(precios.get("is_promo_price")),
        texto_oferta=f"-{descuento:g}%" if descuento > 0 else None,
        precio_socio=precio_socio,
        disponible=item.get("units_in_stock", 0) > 0,
        url=BASE + item["url"],
        categoria=item.get("l2_category_description"),
        ean=None,
        fecha=fecha,
    )


def _articulos(items, fecha: str) -> list[Articulo]:
    if not isinstance(items, list):
        raise TiendaFallida("dia: la búsqueda no trae search_items")
    try:
        return [_a_articulo(i, fecha) for i in items]
    except (KeyError, TypeError) as exc:
        raise TiendaFallida(f"dia: artículo con estructura inesperada ({exc})") from None


def extraer_articulos_json(datos: dict, fecha: str) -> list[Articulo]:
    """Artículos de la respuesta JSON de la API de búsqueda."""
    if not isinstance(datos, dict):
        raise TiendaFallida("dia: respuesta de la API inesperada")
    return _articulos(datos.get("search_items"), fecha)


def extraer_articulos(html: str, fecha: str) -> list[Articulo]:
    """Artículos de la página de búsqueda (vike_pageContext)."""
    try:
        datos = _estado(html)["header"]["searchData"]
    except (KeyError, TypeError):
        raise TiendaFallida("dia: la página de búsqueda no trae searchData") from None
    return extraer_articulos_json(datos, fecha)


def _texto_html(fragmento: str) -> str:
    bloques = re.sub(r"</?(?:p|br|li|ul|ol|div|h\d)\b[^>]*>", " ", fragmento, flags=re.IGNORECASE)
    sin_etiquetas = re.sub(r"<[^>]+>", "", bloques)
    texto = _html.unescape(sin_etiquetas).replace("\xa0", " ")
    texto = re.sub(r"\s+", " ", texto).strip()
    return re.sub(r"\s+([,.;:)])", r"\1", texto)


def extraer_ficha(html: str) -> Ficha:
    try:
        producto = _estado(html)["product"]
    except (KeyError, TypeError):
        raise TiendaFallida("dia: la ficha no trae product") from None
    if not isinstance(producto, dict):
        raise TiendaFallida("dia: product inesperado en la ficha")
    ingredientes_json = producto.get("ingredients") or {}
    if not isinstance(ingredientes_json, dict):
        raise TiendaFallida("dia: ingredients inesperado en la ficha")
    bruto = ingredientes_json.get("text")
    ingredientes = _texto_html(bruto) if bruto else None
    return Ficha(ingredientes=ingredientes or None, ean=None, fuente="dia.es")


class Dia:
    nombre = "dia"

    def __init__(self):
        self._pagina = None

    def preparar(self, contexto) -> None:
        self._pagina = contexto.new_page()
        respuesta = self._pagina.goto(BASE + "/")
        # Un 403/429 aquí no es fallo: la primera búsqueda lo detecta y se
        # espera a la persona en la ventana.
        try:
            self._pagina.wait_for_selector(_BOTON_RECHAZAR, state="visible", timeout=5000)
        except Exception:
            return  # sin banner de cookies
        self._pagina.click(_BOTON_RECHAZAR)

    def _cargar(self, url: str) -> str:
        respuesta = self._pagina.goto(url)
        estado = getattr(respuesta, "status", 200)
        if estado in _ESTADOS_BLOQUEO:
            raise VerificacionPendiente(f"dia: la web respondió {estado}")
        if estado >= 500 or estado == 404:
            raise TiendaFallida(f"dia: la web respondió {estado}")
        html = self._pagina.content()
        if not _RE_CONTEXTO.search(html):
            titulo = self._pagina.title() or ""
            if re.search(r"\bdia\b", titulo, re.IGNORECASE):
                raise TiendaFallida(f"dia: página «{titulo}» sin datos")
            raise VerificacionPendiente(f"dia: título inesperado «{titulo}»")
        return html

    def _buscar_api(self, termino: str, fecha: str) -> list[Articulo] | None:
        """None si la API no sirvió para esta búsqueda (hay que usar la página)."""
        url = f"/api/v1/search-back/search/reduced?q={quote(termino)}&page=1"
        try:
            resp = self._pagina.evaluate(_JS_FETCH, url)
        except Exception:
            return None
        if not isinstance(resp, dict):
            return None
        if resp.get("status") != 200:  # incluye 403/429: se carga la página real
            return None
        try:
            datos = json.loads(resp.get("texto") or "")
            if not isinstance(datos, dict) or not isinstance(datos.get("search_items"), list):
                return None
            return extraer_articulos_json(datos, fecha)
        except (ValueError, TiendaFallida):
            return None

    def buscar(self, termino: str) -> list[Articulo]:
        fecha = datetime.now().isoformat()
        articulos = self._buscar_api(termino, fecha)
        if articulos is not None:
            return articulos
        html = self._cargar(f"{BASE}/search?q={quote(termino)}")
        return extraer_articulos(html, fecha)

    def ficha(self, articulo: Articulo) -> Ficha:
        return extraer_ficha(self._cargar(articulo.url))

    def verificacion_resuelta(self) -> bool:
        return _RE_CONTEXTO.search(self._pagina.content()) is not None
