import json
import re

from dataclasses import replace

from comparador.cestas import construir_cestas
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
    seccion = h[h.index('id="lidl"'):h.index('</main>')]
    assert "Ofertas de Lidl que casan con tu lista" in seccion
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


# --- Aspecto v2: pestañas, selector de cestas, tarjetas cara a cara -----------------------

def _boton(h, atributo, valor):
    m = re.search(rf'<button[^>]*{atributo}="{re.escape(valor)}"[^>]*>', h)
    assert m, f"no hay botón {atributo}={valor}"
    return m.group(0)


def test_pestanas_y_vistas(tmp_path):
    h = html(tmp_path)
    for vista in ("cestas", "productos", "lista", "lidl"):
        assert f'id="{vista}"' in h and f'href="#{vista}"' in h
    assert 'class="topbar"' in h and 'class="tabbar"' in h


def test_selector_de_cestas_por_defecto_combinada_sana(tmp_path):
    h = html(tmp_path)
    assert 'aria-pressed="true"' in _boton(h, "data-clave", "combinada")
    assert 'aria-pressed="true"' in _boton(h, "data-modo", "saludable")
    assert 'aria-pressed="false"' in _boton(h, "data-modo", "barata")
    panel = re.search(r'<[^>]*data-cesta="combinada:saludable"[^>]*>', h).group(0)
    assert "hidden" not in panel
    assert "hidden" in re.search(r'<[^>]*data-cesta="dia:barata"[^>]*>', h).group(0)


def test_selector_respeta_cesta_lista(tmp_path):
    h = html(tmp_path, cesta_lista=("condis", "barata"))
    assert 'aria-pressed="true"' in _boton(h, "data-clave", "condis")
    assert 'aria-pressed="true"' in _boton(h, "data-modo", "barata")


def test_elegibles_dibujadas(tmp_path):
    h = html(tmp_path)
    for titulo in ("Dia + Condis", "Solo Dia", "Solo Condis"):
        assert titulo in h
    for clave in ("combinada", "dia", "condis"):
        assert f'data-clave="{clave}"' in h
    assert 'data-clave="lidl"' not in h  # Lidl no tiene cesta


def test_una_sola_tienda_no_duplica_la_combinada(tmp_path):
    inf = informe_ejemplo()
    inf.opciones = [o for o in inf.opciones if o.tienda in ("dia", "lidl")]
    from comparador.cestas import construir_cestas
    inf.cestas = construir_cestas(inf.productos, inf.opciones, {"lidl"})
    h = html(tmp_path, inf)
    assert 'data-clave="combinada"' not in h
    assert 'data-clave="dia"' in h
    assert 'aria-pressed="true"' in _boton(h, "data-clave", "dia")  # por defecto, la única tienda


def test_chips_con_contadores_reales(tmp_path):
    h = html(tmp_path)
    inf = informe_ejemplo()
    assert f'data-f="todos" aria-pressed="true">Todos<i>{len(inf.productos)}</i>' in h
    for f in ("sano", "barato", "oferta", "revisar"):
        assert re.search(rf'data-f="{f}"[^>]*>[^<]*<i>\d+</i>', h)
    tarjetas = re.findall(r'<article class="cmp" data-tags="([^"]*)"', h)
    assert len(tarjetas) == len(inf.productos)
    n_revisar = sum("revisar" in t.split() for t in tarjetas)
    assert f'<i>{n_revisar}</i>' in h[h.index('data-f="revisar"'):][:120]


def test_tarjeta_cara_a_cara_con_cifra_y_explicacion(tmp_path):
    h = html(tmp_path)
    hummus = h[h.index('data-producto="2"'):]
    hummus = hummus[:hummus.index("</article>")]
    assert "+3 pts" in hummus  # gana el más sano: 6/10 frente a 3/10
    assert 'class="vs"' in hummus and "Hummus Condis" in hummus and "Hummus clásico" in hummus
    assert "Ver más opciones (1)" in hummus  # Lidl, solo informativa
    arroz = h[h.index('data-producto="1"'):]
    arroz = arroz[:arroz.index("</article>")]
    assert "−" in arroz  # diferencia en euros a favor del más barato


def test_alternativas_son_sugerencias_fuera_de_la_cesta(tmp_path):
    h = html(tmp_path)
    inf = informe_ejemplo()
    assert "Sugerencia" in h and "Leche + yogur" in h and "Dejar reposar 8 h." in h
    # ni en la lista ni en los totales de ninguna cesta
    lista = h[h.index('id="lista"'):h.index('id="lidl"')]
    assert "Leche + yogur" not in lista
    casera = [o for o in inf.opciones if o.tipo == "casera"][0]
    for modos in [inf.cestas.combinada, *inf.cestas.por_tienda.values()]:
        for cesta in modos.values():
            assert casera not in cesta.lineas


def test_para_preparar_en_casa_vacio_por_defecto(tmp_path):
    h = html(tmp_path)
    lista = h[h.index('id="lista"'):h.index('id="lidl"')]
    assert "Para preparar en casa" in lista and "data-casa" in lista
    assert not re.search(r'<ul[^>]*data-casa[^>]*>\s*<li', lista)


def test_lineas_de_lista_con_ids_estables(tmp_path):
    h = html(tmp_path)
    lista = h[h.index('id="lista"'):h.index('id="lidl"')]
    assert re.search(r'<li data-producto="\d+" data-opcion="o\d+"', lista)


def _datos(h):
    m = re.search(r'<script type="application/json" id="datos">(.*?)</script>', h, re.S)
    assert m
    return m.group(1), json.loads(m.group(1))


def test_datos_json_incrustados(tmp_path):
    _, datos = _datos(html(tmp_path))
    assert datos["fecha"] == "2026-12-01"
    hummus = next(p for p in datos["productos"] if p["nombre"] == "Hummus")
    assert hummus["cantidad"] == {"valor": 2, "unidad": "ud"}
    dia = next(o for o in hummus["opciones"] if o["tienda"] == "dia")
    for campo in ("id", "tienda", "tipo", "precio", "contenido", "al_peso", "oferta",
                  "valoracion", "preparacion"):
        assert campo in dia
    assert dia["oferta"]["texto"] == "2a unidad"
    assert "combinada:saludable" in datos["cestas"]
    ids = {o["id"] for p in datos["productos"] for o in p["opciones"]}
    assert all(l["opcion"] in ids for linea in datos["cestas"].values() for l in linea)


def test_datos_json_no_se_puede_escapar_del_script(tmp_path):
    hostil = "</script><img src=x onerror=alert(1)> & <!--"
    h = html(tmp_path, informe_ejemplo(hostil))
    crudo, datos = _datos(h)
    assert "<" not in crudo and ">" not in crudo and "&" not in crudo
    assert r"\u003c/script\u003e" in crudo
    assert any(o["nombre"] == hostil for p in datos["productos"] for o in p["opciones"])
    assert "</script><img" not in h


# --- Correcciones de la revisión (Playwright local, sin red) ---------------------------------

def _chromium():
    pytest = __import__("pytest")
    sync = pytest.importorskip("playwright.sync_api")
    return sync.sync_playwright()


def test_sin_js_se_ven_las_cuatro_vistas(tmp_path):
    ruta = generar_pagina(informe_ejemplo(), tmp_path / "p.html")
    with _chromium() as pw:
        try:
            nav = pw.chromium.launch()
        except Exception as e:  # Chromium no instalado
            __import__("pytest").skip(str(e))
        pag = nav.new_context(java_script_enabled=False).new_page()
        pag.goto(ruta.as_uri())
        for vista in ("cestas", "productos", "lista", "lidl"):
            assert pag.is_visible(f"#{vista}"), vista
        assert not pag.is_visible(".seg")
        nav.close()


def test_clave_guardada_corrupta_no_rompe_los_chips(tmp_path):
    ruta = generar_pagina(informe_ejemplo(), tmp_path / "p.html")
    with _chromium() as pw:
        try:
            nav = pw.chromium.launch()
        except Exception as e:
            __import__("pytest").skip(str(e))
        pag = nav.new_page()
        errores = []
        pag.on("pageerror", lambda e: errores.append(str(e)))
        pag.goto(ruta.as_uri())
        pag.evaluate("localStorage.setItem('comparador_cesta', 'a\"b:c')")
        pag.reload()
        pag.click('.tabbar a[data-v="productos"]')
        pag.click('[data-f="sano"]')
        assert not errores
        assert pag.locator("#productos .cmp:not([hidden])").count() == 1
        # la cesta guardada es inválida: se cae a la cesta por defecto, solo una visible
        assert pag.locator(".resumen[data-cesta]:not([hidden])").count() == 1
        nav.close()


def test_lidl_plus_en_mas_opciones_va_multiplicado_por_envases(tmp_path):
    h = html(tmp_path)
    hummus = h[h.index('data-producto="2"'):]
    hummus = hummus[:hummus.index("</article>")]
    assert "Lidl Plus 2,58 €" in hummus  # 1,29 × 2 envases


def test_empate_de_precio_no_dice_mas_cero_euros(tmp_path):
    inf = informe_ejemplo()
    for o in inf.opciones:
        if o.producto_id == 2 and o.tienda == "condis":
            o.coste.importe = 5.80  # mismo precio que Dia, pero mejor valoración
    h = html(tmp_path, inf)
    hummus = h[h.index('data-producto="2"'):]
    hummus = hummus[:hummus.index("</article>")]
    assert "0,00 € más" not in hummus and "pts" not in hummus.split("</div>")[0]


def test_solo_informativa_nunca_para_alternativas(tmp_path):
    _, datos = _datos(html(tmp_path))
    ops = [o for p in datos["productos"] for o in p["opciones"]]
    assert all(not o["solo_informativa"] for o in ops if o["tipo"] != "normal")
    assert any(o["solo_informativa"] for o in ops if o["tienda"] == "lidl")


def test_json_lleva_lo_necesario_para_recalcular_costes(tmp_path):
    h = html(tmp_path)
    crudo = h[h.index('id="datos">') + len('id="datos">'):h.index("</script>", h.index('id="datos">'))]
    datos = json.loads(crudo)
    assert set(datos["tiendas_cesta"]["combinada"]) == {"dia", "condis"}
    for p in datos["productos"]:
        for o in p["opciones"]:
            assert {"precio", "al_peso", "contenido", "por_envase", "oferta",
                    "vida_util_semanas", "marca", "antiguo"} <= set(o)


def test_aviso_si_no_se_puede_leer_la_configuracion(tmp_path):
    h = html(tmp_path, dir_config=tmp_path / "no_existe")
    assert "No se pudo leer config/pesos_medios.csv" in h
    assert "No se pudo leer config/vida_util.csv" in h
    assert "No se pudo leer" not in html(tmp_path)


def test_escribir_salidas_pasa_dir_config(tmp_path):
    from comparador import proceso
    pagina, _ = proceso.escribir_salidas(informe_ejemplo(), tmp_path / "s",
                                         dir_config=tmp_path / "no_existe")
    assert "No se pudo leer config/vida_util.csv" in pagina.read_text(encoding="utf-8")


def test_unidad_base_se_calcula_del_precio_y_el_contenido():
    from comparador.modelo import Articulo, Cantidad
    from comparador.web.generar import unidad_base

    def art(precio, contenido, base, al_peso=False):
        return Articulo("t", "1", "x", None, "x", contenido, al_peso, precio, base, False,
                        None, None, True, "http://x", None, None, "2026-12-01")
    assert unidad_base(art(3.69, Cantidad(12, "ud"), 3.69)) == "0,31 €/ud"
    assert unidad_base(art(1.87, Cantidad(4, "ud"), 7.48)) == "0,47 €/ud"
    assert unidad_base(art(1.5, Cantidad(500, "g"), 9.9)) == "3,00 €/kg"
    assert unidad_base(art(2.89, None, 2.89, al_peso=True)) == "2,89 €/kg"
    assert unidad_base(art(2.0, None, None)) == ""


# --- alertas de precio ---

def _informe_con_alertas(oferta=False):
    from comparador.alertas import Alerta
    inf = informe_ejemplo()
    inf.alertas = {
        ("dia", "Hummus clásico"): [Alerta("dia", "Hummus clásico", "bajada", 2.90, 3.30,
                                           -12.12, oferta)],
        ("condis", "Hummus Condis"): [Alerta("condis", "Hummus Condis", "subida", 3.78, 3.0,
                                             26.0, False)],
    }
    return inf


def test_chip_bajo_de_precio_con_porcentaje_y_precio_anterior(tmp_path):
    h = html(tmp_path, _informe_con_alertas())
    assert "Bajó de precio" in h
    assert "−12 %" in h and "3,30 €" in h
    assert "en oferta" not in h.split("Bajó de precio", 1)[1][:200]


def test_chip_bajada_en_oferta(tmp_path):
    h = html(tmp_path, _informe_con_alertas(oferta=True))
    assert "en oferta" in h.split("Bajó de precio", 1)[1][:250]


def test_filtro_bajadas_con_conteo_real_y_cabecera(tmp_path):
    h = html(tmp_path, _informe_con_alertas())
    assert re.search(r'data-f="bajada"[^>]*>[^<]*<i>1</i>', h)
    tarjetas = re.findall(r'<article class="cmp" data-tags="([^"]*)"', h)
    assert sum("bajada" in t.split() for t in tarjetas) == 1
    assert "1 bajada esta semana" in h


def test_subida_solo_como_informacion(tmp_path):
    h = html(tmp_path, _informe_con_alertas())
    assert "Subió" in h and "26 %" in h
    assert "Subió" not in h.split('data-f="bajada"')[1].split("</div>")[0]


def test_sin_alertas_no_hay_chip_ni_cabecera(tmp_path):
    h = html(tmp_path)
    assert "Bajó de precio" not in h and "esta semana" not in h
    assert re.search(r'data-f="bajada"[^>]*>[^<]*<i>0</i>', h)


def test_cabecera_plural(tmp_path):
    from comparador.alertas import Alerta
    inf = _informe_con_alertas()
    inf.alertas[("dia", "Arroz integral")] = [
        Alerta("dia", "Arroz integral", "bajada", 1.89, 2.5, -24.4, False)]
    h = html(tmp_path, inf)
    assert "2 bajadas esta semana" in h
    assert "Tus habituales: Hummus −12 % (Dia), Arroz integral −24 % (Dia)" in h


def test_bajada_de_lidl_solo_ofertas_no_se_muestra(tmp_path):
    from comparador.alertas import Alerta
    inf = informe_ejemplo()
    inf.alertas = {("lidl", "Hummus Lidl"): [
        Alerta("lidl", "Hummus Lidl", "bajada", 2.98, 4.0, -25.5, False)]}
    h = html(tmp_path, inf)
    assert "Bajó de precio" not in h and "esta semana" not in h


def test_bajada_de_producto_en_casa_no_se_muestra(tmp_path):
    from dataclasses import replace
    inf = _informe_con_alertas()
    inf.productos[1] = replace(inf.productos[1], en_casa=True)
    h = html(tmp_path, inf)
    assert "Bajó de precio" not in h and "esta semana" not in h


# --- tiendas «con coche» ---

def _informe_con_mercadona():
    from comparador.cestas import construir_cestas
    from tests._informe_ejemplo import opcion
    inf = informe_ejemplo()
    inf.opciones.append(opcion(1, "mercadona", "Arroz Hacendado", 0.99, 9, "verde", ["Solo arroz."]))
    inf.tiendas = [*inf.tiendas, "mercadona"]
    inf.cestas = construir_cestas(inf.productos, inf.opciones, tiendas_con_coche={"mercadona"})
    return inf


def test_cesta_de_mercadona_con_coche_y_combinada_sin_ella(tmp_path):
    h = html(tmp_path, _informe_con_mercadona())
    assert "Solo Mercadona (con coche)" in h
    assert 'data-cesta="mercadona:barata"' in h
    datos = json.loads(re.search(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',
                                 h, re.S).group(1))
    assert "mercadona" not in datos["tiendas_cesta"]["combinada"]
    assert datos["tiendas_cesta"]["mercadona"] == ["mercadona"]


def test_tarjeta_con_chip_con_coche(tmp_path):
    h = html(tmp_path, _informe_con_mercadona())
    assert "<b>Mercadona (con coche)</b> &middot; Arroz Hacendado" in h


def test_sin_con_coche_no_hay_chip(tmp_path):
    assert "con coche" not in html(tmp_path)


# --- con coche: titulares, rival de Lidl y líneas aparte ---

def _con_mercadona(extra):
    """Informe de ejemplo con las opciones de Mercadona de `extra` (lista de `opcion`)."""
    from comparador.cestas import construir_cestas
    inf = informe_ejemplo()
    inf.opciones.extend(extra)
    inf.tiendas = [*inf.tiendas, "mercadona"]
    inf.cestas = construir_cestas(inf.productos, inf.opciones, tiendas_con_coche={"mercadona"})
    return inf


def test_titular_con_coche_si_solo_hay_opciones_de_mercadona(tmp_path):
    from tests._informe_ejemplo import opcion
    inf = _con_mercadona([opcion(4, "mercadona", "Rabanitos Mercadona", 0.9, 9, "verde", ["Ok."])])
    h = html(tmp_path, inf)
    assert "Única opción: Mercadona (con coche)" in h


def test_con_coche_no_es_titular_si_gana_a_las_cercanas_y_va_en_linea_aparte(tmp_path):
    from tests._informe_ejemplo import opcion
    inf = _con_mercadona([opcion(1, "mercadona", "Arroz Hacendado", 0.99, 10, "verde", ["Ok."])])
    h = html(tmp_path, inf)
    assert "Más barato en Mercadona" not in h and "Más sano en Mercadona" not in h
    assert re.search(r"Con coche: Mercadona 0,99 € \(−0,11 €\)", h)
    assert "Arroz Hacendado" in h  # sigue visible entre las opciones


def test_sin_opcion_cercana_mejor_la_linea_con_coche_no_sale(tmp_path):
    from tests._informe_ejemplo import opcion
    inf = _con_mercadona([opcion(1, "mercadona", "Arroz Hacendado", 5.0, 10, "verde", ["Ok."])])
    assert "Con coche:" not in html(tmp_path, inf)


def test_unica_opcion_cercana_nombra_las_tiendas_cercanas(tmp_path):
    from tests._informe_ejemplo import opcion
    inf = _con_mercadona([opcion(2, "mercadona", "Hummus Hacendado", 1.0, 9, "verde", ["Ok."])])
    assert "Con coche: Mercadona" in html(tmp_path, inf)


def test_rival_de_lidl_no_es_una_tienda_con_coche():
    from comparador.cestas import construir_cestas
    from comparador.web.generar import _lidl
    from tests._informe_ejemplo import opcion
    inf = informe_ejemplo()
    inf.opciones = [opcion(1, "dia", "Arroz", 2.0, 5, "ambar", []),
                    opcion(1, "lidl", "Arroz Lidl", 1.5, 5, "ambar", []),
                    opcion(1, "mercadona", "Arroz M", 0.5, 5, "ambar", [])]
    inf.cestas = construir_cestas(inf.productos, inf.opciones, tiendas_solo_ofertas={"lidl"},
                                  tiendas_con_coche={"mercadona"})
    filas = _lidl(inf, {1: "Arroz integral"})
    assert filas[0]["mejor"].tienda == "dia" and filas[0]["dif"] == -0.5


def test_nota_de_fruta_suelta_solo_con_mercadona(tmp_path):
    from tests._informe_ejemplo import opcion
    inf = _con_mercadona([opcion(1, "mercadona", "Arroz Hacendado", 0.99, 10, "verde", ["Ok."])])
    assert "pieza o bandeja aproximada" in html(tmp_path, inf)
    assert "pieza o bandeja aproximada" not in html(tmp_path)


# --- Total frente a semanas anteriores ---------------------------------------------------

def _resumen(h, key):
    ini = h.index(f'<div class="resumen" data-cesta="{key}"')
    return h[ini:h.index("</div>\n", h.index('class="det"', ini))]


def _ids(cesta, extra=()):
    return ",".join(str(i) for i in sorted({o.producto_id for o in cesta.lineas} | set(extra)))


def _con_historial(distinto=False):
    inf = informe_ejemplo()
    cesta = inf.cestas.combinada["saludable"]
    ids = _ids(cesta, extra=(99, 98) if distinto else ())
    inf.historial_cestas = {"combinada:saludable": [
        ("2026-11-24", round(cesta.total - 3.2, 2), ids, True),
        ("2026-11-17", round(cesta.total + 1.0, 2), _ids(cesta), True)]}
    return inf


def test_resumen_muestra_la_diferencia_y_la_minigrafica(tmp_path):
    h = html(tmp_path, _con_historial())
    r = _resumen(h, "combinada:saludable")
    assert "+3,20 € que la semana pasada" in r
    assert '<svg class="spark"' in r and "<polyline" in r
    assert "productos distintos" not in r
    assert "que la semana" not in _resumen(h, "dia:barata")  # sin historial en esa cesta


def test_resumen_avisa_si_cambio_el_conjunto_de_productos(tmp_path):
    h = html(tmp_path, _con_historial(distinto=True))
    assert "(con 2 productos distintos)" in _resumen(h, "combinada:saludable")


def test_sin_historial_la_pagina_no_menciona_semanas_anteriores(tmp_path):
    h = html(tmp_path)
    assert "que la semana" not in h and "que hace" not in h and 'class="spark"' not in h


def test_baja_usa_el_signo_menos(tmp_path):
    inf = informe_ejemplo()
    cesta = inf.cestas.combinada["barata"]
    inf.historial_cestas = {"combinada:barata": [("2026-11-24", round(cesta.total + 1.1, 2),
                                                  _ids(cesta), True)]}
    assert "−1,10 € que la semana pasada" in _resumen(html(tmp_path, inf), "combinada:barata")


# --- Despensa: «ya tengo en casa» ---------------------------------------------------------

def _con_en_casa():
    base = informe_ejemplo()
    productos = [replace(p, en_casa=(p.id == 2)) for p in base.productos]  # Hummus
    return replace(base, productos=productos,
                   cestas=construir_cestas(productos, base.opciones, {"lidl"}))


def _lista(h):
    return h[h.index('id="lista"'):h.index('id="lidl"')]


def test_en_casa_sale_de_la_lista_y_aparece_en_su_bloque(tmp_path):
    h = html(tmp_path, _con_en_casa(), cesta_lista=("dia", "barata"))
    lista = _lista(h)
    activo = lista[lista.index('data-cesta="dia:barata"'):]
    activo = activo[:activo.index("</ul>\n    </div>\n    </div>")]
    assert 'data-producto="2"' not in activo  # no es una línea de la compra
    bloque = lista[lista.index('data-encasa'):]
    assert "Ya tienes en casa" in lista and "Hummus" in bloque
    assert 'data-accion="anadir"' in bloque


def test_en_casa_sigue_en_productos_y_en_los_datos_de_edicion(tmp_path):
    h = html(tmp_path, _con_en_casa(), cesta_lista=("dia", "barata"))
    productos = h[h.index('id="productos"'):h.index('id="lista"')]
    assert 'data-producto="2"' in productos and "Hummus clásico" in productos
    datos = json.loads(re.search(r'id="datos">(.*?)</script>', h, re.S).group(1))
    assert next(p for p in datos["productos"] if p["id"] == 2)["en_casa"] is True
    base = [b for b in datos["cestas"]["dia:barata"] if b["producto"] == 2]
    assert len(base) == 1 and base[0]["en_casa"] is True and base[0]["opcion"]
    assert not any(b.get("en_casa") for b in datos["cestas"]["dia:barata"] if b["producto"] != 2)


def test_sin_en_casa_el_bloque_va_oculto(tmp_path):
    lista = _lista(html(tmp_path))
    assert "data-encasa" in lista and "Ya tienes en casa" in lista
    assert 'data-encasa hidden' in lista


def test_si_hoy_no_es_fiable_la_pagina_no_da_cifra_ni_minigrafica(tmp_path):
    inf = _con_historial()
    inf.cestas_fiables = {"combinada:saludable": False}
    r = _resumen(html(tmp_path, inf), "combinada:saludable")
    assert "(comparación no disponible: hoy faltan tiendas)" in r
    assert "+3,20" not in r and "<svg" not in r


def test_el_bloque_en_casa_solo_lista_lo_que_se_puede_volver_a_anadir_en_esa_cesta(tmp_path):
    inf = _con_en_casa()
    # Hummus (id 2) solo tiene opción en Dia y Condis; se le quita la de Condis
    inf.opciones = [o for o in inf.opciones if not (o.producto_id == 2 and o.tienda == "condis")]
    h = html(tmp_path, inf)
    dia = h[h.index('<div data-cesta="dia:barata"'):]
    condis = h[h.index('<div data-cesta="condis:barata"'):]
    assert 'data-casa-producto="2"' in dia[:dia.index("</section>")].split('<div data-cesta="condis')[0]
    assert 'data-casa-producto="2"' not in condis.split('<div data-cesta="combinada')[0]
