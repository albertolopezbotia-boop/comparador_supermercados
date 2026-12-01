"""Limpia identificadores de sesion y datos antibot de fixtures guardados.

Uso:
    python tests/fixtures/limpiar.py FICHERO [FICHERO ...]
    python tests/fixtures/limpiar.py --recortar-lidl-busqueda FICHERO.html [...]
    python tests/fixtures/limpiar.py --recortar-lidl-ficha FICHERO.html [...]
    python tests/fixtures/limpiar.py --podar-json FICHERO.json [...]
    python tests/fixtures/limpiar.py --podar-condis-json FICHERO.json [...]
    python tests/fixtures/limpiar.py --recortar-condis-ficha FICHERO.html [...]
    python tests/fixtures/limpiar.py --compactar-condis-busqueda FICHERO.html [...]

Los modos --recortar/--podar reducen el fixture a lo que lleva datos de producto.
"""

import html
import json
import re
import sys
from pathlib import Path

_VALOR = r'"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?'
_IDS = ("cart_id", "session_id", "customer_id")
_AKAMAI = ("ak.ak", "ak.rid", "ak.t", "ak.cport")
_COOKIES = ("_abck", "bm_sz", "bm_sv")

_RE_IDS = re.compile(r'"(%s)"\s*:\s*(?:%s)' % ("|".join(_IDS), _VALOR))
_RE_AK = re.compile(r'"(%s)"\s*:\s*(?:%s)' % ("|".join(re.escape(k) for k in _AKAMAI), _VALOR))
_RE_COOKIE = re.compile(r'(\b(?:%s)=)[^;"\\\s<]+' % "|".join(_COOKIES))
_RE_COOKIE_JSON = re.compile(r'"(%s)"\s*:\s*"(?:[^"\\]|\\.)+"' % "|".join(_COOKIES))
# Condis: el estado de Next.js va como cadena JSON escapada (\"clave\":\"valor\") dentro de <script>.
_IDS_ESCAPADOS = ("customerId", "sessionIdInformation", "ssId", "token", "sessionToken")
_RE_IDS_ESC = re.compile(r'\\"(%s)\\":\\"([^\\"]*)\\"' % "|".join(_IDS_ESCAPADOS))


def limpiar_html(texto: str) -> str:
    texto = _RE_IDS.sub(lambda m: '"%s":"REDACTED"' % m.group(1), texto)
    texto = _RE_AK.sub(lambda m: '"%s":""' % m.group(1), texto)
    texto = _RE_COOKIE.sub(lambda m: m.group(1) + "REDACTED", texto)
    texto = _RE_COOKIE_JSON.sub(lambda m: '"%s":"REDACTED"' % m.group(1), texto)
    texto = _RE_IDS_ESC.sub(lambda m: '\\"%s\\":\\"%s\\"' % (m.group(1), "REDACTED" if m.group(2) else ""), texto)
    return texto


# Claves de pura analitica o ruido (puntuaciones cifradas, seguimiento, imagenes duplicadas).
CLAVES_ANALITICA = (
    "xPayload", "tracking", "hashParams", "relevancyScore", "keywordScore", "keywordScoreRaw",
    "semanticScore", "ratingScore", "freshnessScore", "searchHubImpressions", "searchHubClicks",
    "searchHubCarts", "businessRuleFactor", "imageList_V1", "imageList_V2", "cutoutimageV2",
    "criteoRetailerVisitorId",
)
# Mapa provincia -> region de precio: pesa 8 KB por producto; se conserva solo en el primero.
CLAVE_REGIONES = "regionsV2"

PATRON_CASILLA = r'<div[^>]*data-grid-data="[^"]*"[^>]*>'
PATRONES_FICHA = (
    r'<script[^>]*id="__NUXT_DATA__"[^>]*>.*?</script>',
    r'<script type="application/ld\+json">\{"@context":"http://schema.org","@type":"Product".*?</script>',
)


def podar_json(obj, claves=CLAVES_ANALITICA):
    """Quita recursivamente las claves de analitica de un objeto JSON ya cargado."""
    if isinstance(obj, dict):
        return {k: podar_json(v, claves) for k, v in obj.items() if k not in claves}
    if isinstance(obj, list):
        return [podar_json(v, claves) for v in obj]
    return obj


# Condis (api.empathy.co): URLs de seguimiento por producto y facetas de filtros.
CLAVES_ANALITICA_CONDIS = ("tagging", "facets")
PATRONES_FICHA_CONDIS = (
    r'<h1[^>]*>.*?</h1>',
    r'<script>self\.__next_f\.push\((?:(?!</script>).)*productInformation(?:(?!</script>).)*</script>',
)


def podar_json_condis(texto: str) -> str:
    """Poda una respuesta de la API de busqueda de Condis (Empathy)."""
    datos = podar_json(json.loads(texto), CLAVES_ANALITICA_CONDIS)
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":"))


def compactar_condis_busqueda(texto: str) -> str:
    """Quita de las tarjetas de producto de Condis lo que no lleva datos (imagenes, botones, estilos)."""
    texto = re.sub(r"<svg.*?</svg>", "", texto, flags=re.S)
    texto = re.sub(r"<button.*?</button>", "", texto, flags=re.S)
    texto = re.sub(r'\s(?:srcset|style|loading|decoding|data-nimg|width|height)="[^"]*"', "", texto)
    return texto


def _quitar_regiones_repetidas(items_datos: list[dict]) -> None:
    for d in items_datos[1:]:
        d.pop(CLAVE_REGIONES, None)


def podar_json_busqueda(texto: str) -> str:
    """Poda una respuesta de la API de busqueda de Lidl."""
    datos = podar_json(json.loads(texto))
    _quitar_regiones_repetidas([i["gridbox"]["data"] for i in datos.get("items", [])
                                if isinstance(i.get("gridbox"), dict) and "data" in i["gridbox"]])
    return json.dumps(datos, ensure_ascii=False, separators=(",", ":"))


def recortar_html(texto: str, conservar: list[str] | tuple[str, ...]) -> str:
    """Deja solo los fragmentos que casan con alguno de los patrones `conservar`.

    Conserva el titulo. Si un fragmento es una etiqueta con `data-grid-data`, poda
    sus claves de analitica y la cierra. El resultado es un HTML minimo.
    """
    titulo = re.search(r"<title>.*?</title>", texto, re.S)
    partes = []
    primero = True
    for patron in conservar:
        for m in re.finditer(patron, texto, re.S):
            frag = m.group(0)
            g = re.search(r'data-grid-data="([^"]*)"', frag)
            if g:
                datos = podar_json(json.loads(html.unescape(g.group(1))))
                if not primero:
                    datos.pop(CLAVE_REGIONES, None)
                primero = False
                nuevo = html.escape(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), quote=True)
                frag = frag.replace(g.group(0), 'data-grid-data="%s"' % nuevo)
                frag = re.sub(r'\s(?:data-v-[\w-]+="")', "", frag) + "</div>"
            partes.append(frag)
    cuerpo = chr(10).join(partes)
    cabeza = titulo.group(0) if titulo else ""
    return (f'<!DOCTYPE html><html lang="es-ES"><head><meta charset="utf-8">{cabeza}</head>'
            f"<body>{chr(10)}{cuerpo}{chr(10)}</body></html>{chr(10)}")


def valores_sin_limpiar(texto: str) -> list[str]:
    """Devuelve las claves sensibles que aun tienen un valor real."""
    malos = []
    for m in _RE_IDS.finditer(texto):
        if not m.group(0).endswith(('"REDACTED"', '""')):
            malos.append(m.group(1))
    for m in _RE_AK.finditer(texto):
        if not m.group(0).endswith('""'):
            malos.append(m.group(1))
    for m in _RE_COOKIE.finditer(texto):
        if not m.group(0).endswith("=REDACTED"):
            malos.append(m.group(1))
    for m in _RE_COOKIE_JSON.finditer(texto):
        if not m.group(0).endswith('"REDACTED"'):
            malos.append(m.group(1))
    for m in _RE_IDS_ESC.finditer(texto):
        if m.group(2) not in ("", "REDACTED"):
            malos.append(m.group(1))
    return malos


if __name__ == "__main__":
    modo, ficheros = None, sys.argv[1:]
    if ficheros and ficheros[0].startswith("--"):
        modo, ficheros = ficheros[0], ficheros[1:]
    for nombre in ficheros:
        ruta = Path(nombre)
        texto = ruta.read_text(encoding="utf-8")
        if modo == "--recortar-lidl-busqueda":
            texto = recortar_html(texto, [PATRON_CASILLA])
        elif modo == "--recortar-lidl-ficha":
            texto = recortar_html(texto, PATRONES_FICHA)
        elif modo == "--podar-json":
            texto = podar_json_busqueda(texto)
        elif modo == "--podar-condis-json":
            texto = podar_json_condis(texto)
        elif modo == "--recortar-condis-ficha":
            texto = recortar_html(texto, PATRONES_FICHA_CONDIS)
        elif modo == "--compactar-condis-busqueda":
            texto = compactar_condis_busqueda(texto)
        elif modo is not None:
            raise SystemExit(f"modo desconocido: {modo}")
        ruta.write_text(limpiar_html(texto), encoding="utf-8", newline="")
        print(f"{'limpiado' if modo is None else modo[2:]}: {ruta}")
