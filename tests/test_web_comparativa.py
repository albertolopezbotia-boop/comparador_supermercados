"""Pestaña «Comparativa»: tabla con una fila por producto y una columna por supermercado."""

import re
from dataclasses import replace

import pytest

from comparador.web.generar import euros, generar_pagina
from tests._informe_ejemplo import informe_ejemplo
from tests.test_edicion_js import _informe, _informe_con_bebida_en_casa, esperado, sync_api
from comparador.modelo import Cantidad


def _tabla(h):
    ini = h.index('id="comparativa"')
    return h[ini:h.index("</section>", ini)]


def _fila(h, pid):
    m = re.search(rf'<tr[^>]*data-comp-producto="{pid}"[^>]*>.*?</tr>', _tabla(h), re.S)
    assert m, pid
    return m.group(0)


def _celda(fila, tienda):
    m = re.search(rf'<td[^>]*data-comp-tienda="{tienda}"[^>]*>.*?</td>', fila, re.S)
    assert m, tienda
    return m.group(0)


def _html(tmp_path, inf=None, **kw):
    return generar_pagina(inf or informe_ejemplo(), tmp_path / "p.html", **kw).read_text(encoding="utf-8")


# --- Servidor (sin JS) --------------------------------------------------------------------

def test_hay_pestana_y_seccion(tmp_path):
    h = _html(tmp_path)
    assert 'href="#comparativa"' in h and 'data-v="comparativa"' in h
    assert 'id="comparativa"' in h and "Comparativa" in h


def test_columnas_por_tienda_en_orden_y_lidl_informativa(tmp_path):
    t = _tabla(_html(tmp_path))
    cab = re.search(r"<thead>.*?</thead>", t, re.S).group(0)
    claves = re.findall(r'data-comp-col="([^"]+)"', cab)
    assert claves == ["dia", "condis", "lidl"]
    assert "solo ofertas" in cab.lower()
    assert "Producto" in cab


def test_una_fila_por_producto_con_importe_y_no_disponible(tmp_path):
    h = _html(tmp_path)
    for pid in (1, 2, 3, 4):
        _fila(h, pid)
    arroz = _fila(h, 1)
    assert euros(1.89) in _celda(arroz, "dia") and euros(1.29) in _celda(arroz, "condis")
    assert "no disponible" in _celda(_fila(h, 4), "dia")
    assert "no disponible" in _celda(_fila(h, 3), "condis")  # solo hay alternativa casera


def test_celda_con_articulo_formato_y_precio_base(tmp_path):
    h = _html(tmp_path)
    c = _celda(_fila(h, 1), "dia")
    assert "Arroz integral" in c and "1 kg" in c and "€/kg" in c


def test_marca_el_mas_barato_y_el_mejor_valorado_por_separado(tmp_path):
    h = _html(tmp_path)
    arroz = _fila(h, 1)
    assert "c-barato" in _celda(arroz, "lidl")  # la oferta de Lidl entra
    assert "c-barato" not in _celda(arroz, "dia") and "c-barato" not in _celda(arroz, "condis")
    assert "c-sano" not in arroz  # todos empatan a 10: no se marca
    hummus = _fila(h, 2)
    assert "c-barato" in _celda(hummus, "dia")
    assert "c-sano" in _celda(hummus, "condis") and "c-barato" not in _celda(hummus, "condis")
    assert "c-sano" not in _celda(hummus, "dia")
    assert 'aria-label="Más barato"' in _celda(hummus, "dia")
    assert 'aria-label="Mejor valorado por ingredientes"' in _celda(hummus, "condis")


def test_totales_por_tienda_faltan_y_solo_comunes(tmp_path):
    h = _html(tmp_path)
    t = _tabla(h)
    pie = re.search(r"<tfoot>.*?</tfoot>", t, re.S).group(0)
    tot = re.search(r'<tr[^>]*data-comp-total="tiene"[^>]*>.*?</tr>', pie, re.S).group(0)
    assert euros(1.89 + 5.80) in _celda(tot, "dia") and "faltan 2" in _celda(tot, "dia")
    assert euros(1.29 + 7.56) in _celda(tot, "condis")
    assert "no suma" in _celda(tot, "lidl").lower()
    com = re.search(r'<tr[^>]*data-comp-total="comunes"[^>]*>.*?</tr>', pie, re.S).group(0)
    assert euros(1.89 + 5.80) in _celda(com, "dia") and euros(1.29 + 7.56) in _celda(com, "condis")
    assert "2 productos" in com
    assert "Lidl" in t and "no suma" in t.lower()


def test_orden_por_seccion_con_cabeceras(tmp_path):
    t = _tabla(_html(tmp_path))
    assert re.findall(r'data-comp-seccion="([^"]+)"', t) == ["Despensa", "Lácteos", "Verdura"]
    assert t.index('data-comp-producto="1"') < t.index('data-comp-producto="2"') < t.index('data-comp-producto="3"')


def test_en_casa_va_aparte_y_no_suma(tmp_path):
    inf = _informe_con_bebida_en_casa()
    h = _html(tmp_path, inf, cesta_lista=("dia", "barata"))
    t = _tabla(h)
    casa = re.search(r'<tbody[^>]*data-comp-casa[^>]*>.*?</tbody>', t, re.S).group(0)
    assert 'data-comp-producto="3"' in casa
    resto = t.replace(casa, "")
    assert 'data-comp-producto="3"' not in resto
    pie = re.search(r"<tfoot>.*?</tfoot>", t, re.S).group(0)
    dia = (inf.cestas.por_tienda["dia"]["barata"].total)
    tot = re.search(r'<tr[^>]*data-comp-total="tiene"[^>]*>.*?</tr>', pie, re.S).group(0)
    assert euros(dia) in _celda(tot, "dia")


def test_cupon_manual_se_indica_en_la_celda(tmp_path):
    h = _html(tmp_path, _informe(cupones=True), cesta_lista=("dia", "barata"))
    assert "cupón manual" in _celda(_fila(h, 1), "dia")
    assert "cupón manual" not in _celda(_fila(h, 1), "condis")


def test_tienda_nueva_sale_sola(tmp_path):
    inf = informe_ejemplo()
    base = next(o for o in inf.opciones if o.tienda == "condis" and o.producto_id == 1)
    nueva = replace(base, tienda="alcampo", articulo=replace(base.articulo, tienda="alcampo"))
    inf = replace(inf, opciones=inf.opciones + [nueva])
    h = _html(tmp_path, inf)
    cab = re.search(r"<thead>.*?</thead>", _tabla(h), re.S).group(0)
    assert "alcampo" in re.findall(r'data-comp-col="([^"]+)"', cab)
    assert "no disponible" in _celda(_fila(h, 2), "alcampo")


def test_nombre_con_html_se_escapa(tmp_path):
    inf = informe_ejemplo()
    o = inf.opciones[0]
    o.articulo = replace(o.articulo, nombre="<script>alert(1)</script>")
    h = _html(tmp_path, inf)
    assert "<script>alert(1)</script>" not in _tabla(h)


def test_ids_unicos(tmp_path):
    h = _html(tmp_path)
    ids = re.findall(r'\bid="([^"]+)"', h)
    assert len(ids) == len(set(ids))


# --- Navegador ---------------------------------------------------------------------------

@pytest.fixture
def navegador():
    with sync_api.sync_playwright() as pw:
        try:
            nav = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"Chromium no disponible: {e}")
        yield nav
        nav.close()


def _abrir(nav, ruta, vista="comparativa", ancho=1280):
    page = nav.new_page(viewport={"width": ancho, "height": 800})
    page.set_default_timeout(3000)
    page.errores = []
    page.on("pageerror", lambda e: page.errores.append(str(e)))
    page.goto(ruta.as_uri())
    page.click(f'.tabbar a[data-v="{vista}"]')
    return page


def _fila_js(page, pid):
    return page.locator(f'#comparativa tr[data-comp-producto="{pid}"]')


def _celda_js(page, pid, t):
    return _fila_js(page, pid).locator(f'td[data-comp-tienda="{t}"]')


def _total(page, tipo, t):
    return page.locator(f'#comparativa tr[data-comp-total="{tipo}"] td[data-comp-tienda="{t}"]').inner_text()


def test_js_pinta_lo_mismo_que_el_servidor(tmp_path, navegador):
    ruta = generar_pagina(informe_ejemplo(), tmp_path / "p.html", cesta_lista=("combinada", "barata"))
    ctx = navegador.new_context(java_script_enabled=False)
    sin = ctx.new_page()
    sin.goto(ruta.as_uri())
    norm = lambda s: re.sub(r"\s+", " ", s).strip()  # noqa: E731
    texto_servidor = norm(sin.locator("#comparativa .tabla-comp").inner_text())
    ctx.close()
    page = _abrir(navegador, ruta)
    assert norm(page.locator("#comparativa .tabla-comp").inner_text()) == texto_servidor
    assert page.errores == []


def test_cabecera_y_primera_columna_fijas(tmp_path, navegador):
    ruta = generar_pagina(informe_ejemplo(), tmp_path / "p.html")
    page = _abrir(navegador, ruta)
    assert page.evaluate("getComputedStyle(document.querySelector('#comparativa thead th')).position") == "sticky"
    assert page.evaluate("getComputedStyle(document.querySelector('#comparativa tbody th')).position") == "sticky"
    assert page.errores == []


def test_en_movil_el_scroll_es_de_la_tabla_no_de_la_pagina(tmp_path, navegador):
    ruta = generar_pagina(informe_ejemplo(), tmp_path / "p.html")
    page = _abrir(navegador, ruta, ancho=375)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.evaluate("(()=>{const c=document.querySelector('#comparativa .envoltorio-comp');"
                         "return c.scrollWidth>c.clientWidth && getComputedStyle(c).overflowX==='auto'})()")
    assert page.errores == []


def _en_lista(page, pid, key="dia:barata"):
    return page.locator(f'#lista [data-cesta="{key}"] li[data-producto="{pid}"]')


def test_cambios_de_la_lista_recalculan_la_tabla(tmp_path, navegador):
    ruta = generar_pagina(_informe(cupones=True), tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador, ruta, "lista")
    for _ in range(2):
        _en_lista(page, 1).locator('[data-accion="menos"]').click()  # 6 yogures
    c = esperado(1, "dia", "Yogur natural pack 4 x 125 g", Cantidad(6, "ud"), cupones=True)
    page.click('.tabbar a[data-v="comparativa"]')
    celda = _celda_js(page, 1, "dia")
    assert euros(c.importe) in celda.inner_text()
    assert f"compras {c.envases}" in celda.inner_text()
    # la tienda sin edición tambien usa la nueva cantidad
    c2 = esperado(1, "condis", "Yogur Condis pack 4 x 125 g", Cantidad(6, "ud"))
    assert euros(c2.importe) in _celda_js(page, 1, "condis").inner_text()
    # quitar quita la fila y los totales
    page.click('.tabbar a[data-v="lista"]')
    _en_lista(page, 2).locator('[data-accion="quitar"]').click()
    page.click('.tabbar a[data-v="comparativa"]')
    assert _fila_js(page, 2).count() == 0
    total_lista = page.locator('#lista [data-cesta="dia:barata"] [data-total-general]').inner_text()
    assert euros(c.importe + esperado(3, "dia", "Bebida de avena 1 L", Cantidad(2, "ud"), cupones=True).importe) \
        in _total(page, "tiene", "dia") or total_lista in _total(page, "tiene", "dia")
    assert page.errores == []


def test_ya_lo_tengo_pasa_al_bloque_aparte_y_no_suma(tmp_path, navegador):
    ruta = generar_pagina(_informe(), tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador, ruta, "lista")
    antes = _en_lista(page, 1).locator(".r").inner_text()
    _en_lista(page, 1).locator('[data-accion="casa"]').click()
    page.click('.tabbar a[data-v="comparativa"]')
    assert page.locator('#comparativa [data-comp-casa] tr[data-comp-producto="1"]').count() == 1
    assert page.locator('#comparativa tbody:not([data-comp-casa]) tr[data-comp-producto="1"]').count() == 0
    total_lista = page.evaluate("document.querySelector('#lista [data-cesta=\"dia:barata\"] [data-total-general]').textContent")
    assert total_lista in _total(page, "tiene", "dia")
    assert antes != ""
    assert page.errores == []


def test_cambiar_de_opcion_en_la_lista_afecta_a_la_tienda_de_esa_opcion(tmp_path, navegador):
    from comparador.cestas import construir_cestas
    from tests.test_edicion_js import PRODUCTOS, _op
    base = _informe()
    premium = _op(1, "dia", "Yogur premium pack 4 x 125 g", 2.50, Cantidad(500, "g"))
    opciones = base.opciones + [premium]
    inf = replace(base, opciones=opciones, cestas=construir_cestas(PRODUCTOS, opciones, set()))
    ruta = generar_pagina(inf, tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador, ruta)
    assert "Yogur natural" in _celda_js(page, 1, "dia").inner_text()  # la más barata de Dia
    page.click('.tabbar a[data-v="lista"]')
    sel = _en_lista(page, 1).locator("select")
    sel.select_option(sel.locator("option", has_text="premium").get_attribute("value"))
    page.click('.tabbar a[data-v="comparativa"]')
    celda = _celda_js(page, 1, "dia").inner_text()
    assert "premium" in celda and euros(2.50 * 2) in celda
    assert "Yogur Condis" in _celda_js(page, 1, "condis").inner_text()  # Condis no cambia
    assert page.errores == []


def test_ordenar_por_nombre(tmp_path, navegador):
    ruta = generar_pagina(informe_ejemplo(), tmp_path / "p.html")
    page = _abrir(navegador, ruta)
    page.click('#comparativa [data-orden="nombre"]')
    nombres = page.locator('#comparativa tbody:not([data-comp-casa]) tr[data-comp-producto] th .nombre').all_inner_texts()
    assert nombres == sorted(nombres, key=str.lower) and len(nombres) == 4
    assert page.locator("#comparativa tr[data-comp-seccion]").count() == 0
    page.click('#comparativa [data-orden="seccion"]')
    assert page.locator("#comparativa tr[data-comp-seccion]").count() == 3
    assert page.errores == []
