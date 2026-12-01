"""Limpia identificadores de sesion y datos antibot de fixtures guardados.

Uso: python tests/fixtures/limpiar.py FICHERO [FICHERO ...]
"""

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


def limpiar_html(texto: str) -> str:
    texto = _RE_IDS.sub(lambda m: '"%s":"REDACTED"' % m.group(1), texto)
    texto = _RE_AK.sub(lambda m: '"%s":""' % m.group(1), texto)
    texto = _RE_COOKIE.sub(lambda m: m.group(1) + "REDACTED", texto)
    texto = _RE_COOKIE_JSON.sub(lambda m: '"%s":"REDACTED"' % m.group(1), texto)
    return texto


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
    return malos


if __name__ == "__main__":
    for nombre in sys.argv[1:]:
        ruta = Path(nombre)
        original = ruta.read_text(encoding="utf-8")
        ruta.write_text(limpiar_html(original), encoding="utf-8", newline="")
        print(f"limpiado: {ruta}")
