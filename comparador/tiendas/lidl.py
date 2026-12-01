"""Tienda Lidl (lidl.es): búsqueda por API JSON con respaldo en la página, y fichas.

Lidl solo publica una parte pequeña de su surtido y su búsqueda es semántica
(nunca devuelve 0 resultados): aquí no se filtra nada, lo hace el emparejamiento.
"""

import html as _html
import json
import re
from datetime import datetime
from urllib.parse import quote

from comparador.formatos import interpretar_formato
from comparador.modelo import Articulo, Ficha
from comparador.tiendas.base import TiendaFallida, VerificacionPendiente

BASE = "https://www.lidl.es"
_BOTON_RECHAZAR = "#onetrust-reject-all-handler"
_ESTADOS_BLOQUEO = (403, 429)
_JS_FETCH = """async (url) => {
    const r = await fetch(url);
    return {status: r.status, texto: await r.text()};
}"""
_RE_CASILLA = re.compile(r'data-grid-data="([^"]*)"')
_RE_TITULO = re.compile(r"<title[^>]*>(.*?)</title>", re.DOTALL | re.IGNORECASE)
_RE_JSONLD = re.compile(
    r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.DOTALL)
_RE_NUXT = re.compile(r'<script[^>]*\bid="__NUXT_DATA__"[^>]*>(.*?)</script>', re.DOTALL)
_RE_RANGO = re.compile(r"\d\s*-\s*\d")
_ERRORES_ESTRUCTURA = (KeyError, TypeError, AttributeError, ValueError, IndexError)


def _get(obj, *claves):
    """Acceso anidado tolerante: None si falta algún nivel."""
    for clave in claves:
        if isinstance(obj, dict):
            obj = obj.get(clave)
        elif isinstance(obj, list) and isinstance(clave, int) and 0 <= clave < len(obj):
            obj = obj[clave]
        else:
            return None
    return obj


def _marca(datos: dict) -> str | None:
    nombre = _get(datos, "brand", "name")
    if not isinstance(nombre, str):
        return None
    nombre = nombre.replace("®", "").replace("™", "").strip()
    return nombre if nombre and nombre != "-" else None


def _categoria(datos: dict) -> str | None:
    ruta = datos.get("keyfacts", {}).get("wonCategoryPrimary")
    if not isinstance(ruta, str):
        return None
    partes = [p.strip() for p in ruta.split("/") if p.strip()]
    return " > ".join(partes[-2:]) or None


def _precio_unidad_base(precio: float, contenido, al_peso: bool) -> float | None:
    if al_peso:
        return precio  # el precio ya es €/kg
    if contenido is None or not contenido.valor:
        return None
    if contenido.unidad == "ud":
        return round(precio / contenido.valor, 4)
    return round(precio / (contenido.valor / 1000), 4)  # €/kg o €/l


def _a_articulo(datos: dict, fecha: str) -> Articulo:
    precio_datos = datos["price"]
    plus = _get(datos, "lidlPlus", 0, "price")
    precio_socio = _get(plus, "price")
    precio = precio_datos.get("price")
    if precio is None:  # solo precio Lidl Plus visible: el normal es el tachado
        precio = _get(datos, "regionsPrices", "1", "currentLidlPlusPrice", "price", "oldPrice")
    if precio is None:
        precio = precio_socio
    if precio is None:
        raise KeyError("price")
    formato = (_get(precio_datos, "packaging", "text")
               or _get(plus, "packaging", "text") or "")
    contenido, al_peso = interpretar_formato(formato)
    if _RE_RANGO.search(formato):
        contenido = None
    descuento = precio_datos.get("discount") or {}
    en_oferta = descuento.get("showDiscount") is True
    texto_oferta = None
    if en_oferta:
        partes = []
        if descuento.get("percentageDiscount"):
            partes.append(f"-{descuento['percentageDiscount']:g} %")
        if descuento.get("discountText"):
            partes.append(str(descuento["discountText"]))
        texto_oferta = " ".join(partes) or None
    # Los alimentos son «En tienda» (store true); solo es no disponible lo que
    # los datos marcan como ni de tienda ni online.
    disponible = datos.get("store") is not False or datos.get("online") is True
    return Articulo(
        tienda="lidl",
        id_tienda=str(datos["erpNumber"]),
        nombre=datos["title"].strip(),
        marca=_marca(datos),
        formato=formato,
        contenido=contenido,
        al_peso=al_peso,
        precio=precio,
        precio_unidad_base=_precio_unidad_base(precio, contenido, al_peso),
        en_oferta=en_oferta,
        texto_oferta=texto_oferta,
        precio_socio=precio_socio,
        disponible=disponible,
        url=BASE + datos["canonicalUrl"].split("#")[0],
        categoria=_categoria(datos),
        ean=None,
        fecha=fecha,
    )


def _articulos(lista_datos: list, fecha: str) -> list[Articulo]:
    if not lista_datos:
        # La búsqueda de Lidl es semántica y nunca está vacía.
        raise TiendaFallida("lidl: la búsqueda no trae productos")
    try:
        return [_a_articulo(d, fecha) for d in lista_datos]
    except _ERRORES_ESTRUCTURA as exc:
        raise TiendaFallida(f"lidl: artículo con estructura inesperada ({exc!r})") from None


def extraer_articulos_json(datos: dict, fecha: str) -> list[Articulo]:
    """Artículos de la respuesta JSON de la API de búsqueda."""
    if not isinstance(datos, dict) or not isinstance(datos.get("items"), list):
        raise TiendaFallida("lidl: respuesta de la API inesperada")
    lista = []
    for item in datos["items"]:
        if not isinstance(item, dict):
            raise TiendaFallida("lidl: item de la API inesperado")
        if item.get("type") != "product":
            continue
        gridbox = _get(item, "gridbox", "data")
        if not isinstance(gridbox, dict):
            raise TiendaFallida("lidl: producto sin gridbox.data")
        lista.append(gridbox)
    return _articulos(lista, fecha)


def _titulo(html: str) -> str:
    m = _RE_TITULO.search(html)
    return _html.unescape(m.group(1)).strip() if m else ""


def _sin_datos(html: str, que: str) -> Exception:
    """Página sin datos: fallo si es una página normal de Lidl, si no verificación."""
    titulo = _titulo(html)
    if re.search(r"lidl", titulo, re.IGNORECASE):
        return TiendaFallida(f"lidl: página «{titulo}» sin {que}")
    return VerificacionPendiente(f"lidl: título inesperado «{titulo}»")


def extraer_articulos(html: str, fecha: str) -> list[Articulo]:
    """Artículos de la página de búsqueda (atributos data-grid-data)."""
    casillas = _RE_CASILLA.findall(html)
    if not casillas:
        raise _sin_datos(html, "casillas de producto")
    try:
        datos = [json.loads(_html.unescape(c)) for c in casillas]
    except ValueError:
        raise TiendaFallida("lidl: casilla de producto ilegible") from None
    if not all(isinstance(d, dict) for d in datos):
        raise TiendaFallida("lidl: casilla de producto inesperada")
    return _articulos(datos, fecha)


def _ean_jsonld(html: str) -> str | None:
    for bruto in _RE_JSONLD.findall(html):
        try:
            datos = json.loads(bruto)
        except ValueError:
            continue
        for obj in datos if isinstance(datos, list) else [datos]:
            if isinstance(obj, dict) and obj.get("@type") == "Product":
                gtin = obj.get("gtin13")
                if isinstance(gtin, list):
                    gtin = gtin[0] if gtin else None
                if gtin:
                    return str(gtin)
    return None


def _ean_nuxt(html: str) -> str | None:
    """eans[0] del estado Nuxt (lista plana con referencias por índice)."""
    m = _RE_NUXT.search(html)
    if not m:
        return None
    try:
        datos = json.loads(m.group(1))
        for obj in datos:
            if isinstance(obj, dict) and isinstance(obj.get("eans"), int):
                valor = datos[datos[obj["eans"]][0]]
                if isinstance(valor, (str, int)) and valor:
                    return str(valor)
    except _ERRORES_ESTRUCTURA:
        pass
    return None


def extraer_ficha(html: str) -> Ficha:
    """Lidl no publica ingredientes; solo se saca el EAN."""
    ean = _ean_jsonld(html) or _ean_nuxt(html)
    if ean is None and not _RE_NUXT.search(html) and not _RE_JSONLD.search(html):
        raise _sin_datos(html, "datos de producto")
    return Ficha(ingredientes=None, ean=ean, fuente="lidl.es")


class Lidl:
    nombre = "lidl"
    solo_ofertas = True  # solo ofertas de la semana: las cestas la excluyen

    def __init__(self):
        self._pagina = None

    def preparar(self, contexto) -> None:
        self._pagina = contexto.new_page()
        self._pagina.goto(BASE + "/")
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
            raise VerificacionPendiente(f"lidl: la web respondió {estado}")
        if estado >= 500 or estado == 404:
            raise TiendaFallida(f"lidl: la web respondió {estado}")
        return self._pagina.content()

    def _buscar_api(self, termino: str, fecha: str) -> list[Articulo] | None:
        """None si la API no sirvió para esta búsqueda (hay que usar la página)."""
        url = (f"/q/api/search?assortment=ES&locale=es_ES&version=v2.0.0"
               f"&q={quote(termino)}")
        try:
            resp = self._pagina.evaluate(_JS_FETCH, url)
        except Exception:
            return None
        if not isinstance(resp, dict) or resp.get("status") != 200:
            return None  # incluye 403/429: se carga la página real
        try:
            return extraer_articulos_json(json.loads(resp.get("texto") or ""), fecha)
        except (ValueError, TiendaFallida):
            return None

    def buscar(self, termino: str) -> list[Articulo]:
        fecha = datetime.now().isoformat()
        articulos = self._buscar_api(termino, fecha)
        if articulos is not None:
            return articulos
        return extraer_articulos(self._cargar(f"{BASE}/q/search?q={quote(termino)}"), fecha)

    def ficha(self, articulo: Articulo) -> Ficha:
        return extraer_ficha(self._cargar(articulo.url))

    def verificacion_resuelta(self) -> bool:
        html = self._pagina.content()
        return "data-grid-data" in html or "__NUXT_DATA__" in html
