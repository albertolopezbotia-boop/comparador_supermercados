"""Lista para el móvil: renderizado, escape de datos y comportamiento (Chromium headless, sin red)."""

import re
from dataclasses import replace

import pytest

from comparador.cestas import construir_cestas
from comparador.modelo import Cantidad, ProductoLista
from comparador.web.generar import generar_pagina
from comparador.web.movil import generar_lista_movil
from tests._informe_ejemplo import informe_ejemplo, opcion

HOSTIL = '</script><img src=x onerror=alert(1)>&"\''


def informe_movil(nombre_hostil="Arroz integral"):
    """Ejemplo con secciones fuera de orden y un producto en casa."""
    inf = informe_ejemplo(nombre_hostil)
    productos = [
        ProductoLista(1, "Arroz integral", Cantidad(340, "g"), "Despensa", None, True, ""),
        ProductoLista(2, "Hummus", Cantidad(2, "ud"), "Despensa", None, True, ""),
        ProductoLista(3, "Yogur natural", Cantidad(8, "ud"), "Lácteos", None, True, ""),
        ProductoLista(4, "Rabanitos", Cantidad(1, "ud"), "Verdura y fruta", None, True, ""),
        ProductoLista(6, "Salmón", Cantidad(1, "ud"), "Carne pescado y huevos", None, True, ""),
        ProductoLista(7, "Velas", Cantidad(1, "ud"), "Hogar", None, True, ""),
        ProductoLista(8, "Sal gorda", Cantidad(1, "ud"), "Despensa", None, True, "", "", True),
    ]
    extra = [
        opcion(3, "dia", "Yogur Dia", 1.0, 10, "verde", []),
        opcion(4, "dia", "Rabanitos Dia", 0.8, 10, "verde", []),
        opcion(6, "dia", "Salmón Dia", 5.0, 10, "verde", []),
        opcion(7, "dia", "Velas Dia", 2.0, 10, "verde", []),
        opcion(8, "dia", "Sal Dia", 0.5, 10, "verde", []),
        opcion(3, "condis", "Yogur Condis", 1.4, 10, "verde", []),
    ]
    opciones = inf.opciones + extra
    nombres_prod = productos[:]
    return replace(inf, productos=nombres_prod, opciones=opciones,
                   cestas=construir_cestas(productos, opciones, {"lidl"}))


@pytest.fixture
def texto(tmp_path):
    ruta = generar_lista_movil(informe_movil(), tmp_path / "m.html")
    return ruta.read_text(encoding="utf-8")


def panel(texto, key="dia:barata"):
    ini = texto.index(f'data-cesta="{key}"')
    fin = texto.find('data-cesta="', ini + 20)
    return texto[ini:fin if fin > 0 else len(texto)]


def test_nota_y_sin_recursos_externos(texto):
    assert "Para cambiar productos, usa la página principal" in texto
    assert "<script src=" not in texto and "<link" not in texto
    assert not re.search(r"https?://", texto)


def test_selector_con_cestas_elegibles_y_defecto(texto):
    assert 'data-selector' in texto
    assert 'value="combinada:saludable"' in texto and "selected" in texto
    assert 'value="dia:barata"' in texto


def test_agrupa_por_tienda_y_secciones_en_orden(texto):
    p = panel(texto, "dia:saludable")
    assert p.index("Verdura y fruta") < p.index("Carne pescado y huevos") < p.index("Lácteos") \
        < p.index("Despensa") < p.index("Hogar")
    assert "Rabanitos Dia" in p and "Yogur Dia" in p


def test_lineas_con_articulo_envases_y_precio(texto):
    p = panel(texto, "dia:saludable")
    assert "Hummus clásico" in p and "&times; 2" in p and "5,80 €" in p


def test_bloque_en_casa_colapsado(texto):
    assert "<details" in texto
    p = panel(texto, "dia:saludable")
    assert "Ya tienes en casa" in p and "Sal gorda" in p
    assert "Sal gorda" not in p[:p.index("Ya tienes en casa")]


def test_totales_por_tienda_con_importes(texto):
    p = panel(texto, "dia:saludable")
    assert 'data-importe="5.8"' in p
    assert "data-en-carro" in p and "data-pendiente" in p


def test_producto_hostil_escapado_y_script_unico(tmp_path):
    inf = informe_movil(HOSTIL)
    h = generar_lista_movil(inf, tmp_path / "m.html").read_text(encoding="utf-8")
    assert "<img" not in h and "&lt;/script&gt;" in h
    assert len(re.findall(r"</script>", h)) == len(re.findall(r"<script", h))
    assert not re.search(r"<[^>]*onerror", h)


def test_json_incrustado_escapado(tmp_path):
    h = generar_lista_movil(informe_movil(), tmp_path / "m.html").read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="datos">(.*?)</script>', h, re.S)
    assert m and "<" not in m.group(1) and "&" not in m.group(1)


def test_avisos_tienda_fallida_y_precios_antiguos(texto):
    p = panel(texto, "combinada:saludable")
    aviso = p[p.index('class="aviso"'):]
    assert "Tienda con fallos" in aviso and "Condis" in aviso and "no respondió" in aviso
    assert re.search(r"\d+ precios? antiguos?", aviso)


def test_sin_avisos_si_todo_va_bien(tmp_path):
    inf = replace(informe_movil(), fallidas={}, articulos_antiguos=set())
    h = generar_lista_movil(inf, tmp_path / "m.html").read_text(encoding="utf-8")
    assert "Tienda con fallos" not in h and "antiguo" not in h


def test_escribir_salidas_genera_la_lista_movil(tmp_path):
    from comparador import proceso
    proceso.escribir_salidas(informe_ejemplo(), tmp_path / "s", dir_config=tmp_path / "x")
    assert (tmp_path / "s" / "lista_movil_2026-12-01.html").exists()


def test_pagina_principal_enlaza_la_lista_movil(tmp_path):
    h = generar_pagina(informe_ejemplo(), tmp_path / "p.html").read_text(encoding="utf-8")
    assert 'href="lista_movil_2026-12-01.html"' in h and "Abrir lista para el móvil" in h


# --- Comportamiento en el navegador ------------------------------------------------------

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture
def movil(tmp_path):
    ruta = generar_lista_movil(informe_movil(), tmp_path / "m.html")
    with sync_api.sync_playwright() as pw:
        try:
            navegador = pw.chromium.launch()
        except Exception as e:
            pytest.skip(f"Chromium no disponible: {e}")
        ctx = navegador.new_context(offline=True, viewport={"width": 390, "height": 800})
        page = ctx.new_page()
        page.set_default_timeout(3000)
        errores = []
        page.on("pageerror", lambda e: errores.append(str(e)))
        page.goto(ruta.as_uri())
        page.errores = errores
        yield page
        assert errores == []
        navegador.close()


def activo(page):
    return page.locator("[data-cesta]:not([hidden])").first


def test_marcar_mueve_al_final_y_actualiza_totales(movil):
    p = activo(movil)
    assert p.get_attribute("data-cesta") == "combinada:saludable"
    seccion = p.locator("ul").filter(has_text="Hummus").first
    primera = seccion.locator("li").first
    nombre = primera.inner_text()
    primera.locator("input").check()
    assert seccion.locator("li").last.inner_text() == nombre
    assert "hecha" in seccion.locator("li").last.get_attribute("class")
    tienda = primera.locator("xpath=ancestor::*[@data-tienda]")
    assert "0,00 €" not in tienda.locator("[data-en-carro]").inner_text()


def test_persiste_al_recargar_y_desmarcar_todo(movil):
    p = activo(movil)
    p.locator("li input").first.check()
    movil.reload()
    assert activo(movil).locator("li.hecha").count() == 1
    movil.click("[data-desmarcar]")
    movil.click("[data-desmarcar]")
    assert activo(movil).locator("li.hecha").count() == 0
    movil.reload()
    assert activo(movil).locator("li.hecha").count() == 0


def test_cambio_de_cesta_se_recuerda_y_marcas_son_por_cesta(movil):
    activo(movil).locator("li input").first.check()
    movil.select_option("[data-selector]", "dia:barata")
    assert activo(movil).get_attribute("data-cesta") == "dia:barata"
    assert activo(movil).locator("li.hecha").count() == 0
    movil.reload()
    assert activo(movil).get_attribute("data-cesta") == "dia:barata"
    movil.select_option("[data-selector]", "combinada:saludable")
    assert activo(movil).locator("li.hecha").count() == 1


def test_desmarcar_todo_pide_segundo_toque_sin_confirm(movil):
    movil.on("dialog", lambda d: (_ for _ in ()).throw(AssertionError("confirm")))
    activo(movil).locator("li input").first.check()
    movil.click("[data-desmarcar]")
    assert activo(movil).locator("li.hecha").count() == 1
    assert "Seguro" in movil.inner_text("[data-desmarcar]")
    movil.click("[data-desmarcar]")
    assert activo(movil).locator("li.hecha").count() == 0
    assert "Desmarcar todo" in movil.inner_text("[data-desmarcar]")


def test_cambiar_de_cesta_repone_el_boton_desmarcar(movil):
    assert movil.get_attribute("[data-desmarcar]", "aria-live") == "polite"
    movil.click("[data-desmarcar]")
    assert "Seguro" in movil.inner_text("[data-desmarcar]")
    movil.select_option("[data-selector]", "dia:barata")
    assert "Desmarcar todo" in movil.inner_text("[data-desmarcar]")
    activo(movil).locator("li input").first.check()
    movil.click("[data-desmarcar]")  # primer toque otra vez: no borra
    assert activo(movil).locator("li.hecha").count() == 1


def test_objetivos_tactiles_grandes(movil):
    caja = activo(movil).locator("li").first.bounding_box()
    assert caja["height"] >= 48
    assert movil.locator("[data-selector]").bounding_box()["height"] >= 48
    assert movil.locator("[data-desmarcar]").bounding_box()["height"] >= 48
