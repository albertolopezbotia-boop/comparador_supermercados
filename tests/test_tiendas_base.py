from datetime import datetime, timedelta

import pytest

from comparador.almacen import Almacen
from comparador.modelo import Articulo, Ficha
from comparador.tiendas.base import (
    LectorFichas, Pausador, TiendaFallida, VerificacionPendiente, consultar,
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


class _Solicitante:
    def __init__(self, respuesta):
        self.respuesta = respuesta
        self.llamadas = []

    def post(self, url, **kw):
        self.llamadas.append((url, kw))
        if isinstance(self.respuesta, Exception):
            raise self.respuesta
        return self.respuesta


class _RespJson:
    def __init__(self, status=200, datos=None, error=False):
        self.status, self.datos, self.error = status, datos, error

    def json(self):
        if self.error:
            raise ValueError("no es JSON")
        return self.datos


def test_post_json_envia_el_cuerpo_y_devuelve_el_objeto():
    from comparador.tiendas.base import post_json
    s = _Solicitante(_RespJson(datos={"hits": []}))
    assert post_json(s, "https://x.es/search", {"query": "a"}) == {"hits": []}
    (url, kw), = s.llamadas
    assert url == "https://x.es/search" and kw["data"] == {"query": "a"}
    assert kw["headers"] == {"content-type": "application/json"}


def test_post_json_clasifica_el_estado():
    from comparador.tiendas.base import post_json
    for estado in (403, 429):
        with pytest.raises(VerificacionPendiente):
            post_json(_Solicitante(_RespJson(estado)), "/x", {})
    for estado in (404, 500, 400):
        with pytest.raises(TiendaFallida):
            post_json(_Solicitante(_RespJson(estado)), "/x", {})


def test_post_json_respuesta_que_no_es_un_objeto_json():
    from comparador.tiendas.base import post_json
    for r in (_RespJson(error=True), _RespJson(datos=[1])):
        with pytest.raises(TiendaFallida):
            post_json(_Solicitante(r), "/x", {})


# --- fichas por la misma pestaña y pausas ---

class TiendaFichas(TiendaFalsa):
    def __init__(self, nombre, fallos_ficha=None, **kw):
        super().__init__(nombre, **kw)
        self.fallos_ficha = dict(fallos_ficha or {})  # nombre del artículo -> excepción
        self.fichas = []
        self.pendiente_ficha = 0

    def ficha(self, articulo):
        if self.pendiente_ficha:
            self.pendiente_ficha -= 1
            raise VerificacionPendiente()
        self.fichas.append(articulo.nombre)
        if articulo.nombre in self.fallos_ficha:
            raise self.fallos_ficha[articulo.nombre]
        return Ficha(f"ingredientes de {articulo.nombre}", "84", self.nombre)


def test_ficha_usa_cache_de_30_dias(almacen):
    t = TiendaFichas("t")
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    lector = LectorFichas(c, almacen, pausador=pausador_nulo())
    a = art("t", "Leche")
    assert lector.leer(t, a).ingredientes == "ingredientes de Leche"
    assert lector.leer(t, a).ingredientes == "ingredientes de Leche"
    assert t.fichas == ["Leche"]
    assert almacen.ficha_reciente("t", a.id_tienda, 30, a.nombre, a.formato) is not None
    # --refrescar lo fuerza todo
    LectorFichas(c, almacen, refrescar=True, pausador=pausador_nulo()).leer(t, a)
    assert t.fichas == ["Leche", "Leche"]


def test_ficha_prepara_la_tienda_si_las_busquedas_venian_de_cache_y_pausa(almacen):
    t = TiendaFichas("t")
    consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())  # todo en caché
    assert t.preparada == 1
    esperas = []
    lector = LectorFichas(c, almacen, pausador=Pausador(1.5, 3.0, dormir=esperas.append))
    lector.leer(t, art("t", "Leche"))
    lector.leer(t, art("t", "Arroz"))
    assert t.preparada == 2  # la consulta de ahora no la había preparado
    assert len(esperas) == 1 and 1.5 <= esperas[0] <= 3.0  # sin pausa antes de la primera


def test_ficha_pausa_tras_las_busquedas_de_la_misma_tienda(almacen):
    t = TiendaFichas("t")
    esperas = []
    p = Pausador(1.5, 3.0, dormir=esperas.append)
    c = consultar([t], ["leche"], almacen, False, pausador=p)
    LectorFichas(c, almacen, pausador=p).leer(t, art("t", "Leche"))
    assert t.preparada == 1
    assert len(esperas) == 1


def test_error_en_una_ficha_no_para_las_demas(almacen):
    t = TiendaFichas("t", fallos_ficha={"Leche": RuntimeError("boom")})
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    lector = LectorFichas(c, almacen, pausador=pausador_nulo())
    assert lector.leer(t, art("t", "Leche")) is None
    assert lector.leer(t, art("t", "Arroz")).ingredientes == "ingredientes de Arroz"
    assert any("Leche" in a and "boom" in a for a in c.avisos)
    assert c.fallidas == {}


def test_tienda_sin_fichas_no_se_vuelve_a_pedir_y_otra_sigue(almacen):
    mala = TiendaFichas("mala", fallos_ficha={"Leche": TiendaFallida("la web respondió 500")})
    buena = TiendaFichas("buena")
    c = consultar([mala, buena], ["leche"], almacen, False, pausador=pausador_nulo())
    lector = LectorFichas(c, almacen, pausador=pausador_nulo())
    assert lector.leer(mala, art("mala", "Leche")) is None
    assert lector.leer(mala, art("mala", "Arroz")) is None
    assert mala.fichas == ["Leche"]
    assert lector.leer(buena, art("buena", "Leche")) is not None
    assert sum("mala" in a and "500" in a for a in c.avisos) == 1
    assert c.fallidas == {}  # los precios sí se consultaron


def test_tienda_fallida_no_pide_fichas_pero_usa_la_cache(almacen):
    t = TiendaFichas("t", fallo_preparar=TiendaFallida("sin conexión"))
    a = art("t", "Leche")
    almacen.guardar_ficha("t", a.id_tienda, Ficha("leche", None, "t"), a.nombre, a.formato)
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    lector = LectorFichas(c, almacen, pausador=pausador_nulo())
    assert lector.leer(t, a).ingredientes == "leche"
    assert lector.leer(t, art("t", "Arroz")) is None
    assert t.fichas == [] and t.preparada == 1


def test_ficha_espera_a_que_la_persona_resuelva_la_verificacion(almacen):
    reloj = Reloj()
    t = TiendaFichas("t")
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    t.pendiente_ficha = 1
    t.resuelve_en = 2
    lector = LectorFichas(c, almacen, pausador=Pausador(1, 1, dormir=reloj.dormir),
                          reloj=reloj.ahora)
    assert lector.leer(t, art("t", "Leche")) is not None
    assert t.fichas == ["Leche"]


def test_consultar_informa_del_progreso_por_termino(almacen):
    lineas = []
    consultar([TiendaFalsa("t")], ["leche", "arroz"], almacen, False,
              pausador=pausador_nulo(), progreso=lineas.append)
    assert lineas == ["Buscando «leche» (1/2)", "Buscando «arroz» (2/2)"]


# --- pausa por tienda medida desde su última petición ---

def test_pausa_por_tienda_descuenta_el_tiempo_ya_pasado():
    reloj = Reloj()
    p = Pausador(2, 2, dormir=reloj.dormir, reloj=reloj.ahora)
    p.esperar("a")  # sin petición previa: no espera
    p.registrar("a")
    reloj.t += 0.5
    p.esperar("a")
    assert reloj.esperas == [pytest.approx(1.5)]
    p.registrar("a")
    reloj.t += 5
    p.esperar("a")  # ya pasó más que la pausa
    assert reloj.esperas == [pytest.approx(1.5)]


def test_tres_tiendas_alternas_solapan_las_pausas(almacen):
    reloj = Reloj()
    p = Pausador(2, 2, dormir=reloj.dormir, reloj=reloj.ahora)
    tiendas = [TiendaFalsa("a"), TiendaFalsa("b"), TiendaFalsa("c")]
    consultar(tiendas, ["x", "y", "z"], almacen, False, pausador=p)
    # 2 rondas tras la primera: una pausa por ronda, no tres
    assert sum(reloj.esperas) == pytest.approx(4)


# --- tiendas rotas sin TiendaFallida ---

class TargetClosedError(Exception):
    """Como la de Playwright."""


class TiendaRompible(TiendaFichas):
    def __init__(self, nombre, error=None, desde=0, **kw):
        super().__init__(nombre, **kw)
        self.error = error
        self.desde = desde  # nº de búsquedas buenas antes de romperse

    def buscar(self, termino):
        if self.error is not None and len(self.busquedas) >= self.desde:
            self.busquedas.append(termino)
            raise self.error
        return super().buscar(termino)


def test_navegador_cerrado_marca_fallida_y_usa_antiguos(almacen):
    t = TiendaRompible("t", TargetClosedError("Target page, context or browser has been closed"),
                       desde=1)
    otra = TiendaFalsa("otra")
    vieja = datetime.now() - timedelta(days=3)
    almacen.guardar_busqueda("t", "z", [art("t", "z")], ahora=vieja)
    c = consultar([t, otra], ["x", "y", "z"], almacen, False, pausador=pausador_nulo())
    assert "has been closed" in c.fallidas["t"]
    assert t.busquedas == ["x", "y"]  # no se insiste tras el cierre
    assert ("t", "z") in c.antiguos
    assert len(otra.busquedas) == 3


def test_tres_errores_seguidos_marcan_fallida(almacen):
    t = TiendaRompible("t", TimeoutError("Timeout 20000ms exceeded"))
    c = consultar([t], ["a", "b", "c", "d"], almacen, False, pausador=pausador_nulo())
    assert "Timeout" in c.fallidas["t"] and "3 errores seguidos" in c.fallidas["t"]
    assert t.busquedas == ["a", "b", "c"]
    assert c.articulos[("t", "d")] == []


def test_errores_no_seguidos_no_marcan_fallida(almacen):
    t = TiendaFalsa("t", errores={"a", "b", "d", "e"})
    c = consultar([t], ["a", "b", "c", "d", "e"], almacen, False, pausador=pausador_nulo())
    assert c.fallidas == {}


def test_ficha_con_navegador_cerrado_deja_de_pedir_fichas(almacen):
    t = TiendaFichas("t", fallos_ficha={"Leche": TargetClosedError("Target closed")})
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    lector = LectorFichas(c, almacen, pausador=pausador_nulo())
    assert lector.leer(t, art("t", "Leche")) is None
    assert lector.leer(t, art("t", "Arroz")) is None
    assert t.fichas == ["Leche"]


def test_tres_fichas_fallidas_seguidas_dejan_de_pedir_fichas(almacen):
    errores = {n: RuntimeError("timeout") for n in ("A", "B", "C", "D")}
    t = TiendaFichas("t", fallos_ficha=errores)
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    lector = LectorFichas(c, almacen, pausador=pausador_nulo())
    for n in "ABCD":
        lector.leer(t, art("t", n))
    assert t.fichas == ["A", "B", "C"]


# --- fichas solo de caché y contadores ---

def test_ficha_sin_red_solo_usa_la_cache(almacen):
    t = TiendaFichas("t")
    c = consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    lector = LectorFichas(c, almacen, pausador=pausador_nulo())
    a = art("t", "Leche")
    assert lector.leer(t, a, red=False) is None
    assert t.fichas == []
    lector.leer(t, a)
    assert lector.leer(t, a, red=False) is not None
    assert (lector.fichas_red, lector.fichas_cache) == (1, 1)


def test_contadores_de_busquedas(almacen):
    t = TiendaFalsa("t")
    consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    c = consultar([t], ["leche", "arroz"], almacen, False, pausador=pausador_nulo())
    assert (c.busquedas_cache, c.busquedas_red) == (1, 1)


def test_abrir_navegador_limita_la_navegacion_a_20_s(monkeypatch, tmp_path):
    import sys
    import types
    from contextlib import contextmanager

    from comparador.tiendas.base import abrir_navegador

    registro = {}

    class Contexto:
        def set_default_navigation_timeout(self, ms):
            registro["timeout"] = ms

        def close(self):
            registro["cerrado"] = True

    class Chromium:
        def launch_persistent_context(self, perfil, headless, locale):
            registro["headless"] = headless
            return Contexto()

    @contextmanager
    def sync_playwright():
        yield types.SimpleNamespace(chromium=Chromium())

    modulo = types.ModuleType("playwright.sync_api")
    modulo.sync_playwright = sync_playwright
    monkeypatch.setitem(sys.modules, "playwright.sync_api", modulo)
    with abrir_navegador(tmp_path / "perfil"):
        pass
    assert registro == {"timeout": 20_000, "headless": False, "cerrado": True}


class TiendaSinResultadosLargos(TiendaFalsa):
    """Su buscador no encuentra nada con términos con cifras o largos."""

    def __init__(self, nombre, solo_ofertas=False):
        super().__init__(nombre)
        self.solo_ofertas = solo_ofertas

    def buscar(self, termino):
        r = super().buscar(termino)
        return [] if any(c.isdigit() or c == "%" for c in termino) else r


def test_sin_resultados_reintenta_una_vez_con_termino_simplificado(almacen):
    t = TiendaSinResultadosLargos("t")
    c = consultar([t], ["Queso fresco batido 0 %"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["Queso fresco batido 0 %", "Queso fresco batido"]
    assert [a.nombre for a in c.articulos[("t", "Queso fresco batido 0 %")]] == [
        "Queso fresco batido"]
    assert c.busquedas_red == 2
    # la caché guarda el resultado bajo el término original
    c2 = consultar([t], ["Queso fresco batido 0 %"], almacen, False, pausador=pausador_nulo())
    assert len(t.busquedas) == 2 and c2.busquedas_cache == 1
    assert len(c2.articulos[("t", "Queso fresco batido 0 %")]) == 1


def test_cadena_de_reintentos_sin_cifras_y_luego_sin_ultima_palabra(almacen):
    class Vacia(TiendaFalsa):
        def buscar(self, termino):
            super().buscar(termino)
            return []
    t = Vacia("t")
    c = consultar([t], ["Salsa de tomate frito casera 500 g"], almacen, False,
                  pausador=pausador_nulo())
    # como mucho 2 peticiones extra por término y tienda
    assert t.busquedas == ["Salsa de tomate frito casera 500 g", "Salsa de tomate",
                           "Salsa de tomate frito"]
    assert c.articulos[("t", "Salsa de tomate frito casera 500 g")] == []


class TiendaConCatalogo(TiendaFalsa):
    """Solo devuelve algo para las consultas que están en `catalogo`."""

    def __init__(self, nombre, catalogo):
        super().__init__(nombre)
        self.catalogo = catalogo

    def buscar(self, termino):
        super().buscar(termino)
        return [art(self.nombre, n) for n in self.catalogo.get(termino, [])]


def test_reintento_quita_palabras_de_relleno_finales(almacen):
    t = TiendaConCatalogo("t", {"Mozzarella": ["Mozzarella rallada"]})
    c = consultar([t], ["Mozzarella para gratinar"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["Mozzarella para gratinar", "mozzarella rallado", "Mozzarella"]
    assert [a.nombre for a in c.articulos[("t", "Mozzarella para gratinar")]] == ["Mozzarella rallada"]


def test_reintento_con_sinonimo_va_antes_que_el_resto_de_la_cadena(almacen):
    t = TiendaConCatalogo("t", {"cous cous integral": ["Cous cous integral Gallo"]})
    c = consultar([t], ["Cuscús integral"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["Cuscús integral", "cous cous integral"]
    assert [a.nombre for a in c.articulos[("t", "Cuscús integral")]] == ["Cous cous integral Gallo"]


def test_reintento_sin_acentos(almacen):
    t = TiendaConCatalogo("t", {"Canonigos": ["Canonigos bolsa"]})
    c = consultar([t], ["Canónigos"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["Canónigos", "Canonigos"]
    assert len(c.articulos[("t", "Canónigos")]) == 1


def test_reintento_quita_el_final_de_harina_de_avena_de_chocolate(almacen):
    t = TiendaConCatalogo("t", {"Harina de avena": ["Harina de avena"]})
    c = consultar([t], ["Harina de avena de chocolate"], almacen, False,
                  pausador=pausador_nulo())
    assert t.busquedas == ["Harina de avena de chocolate", "Harina de avena"]
    assert len(c.articulos[("t", "Harina de avena de chocolate")]) == 1


def test_a_o_b_se_busca_por_separado_y_se_funde_bajo_el_original(almacen):
    t = TiendaConCatalogo("t", {"Merluza": ["Merluza fresca"], "dorada": ["Dorada fresca"]})
    c = consultar([t], ["Merluza o dorada"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["Merluza", "dorada"]
    assert [a.nombre for a in c.articulos[("t", "Merluza o dorada")]] == [
        "Merluza fresca", "Dorada fresca"]
    c2 = consultar([t], ["Merluza o dorada"], almacen, False, pausador=pausador_nulo())
    assert len(t.busquedas) == 2 and c2.busquedas_cache == 1
    assert len(c2.articulos[("t", "Merluza o dorada")]) == 2


def test_a_o_b_no_reintenta_si_una_de_las_dos_devuelve_algo(almacen):
    t = TiendaConCatalogo("t", {"dorada": ["Dorada fresca"]})
    c = consultar([t], ["Merluza o dorada"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["Merluza", "dorada"]
    assert len(c.articulos[("t", "Merluza o dorada")]) == 1


def test_vacio_no_firme_se_cachea_solo_1_hora(almacen):
    t = TiendaConCatalogo("t", {})
    # cadena de 3 pasos: solo se prueban 2, no está agotada
    termino = "Crema de calabaza asada café 500 g"
    consultar([t], [termino], almacen, False, pausador=pausador_nulo())
    assert len(t.busquedas) == 3
    ahora = datetime.now() + timedelta(hours=2)
    assert almacen.busqueda_reciente("t", termino, 12, ahora=ahora) is None
    assert almacen.busqueda_reciente("t", termino, 12, ahora=datetime.now()) == []


def test_vacio_con_cadena_agotada_se_cachea_el_tiempo_normal(almacen):
    t = TiendaConCatalogo("t", {})
    consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    ahora = datetime.now() + timedelta(hours=5)
    assert almacen.busqueda_reciente("t", "leche", 12, ahora=ahora) == []


def test_no_reintenta_si_hay_resultados_ni_si_el_termino_no_cambia(almacen):
    t = TiendaFalsa("t")
    consultar([t], ["leche"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["leche"]

    class Vacia(TiendaFalsa):
        def buscar(self, termino):
            super().buscar(termino)
            return []
    v = Vacia("v")
    consultar([v], ["leche"], almacen, False, pausador=pausador_nulo())
    assert v.busquedas == ["leche"]


def test_tienda_de_solo_ofertas_no_reintenta(almacen):
    t = TiendaSinResultadosLargos("t", solo_ofertas=True)
    consultar([t], ["Queso fresco batido 0 %"], almacen, False, pausador=pausador_nulo())
    assert t.busquedas == ["Queso fresco batido 0 %"]


class TiendaUnaMala(TiendaFalsa):
    """Una búsqueda concreta lanza TiendaFallida (404, estructura rara...)."""

    def __init__(self, nombre, mala, error=None):
        super().__init__(nombre)
        self.mala = set(mala)
        self.error = error or TiendaFallida("la web respondió 404")

    def buscar(self, termino):
        if termino in self.mala:
            self.busquedas.append(termino)
            raise self.error
        return super().buscar(termino)


def test_una_tienda_fallida_suelta_no_desactiva_la_tienda(almacen):
    t = TiendaUnaMala("t", {"b"})
    c = consultar([t], ["a", "b", "c"], almacen, False, pausador=pausador_nulo())
    assert c.fallidas == {}
    assert t.busquedas == ["a", "b", "c"]
    assert c.articulos[("t", "b")] == [] and any("«b»" in a for a in c.avisos)
    assert c.articulos[("t", "c")]


def test_tres_tienda_fallida_seguidas_desactivan_la_tienda(almacen):
    t = TiendaUnaMala("t", {"a", "b", "c"})
    c = consultar([t], ["a", "b", "c", "d"], almacen, False, pausador=pausador_nulo())
    assert "3 errores seguidos" in c.fallidas["t"]
    assert t.busquedas == ["a", "b", "c"]


def test_verificacion_sin_resolver_sigue_siendo_inmediata(almacen):
    t = TiendaFalsa("t", pendiente=5)
    c = consultar([t], ["a", "b"], almacen, False, pausador=pausador_nulo(),
                  espera_verificacion_s=0)
    assert "verificación" in c.fallidas["t"]
    assert t.busquedas_pendientes == 1
