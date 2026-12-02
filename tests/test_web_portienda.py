"""Pestaña «Por tienda»: la lista de la compra separada por supermercado."""

import re
from dataclasses import replace

import pytest

from comparador.cupones import Cupon
from comparador.modelo import Cantidad
from comparador.web.generar import euros, generar_pagina
from tests._informe_ejemplo import informe_ejemplo
from tests.test_edicion_js import _informe, _con_vale, esperado, sync_api

CESTA = "combinada:barata"


def _seccion(h):
    ini = h.index('id="portienda"')
    return h[ini:h.index("</section>", ini)]


def _bloque_cesta(h, key):
    m = re.search(rf'<div[^>]*data-cesta="{key}"[^>]*>', _seccion(h))
    assert m, key
    resto = _seccion(h)[m.start():]
    sig = re.search(r'<div[^>]*data-cesta="', resto[10:])
    return resto[:sig.start() + 10] if sig else resto


# --- Servidor (sin JS) --------------------------------------------------------------------

def test_hay_pestana_y_seccion_por_tienda(tmp_path):
    h = generar_pagina(informe_ejemplo(), tmp_path / "p.html").read_text(encoding="utf-8")
    assert 'href="#portienda"' in h and 'data-v="portienda"' in h
    assert 'id="portienda"' in h and "Por tienda" in h


def test_cada_tienda_con_productos_tiene_su_panel_y_subpestana(tmp_path):
    h = generar_pagina(informe_ejemplo(), tmp_path / "p.html",
                       cesta_lista=("combinada", "barata")).read_text(encoding="utf-8")
    b = _bloque_cesta(h, "combinada:barata")
    for t in ("dia", "condis"):
        assert f'data-tp-panel="{t}"' in b
    assert 'data-tp-panel="lidl"' in b  # ofertas informativas
    assert "data-tp=" not in b  # sin píldoras: una columna por tienda
    assert "Solo informativas" in b
    solo = _bloque_cesta(h, "dia:barata")
    assert 'data-tp-panel="condis"' not in solo


def test_panel_con_lineas_subtotal_y_total_coherente_con_la_lista(tmp_path):
    inf = informe_ejemplo()
    h = generar_pagina(inf, tmp_path / "p.html", cesta_lista=("combinada", "barata")).read_text(encoding="utf-8")
    b = _bloque_cesta(h, "combinada:barata")
    cesta = inf.cestas.combinada["barata"]
    for o in cesta.lineas:
        assert euros(o.coste.importe) in b
        assert o.articulo.nombre in b
    for t in {o.tienda for o in cesta.lineas}:
        sub = round(sum(o.coste.importe for o in cesta.lineas if o.tienda == t), 2)
        m = re.search(rf'data-tp-panel="{t}".*?data-tp-subtotal[^>]*>([^<]*)<', b, re.S)
        assert m and m.group(1).strip() == euros(sub)
    assert 'type="checkbox"' in b


def test_vale_de_cupon_y_en_casa_se_muestran_aparte(tmp_path):
    informe, sin, ruta = _con_vale(tmp_path)
    b = _bloque_cesta(ruta.read_text(encoding="utf-8"), "dia:barata")
    assert "data-tp-vale" in b and "Vale −" in b
    assert "data-tp-subtotal" in b and euros(round(sin - 3, 2)) in b


def test_los_ids_de_la_lista_no_se_duplican(tmp_path):
    h = generar_pagina(informe_ejemplo(), tmp_path / "p.html").read_text(encoding="utf-8")
    ids = re.findall(r'\bid="([^"]+)"', h)
    assert len(ids) == len(set(ids))


def test_nombre_con_html_se_escapa_en_la_pestana(tmp_path):
    inf = informe_ejemplo()
    o = inf.opciones[0]
    o.articulo = replace(o.articulo, nombre="<script>alert(1)</script>")
    h = generar_pagina(inf, tmp_path / "p.html").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in _seccion(h)


# --- Navegador ---------------------------------------------------------------------------

@pytest.fixture
def navegador_pagina():
    with sync_api.sync_playwright() as pw:
        try:
            nav = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"Chromium no disponible: {e}")
        yield nav
        nav.close()


def _abrir(nav, ruta, vista="portienda"):
    page = nav.new_page()
    page.set_default_timeout(3000)
    page.errores = []
    page.on("pageerror", lambda e: page.errores.append(str(e)))
    page.goto(ruta.as_uri())
    page.click(f'.tabbar a[data-v="{vista}"]')
    return page


def _tp(page, key="dia:barata"):
    return page.locator(f'#portienda [data-cesta="{key}"]')


def _en_lista(page, pid, key="dia:barata"):
    return page.locator(f'#lista [data-cesta="{key}"] li[data-producto="{pid}"]')


def test_columnas_una_al_lado_de_otra_en_pc_y_apiladas_en_movil(tmp_path, navegador_pagina):
    ruta = generar_pagina(informe_ejemplo(), tmp_path / "p.html", cesta_lista=("combinada", "barata"))
    k = "combinada:barata"
    page = navegador_pagina.new_page(viewport={"width": 1280, "height": 800})
    page.errores = []
    page.on("pageerror", lambda e: page.errores.append(str(e)))
    page.goto(ruta.as_uri())
    page.click('.tabbar a[data-v="portienda"]')
    cajas = [_tp(page, k).locator(f'[data-tp-panel="{t}"]').bounding_box() for t in ("dia", "condis", "lidl")]
    assert all(c for c in cajas)
    assert len({round(c["y"]) for c in cajas}) == 1 and len({round(c["x"]) for c in cajas}) == 3
    assert page.locator("#portienda [data-tp]").count() == 0
    page.set_viewport_size({"width": 375, "height": 800})
    cajas = [_tp(page, k).locator(f'[data-tp-panel="{t}"]').bounding_box() for t in ("dia", "condis")]
    assert len({round(c["y"]) for c in cajas}) == 2
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.errores == []


def test_nombre_del_articulo_sin_duplicar_el_formato():
    from comparador.web.generar import partes_articulo
    assert partes_articulo("Brócoli 500 g", None, "500 g") == ("Brócoli", "Brócoli 500 g")
    assert partes_articulo("Yogur", "Danone", "4 x 125 g") == ("Yogur Danone", "Yogur Danone 4 x 125 g")
    assert partes_articulo("Pack 4 x 125 g de yogur", None, "4 x 125 g") == (
        "Pack 4 x 125 g de yogur", "Pack 4 x 125 g de yogur")
    assert partes_articulo("500 g", None, "500 g") == ("500 g", "500 g")


@pytest.mark.parametrize("nombre,formato,titulo", [
    ("Arroz 11 kg", "1 kg", "Arroz 11 kg"),
    ("Nueces 25 g", "5 g", "Nueces 25 g"),
    ("Brócoli 500 g", "500 g", "Brócoli"),
])
def test_recorte_del_formato_igual_en_python_y_js(tmp_path, navegador_pagina, nombre, formato, titulo):
    from comparador.web.generar import partes_articulo
    assert partes_articulo(nombre, None, formato)[0] == titulo
    inf = informe_ejemplo()
    o = inf.cestas.por_tienda["dia"]["barata"].lineas[0]
    o.articulo = replace(o.articulo, nombre=nombre, marca=None, formato=formato)
    ruta = generar_pagina(inf, tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador_pagina, ruta, "lista")
    page.click(f'#lista [data-cesta="dia:barata"] li[data-producto="{o.producto_id}"] [data-accion="mas"]')
    page.click('.tabbar a[data-v="portienda"]')  # repintado por el JS
    li = _tp(page).locator(f'li[data-tp-producto="{o.producto_id}"]')
    assert li.locator(".art").inner_text() == titulo
    assert page.errores == []


def _con_brocoli(tmp_path):
    inf = informe_ejemplo()
    o = inf.cestas.por_tienda["dia"]["barata"].lineas[0]
    nuevo = replace(o.articulo, nombre="Brócoli 500 g", marca=None, formato="500 g")
    o.articulo = nuevo
    return inf, o


def test_la_linea_no_repite_el_nombre_ni_en_servidor_ni_en_lista(tmp_path):
    inf, o = _con_brocoli(tmp_path)
    h = generar_pagina(inf, tmp_path / "p.html", cesta_lista=("dia", "barata")).read_text(encoding="utf-8")
    b = _bloque_cesta(h, "dia:barata")
    assert "Brócoli 500 g Brócoli 500 g" not in h and "Brócoli 500 g 500 g" not in h
    assert '<span class="art">Brócoli</span>' in b and "500 g &middot;" in b


def test_la_linea_no_repite_el_nombre_en_el_js(tmp_path, navegador_pagina):
    inf, o = _con_brocoli(tmp_path)
    ruta = generar_pagina(inf, tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador_pagina, ruta, "lista")
    page.click(f'#lista [data-cesta="dia:barata"] li[data-producto="{o.producto_id}"] [data-accion="mas"]')
    texto = page.locator(f'#lista [data-cesta="dia:barata"] li[data-producto="{o.producto_id}"] label').inner_text()
    assert "500 g 500 g" not in texto and "Brócoli 500 g Brócoli" not in texto
    page.click('.tabbar a[data-v="portienda"]')
    li = _tp(page).locator(f'li[data-tp-producto="{o.producto_id}"]')
    assert li.locator(".art").inner_text() == "Brócoli"
    assert page.errores == []


def test_los_cambios_de_la_lista_se_reflejan_por_tienda(tmp_path, navegador_pagina):
    informe = _informe(cupones=True)
    ruta = generar_pagina(informe, tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador_pagina, ruta, "lista")
    for _ in range(4):  # 8 -> 4 yogures
        _en_lista(page, 1).locator('[data-accion="menos"]').click()
    c = esperado(1, "dia", "Yogur natural pack 4 x 125 g", Cantidad(4, "ud"), cupones=True)
    page.click('.tabbar a[data-v="portienda"]')
    li = _tp(page).locator('li[data-tp-producto="1"]')
    assert euros(c.importe) in li.inner_text()
    total_lista = page.locator('#lista [data-cesta="dia:barata"] [data-total-general]').inner_text()
    assert _tp(page).locator('[data-tp-panel="dia"] [data-tp-subtotal]').inner_text() == total_lista
    page.click('.tabbar a[data-v="lista"]')
    _en_lista(page, 2).locator('[data-accion="quitar"]').click()
    page.click('.tabbar a[data-v="portienda"]')
    assert _tp(page).locator('li[data-tp-producto="2"]').count() == 0
    assert page.errores == []


def test_cupon_de_compra_de_mas_con_el_mismo_texto(tmp_path, navegador_pagina):
    informe = _informe(cupones=True)
    ruta = generar_pagina(informe, tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador_pagina, ruta, "lista")
    for _ in range(2):
        _en_lista(page, 1).locator('[data-accion="menos"]').click()  # 6 yogures
    c = esperado(1, "dia", "Yogur natural pack 4 x 125 g", Cantidad(6, "ud"), cupones=True)
    assert c.cupon_mas_hoy is not None
    page.click('.tabbar a[data-v="portienda"]')
    signo = "+" if c.cupon_mas_hoy >= 0 else "−"
    esperado_txt = (f"compras {c.envases}, pagas {signo}{euros(abs(c.cupon_mas_hoy))} hoy, "
                    f"ahorras {euros(c.descuento_cupon)} a medio plazo")
    assert esperado_txt in _tp(page).locator('li[data-tp-producto="1"]').inner_text()


def test_vale_y_en_casa_por_tienda(tmp_path, navegador_pagina):
    informe, sin, ruta = _con_vale(tmp_path)
    page = _abrir(navegador_pagina, ruta, "lista")
    page.click('.tabbar a[data-v="portienda"]')
    assert _tp(page).locator('[data-tp-panel="dia"] [data-tp-vale]').count() == 1
    assert _tp(page).locator('[data-tp-panel="dia"] [data-tp-subtotal]').inner_text() == euros(round(sin - 3, 2))
    page.click('.tabbar a[data-v="lista"]')
    _en_lista(page, 1).locator('[data-accion="casa"]').click()
    page.click('.tabbar a[data-v="portienda"]')
    assert _tp(page).locator('li[data-tp-producto="1"]').count() == 0
    casa = _tp(page).locator('[data-tp-panel="dia"] [data-tp-encasa-tienda]')
    assert casa.is_visible() and "Yogur natural" in casa.inner_text()
    assert page.errores == []


def test_tachar_se_guarda_al_recargar(tmp_path, navegador_pagina):
    ruta = generar_pagina(_informe(), tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador_pagina, ruta)
    _tp(page).locator('li[data-tp-producto="1"] input[type=checkbox]').check()
    page.reload()
    page.click('.tabbar a[data-v="portienda"]')
    assert _tp(page).locator('li[data-tp-producto="1"] input[type=checkbox]').is_checked()
    assert not _tp(page).locator('li[data-tp-producto="2"] input[type=checkbox]').is_checked()
    assert page.errores == []


def test_elegir_otra_cesta_cambia_la_pestana(tmp_path, navegador_pagina):
    ruta = generar_pagina(informe_ejemplo(), tmp_path / "p.html", cesta_lista=("combinada", "barata"))
    page = _abrir(navegador_pagina, ruta, "cestas")
    page.click('.seg.cestas [data-clave="condis"]')
    page.click('.tabbar a[data-v="portienda"]')
    assert _tp(page, "condis:barata").is_visible()
    assert not _tp(page, "combinada:barata").is_visible()
    assert page.errores == []


def test_en_casa_dentro_del_panel_de_su_tienda_en_servidor(tmp_path):
    from tests.test_edicion_js import _informe_con_bebida_en_casa
    h = generar_pagina(_informe_con_bebida_en_casa(), tmp_path / "p.html",
                       cesta_lista=("dia", "barata")).read_text(encoding="utf-8")
    b = _bloque_cesta(h, "dia:barata")
    m = re.search(r'data-tp-panel="dia".*?data-tp-encasa-tienda([^>]*)>(.*?)</div>', b, re.S)
    assert m and "hidden" not in m.group(1) and "Bebida de avena" in m.group(2)
    sin = re.search(r'<div class="encasa" data-tp-encasa( hidden)?>', b).group(1)
    assert sin  # el bloque de toda la cesta queda vacío: la tienda tiene panel


def test_en_casa_por_tienda_y_foco_al_tachar(tmp_path, navegador_pagina):
    ruta = generar_pagina(_informe(), tmp_path / "p.html", cesta_lista=("dia", "barata"))
    page = _abrir(navegador_pagina, ruta, "lista")
    _en_lista(page, 1).locator('[data-accion="casa"]').click()
    page.click('.tabbar a[data-v="portienda"]')
    en_panel = _tp(page).locator('[data-tp-panel="dia"] [data-tp-encasa-tienda]')
    assert en_panel.is_visible() and "Yogur natural" in en_panel.inner_text()
    assert not _tp(page).locator("[data-tp-encasa]").is_visible()
    casilla = _tp(page).locator('li[data-tp-producto="2"] input[type=checkbox]')
    casilla.focus()
    casilla.press("Space")
    assert page.evaluate("document.activeElement.id") == "pt2-dia-barata"
    assert page.errores == []
