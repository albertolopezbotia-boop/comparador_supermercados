"""Superfudis: peticiones y traductor (PoC, no producción). Desactivado por defecto en la CLI.

POR VALIDAR contra `/docs` del endpoint: el nombre del campo del cuerpo y la forma de la
respuesta (y si devuelve todas las tiendas en una petición). Sin EAN, CP ni fecha de precio
según la documentación pública.
"""

from datetime import datetime

from smart_shopping.integrations.poc.traduccion import Traduccion, traducir_items

PROVEEDOR = "superfudis"
VARIABLE_CLAVE = "SUPERFUDIS_API_KEY"  # opcional: la documentación no pide clave
BASE_URL = "https://supercomparador-i9tw.onrender.com"
RUTA = "/api/v1/compare-basket"
CAMPO_PRODUCTOS = "products"  # POR VALIDAR
LIMITE_PETICIONES = 15
MAX_PRODUCTOS = 10
PAUSA_S = 25  # 3 peticiones/min e IP


def traducir(cuerpo, *, ahora: datetime) -> Traduccion:
    return traducir_items(cuerpo, proveedor=PROVEEDOR, tienda=None, zona=None, ahora=ahora)
