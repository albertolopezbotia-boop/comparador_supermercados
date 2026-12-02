import csv

from comparador.salida import escribir_csv
from tests._informe_ejemplo import informe_ejemplo

COLUMNAS = ["producto", "tienda", "opción", "artículo", "marca", "formato", "envases",
            "coste_semana", "precio_unidad_base", "sobra", "en_oferta", "valoración",
            "motivos", "revisar", "fecha", "url", "precio_anterior", "variacion_pct", "cupon",
            "descuento_cupon"]


def leer(ruta):
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f, delimiter=";"))


def test_columnas_bom_y_separador(tmp_path):
    ruta = escribir_csv(informe_ejemplo(), tmp_path / "r.csv")
    assert ruta.read_bytes().startswith(b"\xef\xbb\xbf")
    assert leer(ruta)[0] == COLUMNAS


def test_columnas_del_cupon_manual(tmp_path):
    from dataclasses import replace
    inf = informe_ejemplo()
    o = next(o for o in inf.opciones if o.tienda == "condis" and o.producto_id == 1)
    o.coste = replace(o.coste, cupon="Condis: 20 % en Arroz (con tarjeta de socio)",
                      descuento_cupon=0.32)
    filas = leer(escribir_csv(inf, tmp_path / "r.csv"))[1:]
    d = dict(zip(COLUMNAS, next(f for f in filas if f[3] == "Arroz Condis")))
    assert d["cupon"] == "Condis: 20 % en Arroz (con tarjeta de socio)"
    assert d["descuento_cupon"] == "0,32"
    sin = dict(zip(COLUMNAS, next(f for f in filas if f[3] == "Hummus clásico")))
    assert sin["cupon"] == "" and sin["descuento_cupon"] == ""


def test_una_fila_por_opcion_con_decimales_con_coma(tmp_path):
    filas = leer(escribir_csv(informe_ejemplo(), tmp_path / "r.csv"))[1:]
    assert len(filas) == 7
    hummus = next(f for f in filas if f[3] == "Hummus clásico")
    d = dict(zip(COLUMNAS, hummus))
    assert d["producto"] == "Hummus" and d["tienda"] == "dia" and d["opción"] == "normal"
    assert d["coste_semana"] == "5,80" and d["envases"] == "2"
    assert d["en_oferta"] == "sí" and d["revisar"] == "sí"
    assert d["valoración"] == "3" and "conservante" in d["motivos"]


def test_url_no_http_se_deja_vacia_y_formulas_se_neutralizan(tmp_path):
    inf = informe_ejemplo()
    a = inf.opciones[0].articulo
    inf.opciones[0].articulo = a.__class__(
        **{**a.__dict__, "url": "javascript:alert(1)", "nombre": "=CMD()", "marca": "@x"})
    filas = leer(escribir_csv(inf, tmp_path / "r.csv"))[1:]
    d = dict(zip(COLUMNAS, filas[0]))
    assert d["url"] == "" and d["artículo"] == "'=CMD()" and d["marca"] == "'@x"
    assert d["coste_semana"] == "1,89"


def test_csv_precio_unidad_base_calculado_con_el_helper(tmp_path):
    inf = informe_ejemplo()
    a = inf.opciones[0].articulo
    inf.opciones[0].articulo = a.__class__(
        **{**a.__dict__, "precio": 3.69, "precio_unidad_base": 3.69,
           "contenido": a.contenido.__class__(12, "ud")})
    d = dict(zip(COLUMNAS, leer(escribir_csv(inf, tmp_path / "r.csv"))[1]))
    assert d["precio_unidad_base"] == "0,31"


def test_columnas_de_alerta_con_coma_y_vacias_si_no_hay(tmp_path):
    from comparador.alertas import Alerta
    inf = informe_ejemplo()
    inf.alertas = {("dia", "Hummus clásico"): [
        Alerta("dia", "Hummus clásico", "subida", 2.9, 2.0, 45.0, False),
        Alerta("dia", "Hummus clásico", "bajada", 2.9, 3.3, -12.12, True)]}
    filas = leer(escribir_csv(inf, tmp_path / "r.csv"))
    assert filas[0][-4:-2] == ["precio_anterior", "variacion_pct"]
    por_art = {f[3]: dict(zip(filas[0], f)) for f in filas[1:]}
    assert por_art["Hummus clásico"]["precio_anterior"] == "3,30"
    assert por_art["Hummus clásico"]["variacion_pct"] == "-12,12"
    assert por_art["Hummus Condis"]["precio_anterior"] == ""
    assert por_art["Hummus Condis"]["variacion_pct"] == ""
