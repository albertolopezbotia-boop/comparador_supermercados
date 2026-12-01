"""Tienda Dia (dia.es): búsqueda por API JSON con respaldo en la página, y fichas."""

import json
import re
from datetime import datetime
from urllib.parse import quote

from comparador.formatos import interpretar_contenido, interpretar_formato
from comparador.modelo import Articulo, Ficha
from comparador.tiendas.base import (
    TiendaFallida, VerificacionPendiente, clasificar_estado, fetch_json,
    rechazar_cookies, texto_html,
)

BASE = "https://www.dia.es"
_RE_CONTEXTO = re.compile(
    r'<script[^>]*\bid="vike_pageContext"[^>]*>(.*?)</script>', re.DOTALL)


def _estado(html: str) -> dict:
    """INITIAL_STATE de la página; sin él se asume verificación anti-robot."""
    m = _RE_CONTEXTO.search(html)
    if not m:
        raise VerificacionPendiente("dia: la página no trae vike_pageContext")
    try:
        return json.loads(m.group(1))["INITIAL_STATE"]
    except (ValueError, KeyError, TypeError):
        raise TiendaFallida("dia: vike_pageContext ilegible") from None


def _a_articulo(item: dict, fecha: str) -> Articulo | None:
    precios = item["prices"]
    nombre = item["display_name"]
    contenido, al_peso = interpretar_formato(nombre)
    precio = precios["price"]
    por_kilo = precios.get("price_per_unit")
    granel = al_peso
    if granel:
        # «granel 900 g aprox.» es una pieza de ~900 g al precio de la pieza;
        # solo sin peso en el nombre se vende al peso y el precio es el €/kg.
        contenido = interpretar_contenido(nombre)
        al_peso = contenido is None
        if al_peso and por_kilo is not None:
            precio = por_kilo
    if not granel and not al_peso and re.search(r"\baprox\b", nombre, re.IGNORECASE):
        # «aprox.» con peso en el nombre y precio de pieza: es un envase normal;
        # sin peso, o con precio igual al €/kg (suelto), se vende al peso.
        if contenido is None or precio == por_kilo:
            contenido, al_peso = None, True
            if por_kilo is not None:
                precio = por_kilo
    if al_peso and por_kilo is None:
        # «aprox.»/granel sin peso ni €/kg: no sabemos qué se paga por kilo
        return None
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
        articulos = [_a_articulo(i, fecha) for i in items]
        return [a for a in articulos if a is not None]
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
    ingredientes = texto_html(bruto) if bruto else None
    return Ficha(ingredientes=ingredientes or None, ean=None, fuente="dia.es")


class Dia:
    nombre = "dia"

    def __init__(self):
        self._pagina = None

    def preparar(self, contexto) -> None:
        self._pagina = contexto.new_page()
        self._pagina.goto(BASE + "/")
        # Un 403/429 aquí no es fallo: la primera búsqueda lo detecta y se
        # espera a la persona en la ventana.
        rechazar_cookies(self._pagina)

    def _cargar(self, url: str) -> str:
        respuesta = self._pagina.goto(url)
        try:
            clasificar_estado(respuesta)
        except (VerificacionPendiente, TiendaFallida) as exc:
            raise type(exc)(f"dia: {exc}") from None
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
        datos = fetch_json(self._pagina, url)
        if datos is None or not isinstance(datos.get("search_items"), list):
            return None
        try:
            return extraer_articulos_json(datos, fecha)
        except TiendaFallida:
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
