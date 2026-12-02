"""Cliente HTTP mínimo (PoC, no producción) con transporte inyectable, sobre urllib.

La clave va solo en la cabecera, nunca en la URL, y se redacta en `repr`, logs y errores.
Los errores se mapean a los del contrato (`integrations.contrato`).
"""

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from smart_shopping.integrations.contrato import (
    LimiteExcedido, NoDisponible, RespuestaInvalida, TiempoAgotado,
)

registro = logging.getLogger("poc.http")

_SENSIBLES = frozenset({"x-api-key", "authorization", "cookie", "set-cookie",
                        "proxy-authorization"})


def redactar_cabeceras(cabeceras: Mapping[str, str]) -> dict[str, str]:
    return {k: ("***" if k.lower() in _SENSIBLES else v) for k, v in cabeceras.items()}


@dataclass(frozen=True)
class Peticion:
    metodo: str
    url: str
    cabeceras: Mapping[str, str] = field(repr=False)
    cuerpo: bytes | None = field(default=None, repr=False)
    timeout_s: float = 10.0

    def __repr__(self) -> str:
        return (f"Peticion({self.metodo} {self.url} "
                f"cabeceras={redactar_cabeceras(self.cabeceras)})")

    __str__ = __repr__


@dataclass(frozen=True)
class Respuesta:
    estado: int
    cuerpo: bytes = field(repr=False, default=b"")


Transporte = Callable[[Peticion], Respuesta]


class _SinRedirecciones(urllib.request.HTTPRedirectHandler):
    """No sigue ninguna redirección: la 3xx llega como HTTPError y la clave no sale del host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_SinRedirecciones)


def transporte_urllib(peticion: Peticion) -> Respuesta:
    """Transporte real. Los 3xx/4xx/5xx se devuelven como Respuesta (nunca se siguen redirecciones);
    los fallos de red, como OSError."""
    req = urllib.request.Request(peticion.url, data=peticion.cuerpo,
                                 headers=dict(peticion.cabeceras), method=peticion.metodo)
    try:
        with _OPENER.open(req, timeout=peticion.timeout_s) as r:  # noqa: S310
            return Respuesta(r.status, r.read())
    except urllib.error.HTTPError as e:
        return Respuesta(e.code, e.read())
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError):
            raise TimeoutError("timeout") from None
        raise ConnectionError(type(e.reason).__name__) from None


class AutenticacionRechazada(NoDisponible):
    """401/403: la clave no vale. Es un NoDisponible del contrato, pero detiene la PoC."""


class ClienteHttp:
    def __init__(self, base_url: str, transporte: Transporte, clave: str | None = None,
                 cabecera_clave: str = "x-api-key", timeout_s: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self._transporte = transporte
        self._clave = clave
        self._cabecera_clave = cabecera_clave
        self.timeout_s = timeout_s

    def __repr__(self) -> str:
        return f"ClienteHttp({self.base_url!r}, clave={'***' if self._clave else None})"

    __str__ = __repr__

    def get_json(self, ruta: str, parametros: Mapping[str, str] | None = None):
        url = self.base_url + ruta
        if parametros:
            url += "?" + urllib.parse.urlencode(parametros)
        return self._enviar("GET", url, None)

    def post_json(self, ruta: str, cuerpo: Mapping):
        return self._enviar("POST", self.base_url + ruta, json.dumps(cuerpo).encode())

    def _enviar(self, metodo: str, url: str, cuerpo: bytes | None):
        cabeceras = {"Accept": "application/json"}
        if cuerpo is not None:
            cabeceras["Content-Type"] = "application/json"
        if self._clave:
            if self._clave in url:
                raise ValueError("la clave no puede ir en la URL")
            cabeceras[self._cabecera_clave] = self._clave
        peticion = Peticion(metodo, url, cabeceras, cuerpo, self.timeout_s)
        try:
            respuesta = self._transporte(peticion)
        except TimeoutError:
            raise TiempoAgotado("la consulta superó el timeout") from None
        except Exception as e:  # el mensaje original podría contener datos sensibles
            raise NoDisponible(f"fallo de transporte ({type(e).__name__})") from None
        estado = respuesta.estado
        registro.debug("%s %s -> %s", metodo, url.split("?")[0], estado)
        if 300 <= estado < 400:  # no se siguen: reenviaría la clave a otro destino
            raise RespuestaInvalida(f"redirección no admitida (HTTP {estado})")
        if estado in (401, 403):
            raise AutenticacionRechazada(f"autenticación rechazada (HTTP {estado})")
        if estado == 429:
            raise LimiteExcedido("el proveedor limita las consultas (HTTP 429)")
        if estado >= 500:
            raise NoDisponible(f"error del servicio (HTTP {estado})")
        if estado >= 400:
            raise NoDisponible(f"petición rechazada (HTTP {estado})")
        try:
            return json.loads(respuesta.cuerpo)
        except ValueError:
            raise RespuestaInvalida("la respuesta no es JSON") from None
