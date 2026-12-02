"""Tienda Mercadona (tienda.mercadona.es), «con coche»: búsqueda por la API de Algolia propia.

`POST https://tornillos.mercadona.es/search` no necesita clave, pero solo responde
desde el navegador (cookies del perfil): se llama con `contexto.request.post`. Cada
resultado ya trae EAN e ingredientes, así que `ficha` sale del propio resultado.
"""

import re
from datetime import datetime

from comparador.modelo import Articulo, Cantidad, Ficha
from comparador.tiendas.base import (
    JS_FETCH, TiendaFallida, VerificacionPendiente, fetch_json, post_json,
    rechazar_cookies, texto_html,
)

BASE = "https://tienda.mercadona.es"
API_BUSQUEDA = "https://tornillos.mercadona.es/search"
CP = "08830"
ALMACEN = "bcn1"  # almacén que sirve el 08830 (Sant Boi de Llobregat)
BOTON_RECHAZAR = 'role=button[name="Rechazar"]'
CAMPO_CP = 'role=textbox[name="Código postal"]'
BOTON_CONTINUAR = 'role=button[name="Continuar"]'
# Solo marcadores específicos: «verifica» a secas sale en textos normales de la tienda.
_RE_DESAFIO_TEXTO = re.compile(
    r"uso indebido del servicio|(?:confirma|verifica) que (?:no )?eres (?:un )?(?:robot|humano)"
    r"|no soy un robot|verificaci[oó]n de seguridad|just a moment|checking your browser"
    r"|access denied|are you a human|pardon our interruption", re.IGNORECASE)
_RE_DESAFIO_TITULO = re.compile(
    r"just a moment|access denied|attention required|robot check|challenge|captcha",
    re.IGNORECASE)
_ERRORES_ESTRUCTURA = (KeyError, TypeError, AttributeError, ValueError, IndexError)
_FACTOR_BASE = {"kg": ("g", 1000), "l": ("ml", 1000), "ud": ("ud", 1)}


def _numero(texto) -> float:
    return float(str(texto).strip())


def _contenido(unidad_tam, formato) -> Cantidad | None:
    """Cantidad total del envase; None si falta el tamaño o la unidad no se conoce."""
    base = _FACTOR_BASE.get(str(formato).lower())
    if unidad_tam is None or base is None or float(unidad_tam) <= 0:
        return None
    total = round(float(unidad_tam) * base[1], 6)
    return Cantidad(int(total) if total == int(total) else total, base[0])


def _legible(c: Cantidad) -> str:
    valor = c.valor
    if c.unidad in ("g", "ml") and valor >= 1000:
        valor, unidad = valor / 1000, "kg" if c.unidad == "g" else "l"
    else:
        unidad = c.unidad
    return f"{valor:g} {unidad}".replace(".", ",")


def _formato(pi: dict, contenido: Cantidad | None) -> str:
    if contenido is None:
        return ""
    unidades, cada = pi.get("total_units"), _contenido(pi.get("pack_size"), pi.get("size_format"))
    if pi.get("is_pack") and unidades and cada is not None and unidades > 1:
        return f"{unidades} x {_legible(cada)}"
    return _legible(contenido)


def _categoria(item: dict) -> str | None:
    nombres, nivel = [], item.get("categories")
    while isinstance(nivel, list) and nivel:
        nombres.append(nivel[0]["name"])
        nivel = nivel[0].get("categories")
    return " > ".join(nombres) or None


def _precio_base(pi: dict) -> float | None:
    """€/kg, €/l o €/ud; en huevos (`dz`, `dc`) el importe es por docena."""
    if pi.get("reference_price") is None:
        return None
    valor = _numero(pi["reference_price"])
    formato = str(pi.get("reference_format") or "").lower()
    if formato in ("dz", "dc"):
        return valor / 12
    return valor if formato in ("kg", "l", "ud") else None


def _a_articulo(item: dict, fecha: str) -> Articulo:
    pi = item["price_instructions"]
    precio = _numero(pi["unit_price"])
    contenido = _contenido(pi.get("unit_size"), pi.get("size_format"))
    precio_base = _precio_base(pi)
    al_peso = False
    if item.get("is_bulk") and (not pi.get("approx_size") or contenido is None):
        # Sin peso aproximado de la pieza: se vende al peso y `precio` es el €/kg.
        if precio_base is None or str(pi.get("reference_format")).lower() != "kg":
            raise ValueError("producto al peso sin precio por kilo")
        al_peso, contenido, precio = True, None, precio_base
    elif precio <= 0:
        raise ValueError("precio no positivo")
    anterior = pi.get("previous_unit_price")
    en_oferta = anterior is not None and _numero(anterior) > _numero(pi["unit_price"])
    marca = (item.get("brand") or "").strip()
    return Articulo(
        tienda="mercadona",
        id_tienda=str(item["id"]),
        nombre=" ".join(item["display_name"].split()),
        marca=marca or None,
        formato=_formato(pi, contenido),
        contenido=contenido,
        al_peso=al_peso,
        precio=precio,
        precio_unidad_base=precio_base,
        en_oferta=en_oferta,
        texto_oferta=(f"Antes {_numero(anterior):.2f} €".replace(".", ",") if en_oferta else None),
        precio_socio=None,
        disponible=bool(item.get("published")) and item.get("unavailable_from") is None,
        url=item["share_url"],
        categoria=_categoria(item),
        ean=item.get("ean") or None,
        fecha=fecha,
    )


def extraer_articulos_json(datos: dict, fecha: str) -> list[Articulo]:
    """Artículos de la respuesta de la búsqueda; un resultado mal formado se descarta."""
    hits = datos.get("hits") if isinstance(datos, dict) else None
    if not isinstance(hits, list):
        raise TiendaFallida("mercadona: respuesta de la API inesperada")
    articulos = []
    for item in hits:
        try:
            articulos.append(_a_articulo(item, fecha))
        except _ERRORES_ESTRUCTURA:
            continue
    if hits and not articulos:
        raise TiendaFallida("mercadona: la búsqueda no trae productos utilizables")
    return articulos


def extraer_ficha(item: dict) -> Ficha:
    """Ficha de un resultado de la búsqueda o de la API de producto (misma estructura)."""
    try:
        bruto = (item.get("nutrition_information") or {}).get("ingredients")
        ingredientes = texto_html(bruto) if isinstance(bruto, str) else ""
        return Ficha(ingredientes=ingredientes or None, ean=item.get("ean") or None,
                     fuente="mercadona.es")
    except AttributeError:
        raise TiendaFallida("mercadona: ficha inesperada") from None


class Mercadona:
    nombre = "mercadona"
    solo_ofertas = False
    con_coche = True  # cesta propia, fuera de la combinada de tiendas cercanas

    def __init__(self, almacen: str = ALMACEN, cp: str = CP):
        self.almacen = almacen
        self.cp = cp
        self._pagina = None
        self._contexto = None
        self._hits: dict[str, dict] = {}  # resultados de esta ejecución, por id

    def preparar(self, contexto) -> None:
        self._contexto = contexto
        self._pagina = contexto.new_page()
        self._pagina.goto(BASE + "/")
        rechazar_cookies(self._pagina, BOTON_RECHAZAR)
        self._fijar_codigo_postal()

    def _fijar_codigo_postal(self) -> None:
        """Si sale el diálogo «Introduce tu código postal», lo rellena. No es obligatorio:
        la búsqueda envía el almacén en cada petición."""
        try:
            self._pagina.wait_for_selector(CAMPO_CP, state="visible", timeout=3000)
        except Exception:
            return
        self._pagina.fill(CAMPO_CP, self.cp)
        self._pagina.click(BOTON_CONTINUAR)

    def _hay_desafio(self) -> bool:
        try:
            if _RE_DESAFIO_TITULO.search(self._pagina.title() or ""):
                return True
            return bool(_RE_DESAFIO_TEXTO.search(self._pagina.inner_text("body") or ""))
        except Exception:
            return False

    def buscar(self, termino: str) -> list[Articulo]:
        fecha = datetime.now().isoformat()
        cuerpo = {"query": termino, "wh": self.almacen, "lang": "es"}
        try:
            datos = post_json(self._contexto.request, API_BUSQUEDA, cuerpo)
        except VerificacionPendiente as exc:
            if self._hay_desafio():
                raise VerificacionPendiente(f"mercadona: {exc}") from None
            # 403 «uso indebido del servicio» sin verificación que resolver
            raise TiendaFallida(f"mercadona: {exc} (uso indebido del servicio)") from None
        except TiendaFallida as exc:
            raise TiendaFallida(f"mercadona: {exc}") from None
        articulos = extraer_articulos_json(datos, fecha)
        hits = {str(h["id"]): h for h in datos["hits"] if isinstance(h, dict) and "id" in h}
        self._hits.update(hits)
        return articulos

    def ficha(self, articulo: Articulo) -> Ficha:
        item = self._hits.get(articulo.id_tienda)
        if item is None:  # artículo de la caché de búsquedas: se pide la ficha a la API
            url = f"{BASE}/api/products/{articulo.id_tienda}/?lang=es&wh={self.almacen}"
            item = fetch_json(self._pagina, url)
            if item is None:
                raise TiendaFallida(f"mercadona: no se pudo leer la ficha {articulo.id_tienda}")
        ficha = extraer_ficha(item)
        return Ficha(ficha.ingredientes, ficha.ean or articulo.ean, ficha.fuente)

    def verificacion_resuelta(self) -> bool:
        return not self._hay_desafio()
