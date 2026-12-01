import re

from comparador.web.generar import generar_pagina
from tests._informe_ejemplo import informe_ejemplo


def html(tmp_path, informe=None, **kw):
    ruta = generar_pagina(informe or informe_ejemplo(), tmp_path / "p.html", **kw)
    return ruta.read_text(encoding="utf-8")


def test_totales_con_coma_decimal_y_tiendas(tmp_path):
    h = html(tmp_path)
    inf = informe_ejemplo()
    total = inf.cestas.por_tienda["dia"]["barata"].total
    assert f"{total:.2f}".replace(".", ",") + " €" in h
    assert "Dia" in h and "Condis" in h


def test_tienda_fallida_con_motivo(tmp_path):
    h = html(tmp_path)
    assert "no respondió" in h and "Tienda con fallos" in h


def test_motivos_valoracion_basicos_y_no_encontrado(tmp_path):
    h = html(tmp_path)
    assert "Lleva conservante E-202." in h
    assert "Aceite de oliva" in h and 'id="basicos"' in h
    assert "no encontrado" in h and "Rabanitos" in h


def test_sin_recursos_externos(tmp_path):
    h = html(tmp_path)
    assert "<script src=" not in h and "<link" not in h
    assert not re.search(r"https?://[^\"' ]+\.(css|js)", h)


def test_lista_de_la_compra_agrupa_por_tienda(tmp_path):
    h = html(tmp_path)
    lista = h[h.index('id="lista"'):h.index('id="lidl"')]
    assert "Dia" in lista and "Condis" in lista
    assert "1 kg" in lista or "500 g" in lista
    assert "Marca" in lista and "× 2" in lista


def test_lista_usa_la_cesta_indicada(tmp_path):
    h = html(tmp_path, cesta_lista=("dia", "barata"))
    lista = h[h.index('id="lista"'):h.index('id="lidl"')]
    assert 'data-cesta="dia:barata"' in lista
    assert 'data-cesta="combinada:saludable"' in lista  # las demas, ocultas
    assert "hidden" in lista


def test_lidl_solo_informativa_y_seccion_ofertas(tmp_path):
    h = html(tmp_path)
    assert "Solo informativa" in h
    assert "Lidl Plus" in h and "no se aplica" in h
    seccion = h[h.index('id="lidl"'):h.index('id="basicos"')]
    assert "Ofertas de Lidl esta semana" in seccion
    assert "Hummus Lidl" in seccion and "más barato" in seccion


def test_precio_antiguo_y_preparacion_y_revisar(tmp_path):
    h = html(tmp_path)
    assert "Precio antiguo (22/11/2026)" in h
    assert "Dejar reposar 8 h." in h
    assert "Revisar" in h


def test_nombre_con_script_se_escapa(tmp_path):
    h = html(tmp_path, informe_ejemplo("<script>alert(1)</script>"))
    assert "<script>alert(1)</script>" not in h
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in h


def test_filtros_numericos():
    from comparador.web.generar import euros
    assert euros(1234.5) == "1.234,50 €"
    assert euros(64.2) == "64,20 €"


def test_antiguo_solo_si_esta_en_el_conjunto(tmp_path):
    inf = informe_ejemplo()
    # mismo dia pero en el conjunto -> marcado
    assert "Precio antiguo (01/12/2026)" in html(tmp_path, inf)
    # fecha de ayer pero fuera del conjunto -> no marcado
    inf.articulos_antiguos = set()
    h = html(tmp_path, inf)
    assert "Precio antiguo" not in h.split("<body>")[1].replace("«precio antiguo»", "")


def test_cabecera_cuenta_antiguos_por_tienda(tmp_path):
    h = html(tmp_path)
    assert "Precios antiguos de Condis (1)" in h
    assert "Precios antiguos de Dia (1)" in h


def test_url_peligrosa_no_es_enlace(tmp_path):
    from comparador.web.generar import url_segura
    assert url_segura(" HTTPS://x.es/a ") == "HTTPS://x.es/a"
    assert url_segura("javascript:alert(1)") is None and url_segura(None) is None
    inf = informe_ejemplo()
    inf.opciones[0].articulo = inf.opciones[0].articulo.__class__(
        **{**inf.opciones[0].articulo.__dict__, "url": "javascript:alert(1)"})
    assert "javascript:" not in html(tmp_path, inf)
