"""Edición de la lista en la página: Chromium headless (Playwright), fichero local, sin red.

Los importes esperados salen de `coste_semana` con los mismos datos que usa la página.
"""

import re
from pathlib import Path

import pytest

from comparador.cestas import Opcion, construir_cestas
from comparador.costes import cargar_vida_util, coste_semana, vida_util_para
from comparador.cupones import Cupon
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
        prep=None, cupon=None):
    p = next(x for x in PRODUCTOS if x.id == pid)
    a = articulo(tienda, nombre, precio, formato=formato, contenido=contenido, oferta=oferta)
    vida = vida_util_para(p.seccion, a.categoria, a.nombre, REGLAS)
    coste = coste_semana(p.cantidad, a, vida, PESOS, p.unidad_lista, cupon=cupon)
    return Opcion(pid, tienda, a, tipo, coste, Valoracion(10, "verde", []), prep, cupon=cupon)


def _cup(producto, tipo, valor, minimo=None, unidades=1, pago=1.0):
    return Cupon(2, "dia", producto, "", tipo, float(valor), unidades, pago, minimo)


def _informe(cupones=False, vale=None) -> Informe:
    c_yogur = _cup("Yogur natural", "nxm", 3, unidades=3, pago=2.0) if cupones else None
    c_bebida = _cup("Bebida de avena", "euros_unidad", 0.5, minimo=3) if cupones else None
    c_parm = _cup("Parmesano rallado", "porcentaje", 25) if cupones else None
    opciones = [
        _op(1, "dia", "Yogur natural pack 4 x 125 g", 1.20, Cantidad(500, "g"), cupon=c_yogur),
        _op(1, "condis", "Yogur Condis pack 4 x 125 g", 1.50, Cantidad(500, "g")),
        _op(2, "dia", "Parmesano rallado", 1.50, Cantidad(100, "g"), cupon=c_parm),
        _op(2, "condis", "Parmesano rallado Condis", 1.90, Cantidad(100, "g")),
        _op(2, "dia", "Parmesano en cuña", 4.00, Cantidad(250, "g"), tipo="tm7",
            prep="Rallar la cuña en el TM7."),
        _op(2, "condis", "Parmesano cuña Condis", 4.50, Cantidad(250, "g"), tipo="tm7",
            prep="Rallar la cuña Condis en el TM7."),
        _op(3, "dia", "Bebida de avena 1 L", 2.00, Cantidad(1000, "ml"), oferta="2ª unidad 50%",
            cupon=c_bebida),
        _op(3, "condis", "Bebida de avena Condis 1 L", 2.40, Cantidad(1000, "ml")),
    ]
    return Informe(
        fecha="2026-12-01", tiendas=["dia", "condis"], fallidas={}, productos=PRODUCTOS,
        opciones=opciones, cestas=construir_cestas(PRODUCTOS, opciones, set(),
                                                   vales=[vale] if vale else []),
        no_encontrados=[], basicos=[], avisos=[], articulos_antiguos=set())


def esperado(pid, tienda, nombre, cantidad, cupones=False):
    p = next(x for x in PRODUCTOS if x.id == pid)
    o = next(o for o in _informe(cupones).opciones
             if o.producto_id == pid and o.tienda == tienda and o.articulo.nombre == nombre)
    vida = vida_util_para(p.seccion, o.articulo.categoria, o.articulo.nombre, REGLAS)
    return coste_semana(cantidad, o.articulo, vida, PESOS, p.unidad_lista, cupon=o.cupon)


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


# --- Ronda 1: pestaña Cestas, cantidades enormes, caseras ----------------------------------

def _con_ediciones(tmp_path, ediciones, informe=None):
    """Página con localStorage ya relleno; devuelve (playwright, navegador, página)."""
    ruta = generar_pagina(informe or _informe(), tmp_path / "p.html", cesta_lista=("dia", "barata"))
    pw = sync_api.sync_playwright().start()
    try:
        navegador = pw.chromium.launch()
    except Exception as e:
        pw.stop()
        pytest.skip(f"Chromium no disponible: {e}")
    page = navegador.new_page()
    page.set_default_timeout(3000)
    page.add_init_script(
        f"localStorage.setItem({CLAVE_GUARDADO!r}, JSON.stringify({ediciones}))")
    page.goto(ruta.as_uri())
    page.click('.tabbar a[data-v="lista"]')
    return pw, navegador, page


def test_la_pestana_cestas_refleja_los_cambios(pagina):
    hero = pagina.locator(f'#cestas .hero[data-cesta="{CESTA}"] em')
    resumen = pagina.locator(f'#cestas .resumen[data-cesta="{CESTA}"] .tot')
    original = hero.inner_text()
    assert original == resumen.inner_text()
    linea(pagina, 1).locator('[data-accion="quitar"]').click()
    nuevo = total(pagina)
    assert nuevo != original
    assert hero.inner_text() == nuevo and resumen.inner_text() == nuevo
    pagina.click('.tabbar a[data-v="cestas"]')
    assert pagina.locator(f'#cestas .resumen[data-cesta="{CESTA}"] [data-modificada]').is_visible()
    assert pagina.locator(f'#cestas .hero[data-cesta="{CESTA}"] [data-modificada]').is_visible()
    assert pagina.locator('.seg [data-modo="barata"] .total-modo').inner_text() == nuevo
    pagina.click('.tabbar a[data-v="lista"]')
    pagina.click(f'#lista [data-cesta="{CESTA}"] [data-deshacer]')
    assert hero.inner_text() == original and resumen.inner_text() == original
    assert not pagina.locator(f'#cestas .resumen[data-cesta="{CESTA}"] [data-modificada]').is_visible()
    assert pagina.locator('.seg [data-modo="barata"] .total-modo').inner_text() == original


@pytest.mark.parametrize("enorme", ["1e21", "1e300"])
def test_cantidad_guardada_enorme_se_limita(tmp_path, enorme):
    pw, navegador, page = _con_ediciones(tmp_path, f'{{"1":{{"qty":{enorme}}}}}')
    try:
        texto = linea(page, 1).inner_text() + total(page)
        assert "e+" not in texto and "NaN" not in texto and "undefined" not in texto
        assert linea(page, 1).locator("[data-cantidad]").inner_text() == "160 ud"
        assert linea(page, 1).locator('[data-accion="mas"]').is_disabled()
    finally:
        navegador.close()
        pw.stop()


def test_casera_varios_lotes_igual_que_cestas(tmp_path):
    from comparador.cestas import opciones_alternativas, cargar_recetas
    from dataclasses import replace
    recetas = cargar_recetas(CONFIG / "recetas.yaml")
    arts = {"leche entera": [articulo("dia", "Leche entera", 0.83, contenido=Cantidad(1000, "ml"))],
            "yogur natural": [articulo("dia", "Yogur natural suelto", 0.37, contenido=Cantidad(1, "ud"))]}
    informe = _informe()
    casera = opciones_alternativas(PRODUCTOS[0], arts, recetas, [])[0]
    assert casera.tipo == "casera"
    informe.opciones.append(casera)
    oid = f"o{len(informe.opciones) - 1}"
    for cantidad, lotes in ((16, 2), (24, 3)):
        esp = opciones_alternativas(replace(PRODUCTOS[0], cantidad=Cantidad(cantidad, "ud")),
                                    arts, recetas, [])[0].coste
        assert esp.envases == lotes
        pw, navegador, page = _con_ediciones(
            tmp_path, f'{{"1":{{"oid":"{oid}","qty":{cantidad}}}}}', informe)
        try:
            assert linea(page, 1).get_attribute("data-opcion") == oid
            assert linea(page, 1).get_attribute("data-envases") == str(lotes)
            assert importe(page, 1) == euros(esp.importe)
        finally:
            navegador.close()
            pw.stop()


# --- Despensa: «ya lo tengo» --------------------------------------------------------------

def encasa(page):
    return panel(page).locator("[data-encasa]")


def test_ya_lo_tengo_saca_la_linea_del_total_y_la_lista_en_casa(pagina):
    antes = euros_n(total(pagina))
    imp = euros_n(importe(pagina, 1))
    assert encasa(pagina).is_hidden()
    linea(pagina, 1).locator('[data-accion="casa"]').click()
    assert linea(pagina, 1).count() == 0
    assert total(pagina) == euros(round(antes - imp, 2))
    assert encasa(pagina).is_visible()
    assert "Yogur natural" in encasa(pagina).inner_text()
    assert "Ya tienes en casa" in encasa(pagina).inner_text()
    assert panel(pagina).locator("[data-quitados]").is_hidden()  # no es un «quitado»
    assert panel(pagina).locator("[data-edicion]").is_visible()
    guardado = pagina.evaluate("k => localStorage.getItem(k)", CLAVE_GUARDADO)
    assert '"casa":true' in guardado


def test_ya_lo_tengo_se_mantiene_al_recargar_y_se_puede_volver_a_anadir(pagina):
    antes = total(pagina)
    linea(pagina, 1).locator('[data-accion="casa"]').click()
    pagina.reload()
    pagina.click('.tabbar a[data-v="lista"]')
    assert linea(pagina, 1).count() == 0 and encasa(pagina).is_visible()
    encasa(pagina).locator('li[data-casa-producto="1"] [data-accion="anadir"]').click()
    assert linea(pagina, 1).count() == 1 and encasa(pagina).is_hidden()
    assert total(pagina) == antes
    assert pagina.evaluate("k => localStorage.getItem(k)", CLAVE_GUARDADO) is None


def test_deshacer_cambios_tambien_deshace_ya_lo_tengo(pagina):
    antes = total(pagina)
    linea(pagina, 1).locator('[data-accion="casa"]').click()
    pagina.click(f'#lista [data-cesta="{CESTA}"] [data-deshacer]')
    assert linea(pagina, 1).count() == 1 and total(pagina) == antes and encasa(pagina).is_hidden()


def _informe_con_bebida_en_casa():
    from dataclasses import replace
    base = _informe()
    productos = [replace(p, en_casa=(p.id == 3)) for p in PRODUCTOS]
    return replace(base, productos=productos,
                   cestas=construir_cestas(productos, base.opciones, set()))


def test_producto_en_casa_de_la_lista_no_cuenta_y_se_anade_solo_esta_semana(tmp_path):
    informe = _informe_con_bebida_en_casa()
    pw, navegador, page = _con_ediciones(tmp_path, "{}", informe)
    try:
        sin = informe.cestas.por_tienda["dia"]["barata"].total
        assert linea(page, 3).count() == 0
        assert encasa(page).is_visible() and "Bebida de avena" in encasa(page).inner_text()
        assert total(page) == euros(sin)
        encasa(page).locator('li[data-casa-producto="3"] [data-accion="anadir"]').click()
        c = esperado(3, "dia", "Bebida de avena 1 L", Cantidad(2, "ud"))
        assert linea(page, 3).count() == 1 and importe(page, 3) == euros(c.importe)
        assert total(page) == euros(round(sin + c.importe, 2))
        assert encasa(page).is_hidden()
        panel(page).locator("[data-deshacer]").click()
        assert linea(page, 3).count() == 0 and total(page) == euros(sin)
        # «Ya lo tengo» de otro producto convive con el que ya estaba en casa
        linea(page, 1).locator('[data-accion="casa"]').click()
        assert encasa(page).locator("li").count() == 2
    finally:
        navegador.close()
        pw.stop()


def test_la_frase_semanal_se_marca_con_la_lista_original_al_editar(tmp_path):
    informe = _informe()
    cesta = informe.cestas.por_tienda["dia"]["barata"]
    ids = ",".join(str(i) for i in sorted(o.producto_id for o in cesta.lineas))
    informe.historial_cestas = {"dia:barata": [("2026-11-24", round(cesta.total - 2.0, 2), ids, True)]}
    pw, navegador, page = _con_ediciones(tmp_path, "{}", informe)
    try:
        sem = page.locator(f'#cestas .resumen[data-cesta="{CESTA}"] [data-sem]')
        assert sem.inner_text() == "+2,00 € que la semana pasada"
        linea(page, 1).locator('[data-accion="quitar"]').click()
        assert sem.inner_text() == "+2,00 € que la semana pasada (con la lista original)"
        panel(page).locator("[data-deshacer]").click()
        assert sem.inner_text() == "+2,00 € que la semana pasada"
    finally:
        navegador.close()
        pw.stop()


# --- Cupones manuales: la edición recalcula igual que coste_semana ------------------------

@pytest.fixture
def pagina_cupones(tmp_path):
    informe = _informe(cupones=True)
    ruta = generar_pagina(informe, tmp_path / "p.html", cesta_lista=("dia", "barata"))
    with sync_api.sync_playwright() as pw:
        try:
            navegador = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"Chromium no disponible: {e}")
        page = navegador.new_page()
        page.set_default_timeout(3000)
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.goto(ruta.as_uri())
        page.click('.tabbar a[data-v="lista"]')
        yield page
        assert errores == []
        navegador.close()


def test_los_importes_iniciales_incluyen_el_cupon(pagina_cupones):
    for pid, nombre, cant in ((1, "Yogur natural pack 4 x 125 g", 8), (2, "Parmesano rallado", 200)):
        unidad = next(p for p in PRODUCTOS if p.id == pid).cantidad.unidad
        c = esperado(pid, "dia", nombre, Cantidad(cant, unidad), cupones=True)
        assert c.cupon is not None
        assert importe(pagina_cupones, pid) == euros(c.importe)
        assert "cupón manual" in linea(pagina_cupones, pid).inner_text()


def test_cupon_con_minimo_se_recalcula_al_cambiar_la_cantidad(pagina_cupones):
    vistos = set()
    for pulsaciones, qty in ((-1, 1), (1, 2), (1, 3), (1, 4)):
        accion = "mas" if pulsaciones > 0 else "menos"
        linea(pagina_cupones, 3).locator(f'[data-accion="{accion}"]').click()
        c = esperado(3, "dia", "Bebida de avena 1 L", Cantidad(qty, "ud"), cupones=True)
        vistos.add(c.cupon is not None)
        assert importe(pagina_cupones, 3) == euros(c.importe), qty
        assert linea(pagina_cupones, 3).get_attribute("data-envases") == str(c.envases)
    assert vistos == {True, False}  # con 1 y 2 envases no llega al mínimo de 3


def test_cupon_nxm_compra_de_mas_igual_que_coste_semana(pagina_cupones):
    for _ in range(3):  # 8 -> 5 unidades
        linea(pagina_cupones, 1).locator('[data-accion="menos"]').click()
    for qty in (5, 4, 12, 13):
        while True:
            actual = float(linea(pagina_cupones, 1).locator("[data-cantidad]").inner_text().split()[0])
            if actual == qty:
                break
            linea(pagina_cupones, 1).locator(
                f'[data-accion="{"mas" if actual < qty else "menos"}"]').click()
        c = esperado(1, "dia", "Yogur natural pack 4 x 125 g", Cantidad(qty, "ud"), cupones=True)
        assert importe(pagina_cupones, 1) == euros(c.importe), qty
        assert linea(pagina_cupones, 1).get_attribute("data-envases") == str(c.envases), qty


def test_cupon_porcentaje_en_gramos(pagina_cupones):
    for _ in range(2):
        linea(pagina_cupones, 2).locator('[data-accion="mas"]').click()  # 200 -> 300 g
    c = esperado(2, "dia", "Parmesano rallado", Cantidad(300, "g"), cupones=True)
    assert importe(pagina_cupones, 2) == euros(c.importe) and c.descuento_cupon > 0


def test_cambiar_a_otra_opcion_sin_cupon_quita_el_descuento(pagina_cupones):
    pagina_cupones.click('.tabbar a[data-v="cestas"]')
    pagina_cupones.click('.seg.cestas [data-clave="combinada"]')
    pagina_cupones.click('.tabbar a[data-v="lista"]')
    comb = pagina_cupones.locator('#lista [data-cesta="combinada:barata"]')
    condis = pagina_cupones.evaluate("""() => JSON.parse(document.getElementById('datos').textContent)
        .productos.find(p => p.id === 3).opciones.find(o => o.tienda === 'condis').id""")
    comb.locator('li[data-producto="3"] select[data-accion="cambiar"]').select_option(condis)
    c = esperado(3, "condis", "Bebida de avena Condis 1 L", Cantidad(2, "ud"), cupones=True)
    assert comb.locator('li[data-producto="3"] .r').inner_text() == euros(c.importe)
    assert "cupón manual" not in comb.locator('li[data-producto="3"]').inner_text()


def _con_vale(tmp_path):
    sin = _informe(cupones=True).cestas.por_tienda["dia"]["barata"].total
    vale = _cup("", "importe_fijo", 3, minimo=sin)
    informe = _informe(cupones=True, vale=vale)
    ruta = generar_pagina(informe, tmp_path / "p.html", cesta_lista=("dia", "barata"))
    return informe, sin, ruta


def test_vale_de_cesta_se_recalcula_con_el_subtotal(tmp_path):
    informe, sin, ruta = _con_vale(tmp_path)
    with sync_api.sync_playwright() as pw:
        try:
            navegador = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"Chromium no disponible: {e}")
        page = navegador.new_page()
        page.set_default_timeout(3000)
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.goto(ruta.as_uri())
        page.click('.tabbar a[data-v="lista"]')
        assert informe.cestas.por_tienda["dia"]["barata"].total == round(sin - 3, 2)
        assert total(page) == euros(round(sin - 3, 2))
        assert panel(page).locator(".card[data-tienda='dia'] .vale").count() == 1
        imp = euros_n(importe(page, 1))
        linea(page, 1).locator('[data-accion="quitar"]').click()  # el subtotal ya no llega
        assert panel(page).locator(".card[data-tienda='dia'] .vale").count() == 0
        assert total(page) == euros(round(sin - imp, 2))
        panel(page).locator("[data-deshacer]").click()
        assert total(page) == euros(round(sin - 3, 2))
        assert errores == []
        navegador.close()


def _etiqueta_compra_de_mas(c):
    signo = "+" if c.cupon_mas_hoy >= 0 else "−"
    return (f"compras {c.envases}, pagas {signo}{euros(abs(c.cupon_mas_hoy))} hoy, "
            f"ahorras {euros(c.descuento_cupon)} a medio plazo")


def test_cupon_de_compra_de_mas_dice_lo_que_pagas_hoy_y_lo_que_ahorras_luego(pagina_cupones):
    for qty in (8, 4, 12, 13):  # 8 es la cantidad original (la etiqueta viene del JSON)
        while True:
            actual = float(linea(pagina_cupones, 1).locator("[data-cantidad]").inner_text().split()[0])
            if actual == qty:
                break
            linea(pagina_cupones, 1).locator(
                f'[data-accion="{"mas" if actual < qty else "menos"}"]').click()
        c = esperado(1, "dia", "Yogur natural pack 4 x 125 g", Cantidad(qty, "ud"), cupones=True)
        texto = linea(pagina_cupones, 1).locator("small").inner_text()
        if c.cupon_mas_hoy is None:
            assert "pagas" not in texto, qty
        else:
            assert _etiqueta_compra_de_mas(c) in texto, (qty, texto)
        assert "ahorras" not in texto.replace("a medio plazo", "") or c.cupon_mas_hoy is not None
