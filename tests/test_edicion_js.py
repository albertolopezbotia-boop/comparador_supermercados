"""Edición de la lista en la página: Chromium headless (Playwright), fichero local, sin red.

Los importes esperados salen de `coste_semana` con los mismos datos que usa la página.
"""

import re
from pathlib import Path

import pytest

from comparador.cestas import Opcion, construir_cestas
from comparador.costes import cargar_vida_util, coste_semana, vida_util_para
from comparador.lista import cargar_pesos
from comparador.modelo import Cantidad, ProductoLista
from comparador.salud.valorar import Valoracion
from comparador.web.generar import Informe, euros, generar_pagina
from tests._informe_ejemplo import articulo

sync_api = pytest.importorskip("playwright.sync_api")

CONFIG = Path(__file__).resolve().parent.parent / "config"
PESOS = cargar_pesos(CONFIG / "pesos_medios.csv")
REGLAS = cargar_vida_util(CONFIG / "vida_util.csv")
CESTA = "dia:barata"
CLAVE_GUARDADO = f"comparador_edicion_2026-12-01_{CESTA}"

PRODUCTOS = [
    ProductoLista(1, "Yogur natural", Cantidad(8, "ud"), "Lácteos", None, True, "", "ud"),
    ProductoLista(2, "Parmesano rallado", Cantidad(200, "g"), "Lácteos", "Parmesano en cuña",
                  True, "", "g"),
    ProductoLista(3, "Bebida de avena", Cantidad(2, "ud"), "Despensa", None, True, "", "brik"),
]


def _op(pid, tienda, nombre, precio, contenido, formato="", tipo="normal", oferta=None,
        prep=None):
    p = next(x for x in PRODUCTOS if x.id == pid)
    a = articulo(tienda, nombre, precio, formato=formato, contenido=contenido, oferta=oferta)
    vida = vida_util_para(p.seccion, a.categoria, a.nombre, REGLAS)
    coste = coste_semana(p.cantidad, a, vida, PESOS, p.unidad_lista)
    return Opcion(pid, tienda, a, tipo, coste, Valoracion(10, "verde", []), prep)


def _informe() -> Informe:
    opciones = [
        _op(1, "dia", "Yogur natural pack 4 x 125 g", 1.20, Cantidad(500, "g")),
        _op(1, "condis", "Yogur Condis pack 4 x 125 g", 1.50, Cantidad(500, "g")),
        _op(2, "dia", "Parmesano rallado", 1.50, Cantidad(100, "g")),
        _op(2, "condis", "Parmesano rallado Condis", 1.90, Cantidad(100, "g")),
        _op(2, "dia", "Parmesano en cuña", 4.00, Cantidad(250, "g"), tipo="tm7",
            prep="Rallar la cuña en el TM7."),
        _op(2, "condis", "Parmesano cuña Condis", 4.50, Cantidad(250, "g"), tipo="tm7",
            prep="Rallar la cuña Condis en el TM7."),
        _op(3, "dia", "Bebida de avena 1 L", 2.00, Cantidad(1000, "ml"), oferta="2ª unidad 50%"),
        _op(3, "condis", "Bebida de avena Condis 1 L", 2.40, Cantidad(1000, "ml")),
    ]
    return Informe(
        fecha="2026-12-01", tiendas=["dia", "condis"], fallidas={}, productos=PRODUCTOS,
        opciones=opciones, cestas=construir_cestas(PRODUCTOS, opciones, set()),
        no_encontrados=[], basicos=[], avisos=[], articulos_antiguos=set())


def esperado(pid, tienda, nombre, cantidad):
    p = next(x for x in PRODUCTOS if x.id == pid)
    o = next(o for o in _informe().opciones
             if o.producto_id == pid and o.tienda == tienda and o.articulo.nombre == nombre)
    vida = vida_util_para(p.seccion, o.articulo.categoria, o.articulo.nombre, REGLAS)
    return coste_semana(cantidad, o.articulo, vida, PESOS, p.unidad_lista)


@pytest.fixture
def pagina(tmp_path):
    ruta = generar_pagina(_informe(), tmp_path / "p.html", cesta_lista=("dia", "barata"))
    with sync_api.sync_playwright() as pw:
        try:
            navegador = pw.chromium.launch()
        except Exception as e:  # Chromium no instalado
            pytest.skip(f"Chromium no disponible: {e}")
        ctx = navegador.new_context(offline=True)
        page = ctx.new_page()
        page.set_default_timeout(3000)
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.goto(ruta.as_uri())
        page.click('.tabbar a[data-v="lista"]')
        page.errores = errores
        yield page
        assert errores == []
        navegador.close()


def panel(page):
    return page.locator(f'#lista [data-cesta="{CESTA}"]')


def linea(page, pid):
    return panel(page).locator(f'li[data-producto="{pid}"]')


def importe(page, pid):
    return linea(page, pid).locator(".r").inner_text()


def total(page):
    return panel(page).locator("[data-total-general]").inner_text()


def euros_n(texto):
    return float(re.sub(r"[^\d,]", "", texto).replace(",", "."))


def test_seis_yogures_dan_el_importe_de_coste_semana(pagina):
    for _ in range(2):
        linea(pagina, 1).locator('[data-accion="menos"]').click()
    c = esperado(1, "dia", "Yogur natural pack 4 x 125 g", Cantidad(6, "ud"))
    assert c.envases == 2
    assert linea(pagina, 1).get_attribute("data-envases") == "2"
    assert importe(pagina, 1) == euros(c.importe)
    assert "modificado" in linea(pagina, 1).inner_text()
    linea(pagina, 1).locator('[data-accion="menos"]').click()  # 5 -> 2 envases
    linea(pagina, 1).locator('[data-accion="menos"]').click()  # 4 -> 1 envase
    c4 = esperado(1, "dia", "Yogur natural pack 4 x 125 g", Cantidad(4, "ud"))
    assert linea(pagina, 1).get_attribute("data-envases") == str(c4.envases) == "1"
    assert importe(pagina, 1) == euros(c4.importe)


def test_quitar_resta_el_importe_del_total(pagina):
    antes = euros_n(total(pagina))
    imp = euros_n(importe(pagina, 1))
    linea(pagina, 1).locator('[data-accion="quitar"]').click()
    assert linea(pagina, 1).count() == 0
    assert total(pagina) == euros(round(antes - imp, 2))


def test_cambiar_parmesano_por_su_alternativa_tm7(pagina):
    antes = euros_n(total(pagina))
    imp = euros_n(importe(pagina, 2))
    cuna = pagina.evaluate("""() => JSON.parse(document.getElementById('datos').textContent)
        .productos.find(p => p.id === 2).opciones
        .find(o => o.tipo === 'tm7' && o.tienda === 'dia').id""")
    linea(pagina, 2).locator('select[data-accion="cambiar"]').select_option(cuna)
    c = esperado(2, "dia", "Parmesano en cuña", Cantidad(200, "g"))
    assert linea(pagina, 2).get_attribute("data-opcion") == cuna
    assert "Parmesano en cuña" in linea(pagina, 2).inner_text()
    assert "modificado" in linea(pagina, 2).inner_text()
    assert importe(pagina, 2) == euros(c.importe)
    assert total(pagina) == euros(round(antes - imp + c.importe, 2))
    casa = panel(pagina).locator("[data-casa]")
    assert casa.is_visible() and "Rallar la cuña en el TM7." in casa.inner_text()


def test_cambiar_a_otra_tienda_mueve_la_linea_de_seccion(pagina):
    pagina.click('.tabbar a[data-v="cestas"]')
    pagina.click('.seg.cestas [data-clave="combinada"]')
    pagina.click('.tabbar a[data-v="lista"]')
    comb = pagina.locator('#lista [data-cesta="combinada:barata"]')
    condis = pagina.evaluate("""() => JSON.parse(document.getElementById('datos').textContent)
        .productos.find(p => p.id === 1).opciones.find(o => o.tienda === 'condis').id""")
    comb.locator('li[data-producto="1"] select[data-accion="cambiar"]').select_option(condis)
    assert comb.locator('.card[data-tienda="condis"] li[data-producto="1"]').count() == 1
    assert comb.locator('.card[data-tienda="dia"] li[data-producto="1"]').count() == 0
    # en la cesta de una sola tienda no se ofrecen opciones de la otra
    solo_dia = panel(pagina).locator('li[data-producto="1"] select[data-accion="cambiar"] option')
    assert solo_dia.count() == 0


def test_oferta_segunda_unidad_al_50_igual_que_coste_semana(pagina):
    base = esperado(3, "dia", "Bebida de avena 1 L", Cantidad(2, "ud"))
    assert importe(pagina, 3) == euros(base.importe)
    linea(pagina, 3).locator('[data-accion="mas"]').click()
    c = esperado(3, "dia", "Bebida de avena 1 L", Cantidad(3, "ud"))
    assert c.importe == 5.0 and c.envases == 3
    assert importe(pagina, 3) == euros(c.importe)
    assert linea(pagina, 3).get_attribute("data-envases") == "3"


def test_los_cambios_se_mantienen_al_recargar(pagina):
    linea(pagina, 1).locator('[data-accion="quitar"]').click()
    linea(pagina, 3).locator('[data-accion="mas"]').click()
    tot = total(pagina)
    assert pagina.evaluate("k => localStorage.getItem(k)", CLAVE_GUARDADO)
    pagina.reload()
    pagina.click('.tabbar a[data-v="lista"]')
    assert linea(pagina, 1).count() == 0
    assert total(pagina) == tot
    assert importe(pagina, 3) == euros(
        esperado(3, "dia", "Bebida de avena 1 L", Cantidad(3, "ud")).importe)


def test_deshacer_cambios_restaura_lo_generado(pagina):
    antes = total(pagina)
    linea(pagina, 1).locator('[data-accion="quitar"]').click()
    assert total(pagina) != antes
    pagina.click(f'#lista [data-cesta="{CESTA}"] [data-deshacer]')
    assert total(pagina) == antes
    assert linea(pagina, 1).count() == 1
    assert pagina.evaluate("k => localStorage.getItem(k)", CLAVE_GUARDADO) is None


def test_cada_cesta_guarda_sus_cambios_por_separado(pagina):
    linea(pagina, 1).locator('[data-accion="quitar"]').click()
    otra = pagina.locator('#lista [data-cesta="condis:barata"]')
    assert otra.locator('li[data-producto="1"]').count() == 1
    assert pagina.evaluate("k => localStorage.getItem(k)",
                           "comparador_edicion_2026-12-01_condis:barata") is None


def test_clave_guardada_corrupta_se_ignora(tmp_path):
    ruta = generar_pagina(_informe(), tmp_path / "p.html", cesta_lista=("dia", "barata"))
    with sync_api.sync_playwright() as pw:
        try:
            navegador = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"Chromium no disponible: {e}")
        page = navegador.new_page()
        page.set_default_timeout(3000)
        page.add_init_script(
            f"localStorage.setItem({CLAVE_GUARDADO!r}, '{{\"1\":{{\"qty\":\"x\"}},\"99\":1')")
        page.goto(ruta.as_uri())
        page.click('.tabbar a[data-v="lista"]')
        assert linea(page, 1).count() == 1
        navegador.close()


def test_si_el_navegador_no_guarda_la_edicion_sigue_funcionando(tmp_path):
    ruta = generar_pagina(_informe(), tmp_path / "p.html", cesta_lista=("dia", "barata"))
    with sync_api.sync_playwright() as pw:
        try:
            navegador = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"Chromium no disponible: {e}")
        page = navegador.new_page()
        page.set_default_timeout(3000)
        page.add_init_script(
            "Object.defineProperty(window,'localStorage',{get(){throw new Error('no')}})")
        page.goto(ruta.as_uri())
        page.click('.tabbar a[data-v="lista"]')
        linea(page, 1).locator('[data-accion="quitar"]').click()
        assert linea(page, 1).count() == 0
        navegador.close()
