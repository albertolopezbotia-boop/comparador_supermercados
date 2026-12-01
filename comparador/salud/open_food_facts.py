"""Ingredientes desde Open Food Facts (API pública), con caché de 30 días."""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from comparador.almacen import Almacen
from comparador.emparejar import normalizar

USER_AGENT = "comparador-super/0.1 (uso personal)"
BASE = "https://world.openfoodfacts.org"
TIMEOUT_S = 10
PAUSA_S = 1.0
CACHE_DIAS = 30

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


def _por_nombre(nombre: str, http, dormir) -> str | None:
    consulta = urllib.parse.urlencode({
        "search_terms": nombre, "countries_tags_en": "spain", "page_size": 1,
        "fields": "ingredients_text_es,ingredients_text,product_name", "json": 1,
    })
    datos = _consultar(f"{BASE}/cgi/search.pl?{consulta}", http, dormir)
    productos = datos.get("products")
    if not isinstance(productos, list):
        raise _Fallo("respuesta sin products")
    return _texto(productos[0]) if productos else None


def buscar_ingredientes_off(ean: str | None, nombre: str, almacen: Almacen,
                            http=_http_urllib, *, dormir=time.sleep,
                            ahora: datetime | None = None) -> str | None:
    """Ingredientes por EAN y luego por nombre. Aciertos y fallos se cachean 30 días;
    los errores de red o de formato devuelven None sin cachear (se reintentan)."""
    pasos = []
    if ean:
        pasos.append((f"ean:{ean}", lambda: _por_ean(ean, http, dormir)))
    nombre_norm = normalizar(nombre or "")
    if nombre_norm:
        pasos.append((f"nombre:{nombre_norm}", lambda: _por_nombre(nombre_norm, http, dormir)))
    for clave, buscar in pasos:
        vigente, texto = almacen.off_reciente(clave, CACHE_DIAS, ahora=ahora)
        if not vigente:
            try:
                texto = buscar()
            except _Fallo:
                return None
            almacen.guardar_off(clave, texto, ahora=ahora)
        if texto:
            return texto
    return None
