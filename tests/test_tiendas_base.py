from datetime import datetime, timedelta

import pytest

from comparador.almacen import Almacen
from comparador.modelo import Articulo, Ficha
from comparador.tiendas.base import (
    Pausador, TiendaFallida, VerificacionPendiente, consultar,
)


def art(tienda, nombre="Leche", precio=1.0):
    return Articulo(
        tienda=tienda, id_tienda=f"{tienda}-{nombre}", nombre=nombre, marca=None,
        formato="1 l", contenido=None, al_peso=False, precio=precio,
        precio_unidad_base=None, en_oferta=False, texto_oferta=None,
        precio_socio=None, disponible=True, url="http://x", categoria=None,
        ean=None, fecha=datetime.now().isoformat(),
    )


class TiendaFalsa:
    def __init__(self, nombre, fallo_preparar=None, errores=(), pendiente=0):
        self.nombre = nombre
        self.fallo_preparar = fallo_preparar
        self.errores = set(errores)
        self.pendiente = pendiente  # nº de veces que buscar lanza VerificacionPendiente
        self.sondeos = 0
        self.resuelve_en = None  # nº de sondeo en que verificacion_resuelta pasa a True
        self.busquedas_pendientes = 0
        self.preparada = 0
        self.busquedas = []

    def preparar(self, contexto):
        self.preparada += 1
        if self.fallo_preparar:
            raise self.fallo_preparar

    def buscar(self, termino):
        if self.pendiente:
            self.pendiente -= 1
            self.busquedas_pendientes += 1
            raise VerificacionPendiente()
        self.busquedas.append(termino)
        if termino in self.errores:
            raise RuntimeError("boom")
        return [art(self.nombre, termino)]

    def verificacion_resuelta(self):
        self.sondeos += 1
        return self.resuelve_en is not None and self.sondeos >= self.resuelve_en

    def ficha(self, articulo):
        return Ficha(None, None, self.nombre)


class Reloj:
    def __init__(self):
        self.t = 0.0
        self.esperas = []

    def ahora(self):
        return self.t

    def dormir(self, s):
        self.esperas.append(s)
        self.t += s


@pytest.fixture
def almacen(tmp_path):
    a = Almacen(tmp_path / "t.db")
    yield a
    a.cerrar()


def pausador_nulo():
    return Pausador(0, 0, dormir=lambda s: None)


def test_tienda_que_falla_no_para_las_demas(almacen):
    mala = TiendaFalsa("mala", fallo_preparar=TiendaFallida("sin conexión"))
    buena = TiendaFalsa("buena")
    c = consultar([mala, buena], ["leche", "arroz"], almacen, False,
                  pausador=pausador_nulo())
    assert c.fallidas == {"mala": "sin conexión"}
    assert c.articulos[("buena", "leche")][0].nombre == "leche"
    assert ("buena", "arroz") in c.articulos
    assert mala.preparada == 1  # no se reintenta
    assert mala.busquedas == []


def test_fallo_en_un_termino_no_descarta_la_tienda(almacen):
    t = TiendaFalsa("t", errores={"leche"})
    c = consultar([t], ["leche", "arroz"], almacen, False, pausador=pausador_nulo())
    assert c.fallidas == {}
    assert c.articulos[("t", "leche")] == []
    assert len(c.articulos[("t", "arroz")]) == 1
    assert len(c.avisos) == 1 and "leche" in c.avisos[0] and "t" in c.avisos[0]


def test_usa_cache_reciente(almacen):
    t = TiendaFalsa("t")
    consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["leche"]
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["leche"]
    assert c.antiguos == set()
    assert len(c.articulos[("t", "leche")]) == 1
    consultar([t], ["leche"], almacen, True, pausador=pausador_nulo())
    assert t.busquedas == ["leche", "leche"]


def test_cache_caducada_se_vuelve_a_buscar(almacen):
    t = TiendaFalsa("t")
    vieja = datetime.now() - timedelta(hours=13)
    almacen.guardar_busqueda("t", "leche", [art("t")], ahora=vieja)
    consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["leche"]


def test_tienda_fallida_usa_ultimo_precio_marcado_antiguo(almacen):
    vieja = datetime.now() - timedelta(days=3)
    almacen.guardar_busqueda("mala", "leche", [art("mala", "vieja", 0.9)], ahora=vieja)
    mala = TiendaFalsa("mala", fallo_preparar=TiendaFallida("caída"))
    c = consultar([mala], ["leche", "arroz"], almacen, False, pausador=pausador_nulo())
    assert c.fallidas == {"mala": "caída"}
    assert c.articulos[("mala", "leche")][0].nombre == "vieja"
    assert c.antiguos == {("mala", "leche")}
    assert c.articulos[("mala", "arroz")] == []


def test_cualquier_excepcion_en_preparar_marca_fallida(almacen):
    mala = TiendaFalsa("mala", fallo_preparar=ValueError("raro"))
    c = consultar([mala], ["leche"], almacen, False, pausador=pausador_nulo())
    assert "raro" in c.fallidas["mala"]


def test_pausa_solo_entre_peticiones_a_la_misma_tienda(almacen):
    reloj = Reloj()
    p = Pausador(1.5, 3.0, dormir=reloj.dormir)
    a, b = TiendaFalsa("a"), TiendaFalsa("b")
    consultar([a, b], ["x", "y", "z"], almacen, False, pausador=p)
    # 3 peticiones por tienda -> 2 pausas por tienda
    assert len(reloj.esperas) == 4
    # con caché no hay pausas
    reloj.esperas.clear()
    consultar([a, b], ["x", "y", "z"], almacen, False, pausador=p)
    assert reloj.esperas == []


def test_pausador_respeta_rango():
    esperas = []
    p = Pausador(1.5, 3.0, dormir=esperas.append)
    for _ in range(50):
        p.esperar()
    assert len(esperas) == 50
    assert all(1.5 <= e <= 3.0 for e in esperas)
    assert len(set(esperas)) > 1


def pausador_con_reloj(reloj, paso=2.0):
    return Pausador(paso, paso, dormir=reloj.dormir)


def test_verificacion_resuelta_por_la_persona(almacen):
    reloj = Reloj()
    t = TiendaFalsa("t", pendiente=1)
    t.resuelve_en = 3
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_con_reloj(reloj),
                  espera_verificacion_s=120, reloj=reloj.ahora)
    assert c.fallidas == {}
    assert len(c.articulos[("t", "leche")]) == 1
    assert t.sondeos == 3
    assert t.busquedas_pendientes == 1 and t.busquedas == ["leche"]  # buscar 2 veces en total


def test_verificacion_sin_resolver_marca_fallida(almacen):
    reloj = Reloj()
    t = TiendaFalsa("t", pendiente=10**6)
    c = consultar([t], ["leche", "arroz"], almacen, False,
                  pausador=pausador_con_reloj(reloj),
                  espera_verificacion_s=0, reloj=reloj.ahora)
    assert c.fallidas == {"t": "verificación anti-robot sin resolver"}
    assert c.articulos[("t", "arroz")] == []
    assert t.busquedas_pendientes == 1  # buscar una sola vez


def test_no_se_busca_mientras_se_espera_la_verificacion(almacen):
    reloj = Reloj()
    t = TiendaFalsa("t", pendiente=10**6)
    consultar([t], ["leche"], almacen, False, pausador=pausador_con_reloj(reloj),
              espera_verificacion_s=30, reloj=reloj.ahora)
    assert t.busquedas_pendientes == 1 and t.busquedas == []
    assert t.sondeos >= 2
    assert 30 <= reloj.t < 34


def test_verificacion_que_reaparece_tras_resolver_marca_fallida(almacen):
    reloj = Reloj()
    t = TiendaFalsa("t", pendiente=2)
    t.resuelve_en = 1
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_con_reloj(reloj),
                  espera_verificacion_s=30, reloj=reloj.ahora)
    assert c.fallidas == {"t": "verificación anti-robot sin resolver"}


def test_tienda_fallida_usa_cache_reciente_como_fresca(almacen):
    almacen.guardar_busqueda("mala", "arroz", [art("mala", "fresca")])
    almacen.guardar_busqueda("mala", "leche", [art("mala", "vieja")],
                             ahora=datetime.now() - timedelta(days=3))
    mala = TiendaFalsa("mala", fallo_preparar=TiendaFallida("caída"))
    c = consultar([mala], ["leche", "arroz"], almacen, False, pausador=pausador_nulo())
    assert c.antiguos == {("mala", "leche")}
    assert c.articulos[("mala", "arroz")][0].nombre == "fresca"


# --- ayudas compartidas de navegador ---

class _Resp:
    def __init__(self, status):
        self.status = status


class _Pag:
    def __init__(self, fetch=None, banner=True):
        self.fetch, self.banner, self.clics = fetch, banner, []

    def wait_for_selector(self, selector, **kw):
        if not self.banner:
            raise TimeoutError("sin banner")

    def click(self, selector, **kw):
        self.clics.append(selector)

    def evaluate(self, js, arg=None):
        if isinstance(self.fetch, Exception):
            raise self.fetch
        return self.fetch


def test_rechazar_cookies():
    from comparador.tiendas.base import BOTON_RECHAZAR, rechazar_cookies
    p = _Pag()
    rechazar_cookies(p)
    assert p.clics == [BOTON_RECHAZAR]
    p = _Pag(banner=False)
    rechazar_cookies(p)
    assert p.clics == []


def test_rechazar_cookies_con_selector_propio():
    from comparador.tiendas.base import rechazar_cookies
    p = _Pag()
    rechazar_cookies(p, "#otro")
    assert p.clics == ["#otro"]


def test_texto_html():
    from comparador.tiendas.base import texto_html
    assert texto_html("<br>TOMATE, SAL.</br>") == "TOMATE, SAL."
    assert texto_html("<p>Agua</p><p><b>Huevo</b> ( 2 %) .</p>") == "Agua Huevo ( 2 %)."
    assert texto_html("a&amp;b&nbsp;c") == "a&b c"


def test_clasificar_estado():
    from comparador.tiendas.base import clasificar_estado
    clasificar_estado(_Resp(200))
    clasificar_estado(object())  # sin status: se asume 200
    for estado in (403, 429):
        with pytest.raises(VerificacionPendiente):
            clasificar_estado(_Resp(estado))
    for estado in (404, 500, 503):
        with pytest.raises(TiendaFallida):
            clasificar_estado(_Resp(estado))


def test_fetch_json():
    from comparador.tiendas.base import fetch_json
    assert fetch_json(_Pag({"status": 200, "texto": '{"a": 1}'}), "/x") == {"a": 1}
    for malo in ({"status": 403, "texto": "{}"}, {"status": 200, "texto": "<html>"},
                 {"status": 200, "texto": "[1]"}, {"status": 200, "texto": ""},
                 None, "x", RuntimeError("red")):
        assert fetch_json(_Pag(malo), "/x") is None
