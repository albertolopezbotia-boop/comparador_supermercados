from datetime import date
from pathlib import Path

import pytest

from comparador.cupones import (
    CABECERA, Cupon, cargar_cupones, casa_con, crear_si_falta, motivo_no_vigente,
)


def escribir(tmp_path, *filas, cabecera=CABECERA):
    ruta = tmp_path / "cupones.csv"
    ruta.write_text("\n".join([cabecera, *filas]) + "\n", encoding="utf-8")
    return ruta


def test_fichero_inexistente_no_da_cupones_ni_avisos(tmp_path):
    assert cargar_cupones(tmp_path / "no_existe.csv") == ([], [])


def test_crear_si_falta_escribe_cabecera_y_ejemplos_comentados(tmp_path):
    ruta = tmp_path / "cupones.csv"
    assert crear_si_falta(ruta) is True
    texto = ruta.read_text(encoding="utf-8")
    assert texto.splitlines()[0] == CABECERA
    ejemplos = [x for x in texto.splitlines() if x.startswith("#")]
    assert len(ejemplos) >= 2
    assert cargar_cupones(ruta) == ([], [])  # los ejemplos están comentados
    ruta.write_text("lo mío", encoding="utf-8")
    assert crear_si_falta(ruta) is False  # no pisa lo que hay
    assert ruta.read_text(encoding="utf-8") == "lo mío"


def test_crear_si_falta_copia_el_ejemplo_del_repositorio(tmp_path):
    from comparador.cupones import EJEMPLO
    assert EJEMPLO.name == "cupones.ejemplo.csv" and EJEMPLO.exists()
    ruta = tmp_path / "cupones.csv"
    crear_si_falta(ruta)
    assert ruta.read_text(encoding="utf-8") == EJEMPLO.read_text(encoding="utf-8")
    assert cargar_cupones(EJEMPLO) == ([], [])


def test_porcentaje_completo(tmp_path):
    ruta = escribir(tmp_path, "lidl,Tomate,,porcentaje,20 %,,01/12/2026,31/12/2026,si,Lidl Plus")
    cupones, avisos = cargar_cupones(ruta)
    assert avisos == []
    c = cupones[0]
    assert (c.tienda, c.producto, c.tipo, c.valor, c.socio, c.notas) == (
        "lidl", "Tomate", "porcentaje", 20.0, True, "Lidl Plus")
    assert (c.desde, c.hasta, c.minimo, c.linea) == (date(2026, 12, 1), date(2026, 12, 31), None, 2)


def test_euros_con_coma_y_minimo_y_cabecera_con_punto_y_coma(tmp_path):
    ruta = escribir(tmp_path, "condis;Huevos;;euros_unidad;1,5;2;;;no;",
                    cabecera=CABECERA.replace(",", ";"))
    c = cargar_cupones(ruta)[0][0]
    assert (c.valor, c.minimo, c.socio) == (1.5, 2.0, False)


def test_nxm_y_segunda(tmp_path):
    ruta = escribir(tmp_path, "dia,Yogur,,nxm,3x2,,,,no,", "dia,Pan,,segunda_pct,50,,,,no,")
    a, b = cargar_cupones(ruta)[0]
    assert (a.unidades, a.pago) == (3, 2.0)
    assert (b.unidades, b.pago) == (2, 1.5)  # la segunda al 50 %: se pagan 1,5 de 2


def test_importe_fijo_sin_producto(tmp_path):
    c = cargar_cupones(escribir(tmp_path, "dia,,,importe_fijo,3,30,,,no,vale"))[0][0]
    assert (c.producto, c.valor, c.minimo) == ("", 3.0, 30.0)


@pytest.mark.parametrize("fila,trozo", [
    ("zara,Tomate,,porcentaje,20,,,,no,", "tienda"),
    ("lidl,Tomate,,rebaja,20,,,,no,", "tipo"),
    ("lidl,Tomate,,porcentaje,mucho,,,,no,", "valor"),
    ("lidl,Tomate,,porcentaje,150,,,,no,", "valor"),
    ("lidl,Tomate,,nxm,2por1,,,,no,", "valor"),
    ("lidl,Tomate,,nxm,2x3,,,,no,", "valor"),
    ("lidl,,,porcentaje,20,,,,no,", "producto"),
    ("lidl,Tomate,,importe_fijo,3,,,,no,", "importe_fijo"),
    ("lidl,Tomate,,porcentaje,20,x,,,no,", "minimo"),
    ("lidl,Tomate,,porcentaje,20,,2026-12-01,,no,", "desde"),
    ("lidl,Tomate,,porcentaje,20,,,31/02/2026,no,", "hasta"),
    ("lidl,Tomate,,porcentaje,20,,05/12/2026,01/12/2026,no,", "hasta"),
    ("lidl,Tomate,,porcentaje,20,,,,quizá,", "socio"),
])
def test_fila_mala_avisa_con_su_linea_y_no_rompe(tmp_path, fila, trozo):
    ruta = escribir(tmp_path, "lidl,Pan,,porcentaje,10,,,,no,", fila)
    cupones, avisos = cargar_cupones(ruta)
    assert [c.producto for c in cupones] == ["Pan"]  # la buena sigue
    assert len(avisos) == 1
    assert "línea 3" in avisos[0] and trozo in avisos[0] and "cupones.csv" in avisos[0]


def test_comentarios_y_lineas_vacias_cuentan_para_la_numeracion(tmp_path):
    ruta = escribir(tmp_path, "# nota", "", "zara,Tomate,,porcentaje,20,,,,no,")
    assert "línea 4" in cargar_cupones(ruta)[1][0]


def test_cabecera_sin_columnas_obligatorias(tmp_path):
    ruta = escribir(tmp_path, "lidl,x", cabecera="tienda,producto")
    cupones, avisos = cargar_cupones(ruta)
    assert cupones == [] and len(avisos) == 1 and "cabecera" in avisos[0]


def test_fichero_ilegible_no_rompe(tmp_path):
    ruta = tmp_path / "cupones.csv"
    ruta.write_bytes(b"\xff\xfe\x00\x00 no es utf8 \x81")
    cupones, avisos = cargar_cupones(ruta)
    assert cupones == [] and len(avisos) == 1


def test_vigencia_inclusiva_y_motivos():
    c = Cupon(2, "lidl", "Tomate", "", "porcentaje", 20.0, desde=date(2026, 12, 1),
              hasta=date(2026, 12, 10))
    assert motivo_no_vigente(c, date(2026, 12, 1)) is None
    assert motivo_no_vigente(c, date(2026, 12, 10)) is None
    assert "caducó el 10/12/2026" in motivo_no_vigente(c, date(2026, 12, 11))
    assert "desde el 01/12/2026" in motivo_no_vigente(c, date(2026, 11, 30))
    assert motivo_no_vigente(Cupon(2, "lidl", "T", "", "porcentaje", 5.0), date(2030, 1, 1)) is None


def test_casa_con_producto_normalizado_y_texto_de_articulo():
    c = Cupon(2, "lidl", "Tomate", "pilar", "porcentaje", 20.0)
    assert casa_con(c, "lidl", "tomate", "Tomate pera Pilar", None)
    assert casa_con(c, "lidl", "Tomaté", "Tomate pera Pilar", None)
    assert casa_con(c, "lidl", "Tomate", "Tomate pera", "Pilar")  # también en la marca
    assert not casa_con(c, "dia", "Tomate", "Tomate pera Pilar", None)  # otra tienda
    assert not casa_con(c, "lidl", "Tomate cherry", "Tomate pera Pilar", None)  # otro producto
    assert not casa_con(c, "lidl", "Tomate", "Tomate pera Rama", None)  # otro artículo
    libre = Cupon(3, "lidl", "Tomate", "", "porcentaje", 20.0)
    assert casa_con(libre, "lidl", "Tomate", "Lo que sea", None)


def test_descripcion_legible_y_socio():
    c = Cupon(2, "lidl", "Tomate", "", "porcentaje", 20.0, socio=True, notas="Lidl Plus")
    assert c.descripcion == "Lidl: 20 % en Tomate (con tarjeta de socio, Lidl Plus)"
    assert Cupon(2, "condis", "Huevos", "", "euros_unidad", 1.0, minimo=2).descripcion == (
        "Condis: 1,00 € menos por unidad en Huevos (mínimo 2 unidades)")
    assert Cupon(2, "dia", "Yogur", "", "nxm", 3.0, unidades=3, pago=2.0).descripcion == (
        "Dia: 3x2 en Yogur")
    assert Cupon(2, "dia", "Pan", "", "segunda_pct", 50.0, unidades=2, pago=1.5).descripcion == (
        "Dia: 50 % en la segunda unidad de Pan")
    assert Cupon(2, "dia", "", "", "importe_fijo", 3.0, minimo=30).descripcion == (
        "Dia: vale de 3,00 € en la cesta (al gastar 30,00 €)")


def test_los_tres_ejemplos_del_readme_son_validos(tmp_path):
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
    bloque = readme.split("### Cupones y descuentos a mano", 1)[1].split("```", 2)[1]
    ruta = tmp_path / "cupones.csv"
    ruta.write_text(bloque.strip() + "\n", encoding="utf-8")
    cupones, avisos = cargar_cupones(ruta)
    assert avisos == [] and [c.tipo for c in cupones] == ["porcentaje", "euros_unidad", "importe_fijo"]
