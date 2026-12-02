import json
import re
from dataclasses import replace

from comparador.cestas import construir_cestas
from comparador.cupones import Cupon, EstadoCupon
from comparador.web.generar import euros, generar_pagina
from comparador.web.movil import generar_lista_movil
from tests._informe_ejemplo import informe_ejemplo

PORC = Cupon(2, "dia", "Hummus", "", "porcentaje", 20.0, socio=True)
VALE = Cupon(3, "dia", "", "", "importe_fijo", 1.0, minimo=5.0)


def pagina(tmp_path, informe):
    return generar_pagina(informe, tmp_path / "p.html").read_text(encoding="utf-8")


def seccion(h, id_):
    return h.split(f'id="{id_}"', 1)[1].split("</section>", 1)[0]


def con_cupon_en(informe, tienda, producto):
    o = next(o for o in informe.opciones if o.tienda == tienda and o.producto_id == producto)
    o.coste = replace(o.coste, cupon=PORC.descripcion, descuento_cupon=0.5,
                      aviso=f"cupón manual: {PORC.descripcion}: ahorras 0,50 €")
    o.cupon = PORC
    return o


def test_sin_cupones_no_hay_bloque_ni_chips(tmp_path):
    h = pagina(tmp_path, informe_ejemplo())
    assert "Cupones manuales" not in h and ">manual<" not in h


def test_bloque_con_aplicados_y_no_aplicados_y_su_motivo(tmp_path):
    inf = informe_ejemplo()
    inf.cupones = [
        EstadoCupon(PORC, aplicado=True, articulos=["Hummus clásico (−0,50 €)"]),
        EstadoCupon(Cupon(4, "condis", "Leche", "", "nxm", 2.0, 2, 1.0), motivo="caducó el 01/11/2026"),
        EstadoCupon(Cupon(5, "lidl", "", "", "importe_fijo", 5.0), info=True,
                    motivo="Lidl no tiene cesta: se muestra solo como información")]
    h = pagina(tmp_path, inf)
    bloque = seccion(h, "cestas").split("Cupones manuales", 1)[1].split("<h2", 1)[0]
    assert "Dia: 20 % en Hummus (con tarjeta de socio)" in bloque
    assert "Hummus clásico (−0,50 €)" in bloque and "Aplicado" in bloque
    assert "Condis: 2x1 en Leche" in bloque and "No aplicado: caducó el 01/11/2026" in bloque
    assert "Lidl no tiene cesta" in bloque


def test_chip_manual_en_la_opcion_y_en_la_linea_de_la_lista(tmp_path):
    inf = informe_ejemplo()
    con_cupon_en(inf, "dia", 2)
    inf = replace(inf, cestas=construir_cestas(inf.productos, inf.opciones, {"lidl"}))
    h = pagina(tmp_path, inf)
    assert '<span class="etq of">manual</span>' in seccion(h, "productos")
    assert "cupón manual: Dia: 20 % en Hummus (con tarjeta de socio)" in seccion(h, "productos")
    assert "cupón manual" in seccion(h, "lista")


def test_vale_de_cesta_en_el_total_de_la_tienda_y_la_lista(tmp_path):
    inf = informe_ejemplo()
    inf = replace(inf, cestas=construir_cestas(inf.productos, inf.opciones, {"lidl"}, vales=[VALE]))
    cesta = inf.cestas.por_tienda["dia"]["barata"]
    assert cesta.vales and cesta.total == round(sum(o.coste.importe for o in cesta.lineas) - 1.0, 2)
    h = pagina(tmp_path, inf)
    lista = seccion(h, "lista")
    assert "Vale" in lista and "−1,00 €" in lista
    tarjeta = lista.split('data-cesta="dia:barata"', 1)[1].split('data-tienda="dia"', 1)[1].split("</p>", 1)[0]
    assert euros(cesta.total) in tarjeta  # total de la tienda ya con el vale
    datos = json.loads(re.search(r'id="datos">(.*?)</script>', h, re.S).group(1))
    assert datos["vales"]["dia"] == [{"valor": 1.0, "minimo": 5.0, "texto": VALE.descripcion}]


def test_lidl_muestra_el_cupon_solo_como_informacion(tmp_path):
    inf = informe_ejemplo()
    con_cupon_en(inf, "lidl", 2)
    inf.cupones = [EstadoCupon(Cupon(5, "lidl", "", "", "importe_fijo", 5.0), info=True,
                               motivo="Lidl no tiene cesta: se muestra solo como información")]
    h = pagina(tmp_path, replace(inf, cestas=construir_cestas(inf.productos, inf.opciones, {"lidl"})))
    lidl = seccion(h, "lidl")
    assert "cupón manual" in lidl
    assert "vale de 5,00 € en la cesta" in lidl and "solo como información" in lidl


def test_json_de_la_opcion_lleva_el_cupon(tmp_path):
    inf = informe_ejemplo()
    o = con_cupon_en(inf, "dia", 2)
    h = pagina(tmp_path, inf)
    datos = json.loads(re.search(r'id="datos">(.*?)</script>', h, re.S).group(1))
    p = next(p for p in datos["productos"] if p["id"] == 2)
    j = next(x for x in p["opciones"] if x["tienda"] == "dia" and x["tipo"] == "normal")
    assert j["cupon"]["tipo"] == "porcentaje" and j["cupon"]["valor"] == 20.0
    assert j["cupon_aplicado"] is True
    otra = next(x for x in p["opciones"] if x["tienda"] == "condis")
    assert otra["cupon"] is None and otra["cupon_aplicado"] is False


def test_lista_movil_con_vale_cuadra_el_total(tmp_path):
    inf = informe_ejemplo()
    inf = replace(inf, cestas=construir_cestas(inf.productos, inf.opciones, {"lidl"}, vales=[VALE]))
    h = generar_lista_movil(inf, tmp_path / "m.html").read_text(encoding="utf-8")
    assert "Vale" in h and "−1,00 €" in h
