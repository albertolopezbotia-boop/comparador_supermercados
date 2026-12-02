"""PoC Hito 0: el transporte real no sigue redirecciones ni reenvía la clave (solo localhost)."""

import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from smart_shopping.integrations.contrato import NoDisponible, RespuestaInvalida
from smart_shopping.integrations.poc.cliente_http import ClienteHttp, transporte_urllib

CLAVE = "clave-SECRETA-0123456789"


@contextmanager
def _servidor(manejador):
    srv = HTTPServer(("127.0.0.1", 0), manejador)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    try:
        yield srv.server_address[1]
    finally:
        srv.shutdown()
        srv.server_close()
        hilo.join(timeout=5)


def _destino(vistas):
    class Destino(BaseHTTPRequestHandler):
        def do_GET(self):
            vistas.append(dict(self.headers))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *a):
            pass
    return Destino


def _origen(location, vistas, estado=302):
    class Origen(BaseHTTPRequestHandler):
        def do_GET(self):
            vistas.append(dict(self.headers))
            self.send_response(estado)
            self.send_header("Location", location())
            self.end_headers()

        def log_message(self, *a):
            pass
    return Origen


@pytest.mark.parametrize("estado", [301, 302, 303, 307, 308])
def test_no_sigue_redirecciones_a_otro_host_ni_filtra_la_clave(estado):
    en_destino, en_origen = [], []
    with _servidor(_destino(en_destino)) as puerto_destino:
        loc = lambda: f"http://localhost:{puerto_destino}/robo"  # host distinto de 127.0.0.1
        with _servidor(_origen(loc, en_origen, estado)) as puerto:
            c = ClienteHttp(f"http://127.0.0.1:{puerto}", transporte_urllib, clave=CLAVE)
            with pytest.raises((RespuestaInvalida, NoDisponible)) as e:
                c.get_json("/x")
    assert en_destino == []  # el destino de la redirección nunca recibió nada
    assert len(en_origen) == 1 and {k.lower(): v for k, v in en_origen[0].items()}.get("x-api-key") == CLAVE
    assert CLAVE not in str(e.value) and CLAVE not in repr(e.value)
    assert "localhost" not in str(e.value)


def test_una_respuesta_3xx_es_error_del_contrato_aunque_no_haya_location():
    vistas = []
    with _servidor(_origen(lambda: "/otra", vistas)) as puerto:
        c = ClienteHttp(f"http://127.0.0.1:{puerto}", transporte_urllib, clave=CLAVE)
        with pytest.raises((RespuestaInvalida, NoDisponible), match="redirecci"):
            c.get_json("/x")
