"""Ingredientes desde Open Food Facts (API pública), con caché de 30 días.

La función HTTP es inyectable: `http(url, cabeceras, timeout) -> str` (cuerpo de la
respuesta; levanta una excepción ante errores de red o códigos de error). Por defecto
usa urllib. Las pruebas la sustituyen, así que no hay red en los tests.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from comparador.almacen import Almacen
from comparador.emparejar import normalizar, puntuar
from comparador.modelo import Articulo, Cantidad, ProductoLista

USER_AGENT = "comparador-super/0.1 (uso personal)"
BASE = "https://world.openfoodfacts.org"
TIMEOUT_S = 10
PAUSA_S = 1.0
CACHE_DIAS = 30
CANDIDATOS = 5
UMBRAL_NOMBRE = 75

_ultima_peticion: float | None = None


def _http_urllib(url: str, cabeceras: dict, timeout: float) -> str:
    """Devuelve el cuerpo; un 404 con cuerpo (producto no encontrado) no es un error."""
    peticion = urllib.request.Request(url, headers=cabeceras)
    try:
        with urllib.request.urlopen(peticion, timeout=timeout) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return e.read().decode("utf-8")
        raise


def _texto(producto) -> str | None:
    if not isinstance(producto, dict):
        return None
    for campo in ("ingredients_text_es", "ingredients_text"):
        valor = producto.get(campo)
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    return None


class _Fallo(Exception):
    pass


def _consultar(url: str, http, dormir) -> dict:
    """Petición real con pausa mínima; cualquier problema levanta _Fallo."""
    global _ultima_peticion
    if _ultima_peticion is not None:
        espera = PAUSA_S - (time.monotonic() - _ultima_peticion)
        if espera > 0:
            dormir(espera)
    try:
        cuerpo = http(url, {"User-Agent": USER_AGENT}, TIMEOUT_S)
        datos = json.loads(cuerpo)
    except Exception as e:  # red, 503, tiempo agotado o JSON mal formado
        raise _Fallo(str(e)) from e
    finally:
        _ultima_peticion = time.monotonic()
    if not isinstance(datos, dict):
        raise _Fallo("respuesta inesperada")
    return datos


def _por_ean(ean: str, http, dormir) -> str | None:
    url = f"{BASE}/api/v2/product/{urllib.parse.quote(ean)}.json?fields=ingredients_text_es,ingredients_text"
    return _texto(_consultar(url, http, dormir).get("product"))


def _coincide_nombre(nombre: str, nombre_off: str) -> bool:
    """Reutiliza el emparejador: ¿el producto de OFF corresponde al nombre buscado?"""
    producto = ProductoLista(0, nombre, Cantidad(1, "ud"), "", None, True, "")
    articulo = Articulo(
        tienda="off", id_tienda="", nombre=nombre_off, marca=None, formato="",
        contenido=None, al_peso=False, precio=0.0, precio_unidad_base=None,
        en_oferta=False, texto_oferta=None, precio_socio=None, disponible=True,
        url="", categoria=None, ean=None, fecha="",
    )
    return puntuar(producto, articulo) >= UMBRAL_NOMBRE


def _por_nombre(nombre: str, http, dormir) -> str | None:
    consulta = urllib.parse.urlencode({
        "search_terms": nombre, "countries_tags_en": "spain", "page_size": CANDIDATOS,
        "fields": "ingredients_text_es,ingredients_text,product_name", "json": 1,
    })
    datos = _consultar(f"{BASE}/cgi/search.pl?{consulta}", http, dormir)
    productos = datos.get("products")
    if not isinstance(productos, list):
        raise _Fallo("respuesta sin products")
    for p in productos:
        if not isinstance(p, dict):
            continue
        nombre_off = p.get("product_name")
        if isinstance(nombre_off, str) and _coincide_nombre(nombre, nombre_off):
            texto = _texto(p)
            if texto:
                return texto
    return None


def buscar_ingredientes_off_detalle(
        ean: str | None, nombre: str, almacen: Almacen, http=_http_urllib, *,
        dormir=time.sleep, ahora: datetime | None = None,
) -> tuple[str | None, str | None]:
    """(ingredientes, fuente) con fuente «off:ean», «off:nombre» o None.

    Aciertos y fallos se cachean 30 días; los errores de red o de formato devuelven
    (None, None) sin cachear (se reintentan)."""
    pasos = []
    if ean:
        pasos.append(("off:ean", f"ean:{ean}", lambda: _por_ean(ean, http, dormir)))
    if normalizar(nombre or ""):
        pasos.append(("off:nombre", f"nombre:{normalizar(nombre)}",
                      lambda: _por_nombre(nombre, http, dormir)))
    for fuente, clave, buscar in pasos:
        vigente, texto = almacen.off_reciente(clave, CACHE_DIAS, ahora=ahora)
        if not vigente:
            try:
                texto = buscar()
            except _Fallo:
                return None, None
            almacen.guardar_off(clave, texto, ahora=ahora)
        if texto:
            return texto, fuente
    return None, None


def buscar_ingredientes_off(ean: str | None, nombre: str, almacen: Almacen,
                            http=_http_urllib, *, dormir=time.sleep,
                            ahora: datetime | None = None) -> str | None:
    """Solo los ingredientes (ver buscar_ingredientes_off_detalle)."""
    return buscar_ingredientes_off_detalle(
        ean, nombre, almacen, http, dormir=dormir, ahora=ahora)[0]
