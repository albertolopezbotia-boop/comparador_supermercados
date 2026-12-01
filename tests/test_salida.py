import csv

from comparador.salida import escribir_csv
from tests._informe_ejemplo import informe_ejemplo

COLUMNAS = ["producto", "tienda", "opción", "artículo", "marca", "formato", "envases",
            "coste_semana", "precio_unidad_base", "sobra", "en_oferta", "valoración",
            "motivos", "revisar", "fecha", "url"]


def leer(ruta):
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return list(csv.reader(f, delimiter=";"))


def test_columnas_bom_y_separador(tmp_path):
    ruta = escribir_csv(informe_ejemplo(), tmp_path / "r.csv")
    assert ruta.read_bytes().startswith(b"\xef\xbb\xbf")
    assert leer(ruta)[0] == COLUMNAS


def test_una_fila_por_opcion_con_decimales_con_coma(tmp_path):
    filas = leer(escribir_csv(informe_ejemplo(), tmp_path / "r.csv"))[1:]
    assert len(filas) == 7
    hummus = next(f for f in filas if f[3] == "Hummus clásico")
    d = dict(zip(COLUMNAS, hummus))
    assert d["producto"] == "Hummus" and d["tienda"] == "dia" and d["opción"] == "normal"
    assert d["coste_semana"] == "5,80" and d["envases"] == "2"
    assert d["en_oferta"] == "sí" and d["revisar"] == "sí"
    assert d["valoración"] == "3" and "conservante" in d["motivos"]
