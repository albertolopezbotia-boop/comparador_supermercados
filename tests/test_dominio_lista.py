"""Pruebas del DOMINIO de la lista: filas y pesos como datos, sin lista.csv ni config/ ni rutas del repo.

Se ejecutan en la instalación limpia. Las pruebas con `config/pesos_medios.csv` y
`lista.ejemplo.csv` reales están en `test_lista.py` (marker `prototipo`).
"""

import ast
import inspect

import pytest

from smart_shopping.domain import lista as dominio
from smart_shopping.domain.lista import (
    interpretar_cantidad, marcar_en_casa, pesos_desde_filas, productos_desde_filas)
from smart_shopping.domain.modelo import Cantidad

PESOS = pesos_desde_filas([
    {"producto": "Cebolla", "gramos": "180"}, {"producto": "Lombarda", "gramos": "1000"},
    {"producto": "loncha de jamón", "gramos": "15"}, {"producto": "Nueces", "gramos": "5"},
])
FILAS = [
    {"producto": "Cebolla", "cantidad": "4", "unidad": "ud", "seccion": "Verdura y fruta", "en_casa": "si"},
    {"producto": "Lombarda", "cantidad": "¼", "unidad": "pieza", "seccion": "Verdura y fruta"},
    {"producto": "Jamón serrano", "cantidad": "8", "unidad": "loncha", "seccion": "Charcutería"},
    {"producto": "Huevos", "cantidad": "12", "unidad": "ud", "seccion": "Lácteos"},
    {"producto": "Café", "cantidad": "", "unidad": "", "seccion": "Básicos", "comprar": "no"},
    {"producto": "Parmesano", "cantidad": "100", "unidad": "g", "seccion": "Lácteos",
     "alternativa_tm7": "parmesano cuña", "notas": "rallado"},
]


def test_pesos_desde_filas_claves_en_minusculas():
    assert PESOS["cebolla"] == 180.0 and PESOS["loncha de jamón"] == 15.0


@pytest.mark.parametrize("cantidad, unidad, producto, esperado", [
    ("1,5", "kg", "tomate", Cantidad(1500, "g")),
    ("6-7", "ud", "cebolla", Cantidad(1260, "g")),
    ("½", "pieza", "lombarda", Cantidad(500, "g")),
    ("~770", "g", "zanahoria", Cantidad(770, "g")),
    ("22", "ud", "huevos", Cantidad(22, "ud")),
    ("2", "bote", "garbanzos", Cantidad(2, "ud")),
    ("3", "sobre", "x", Cantidad(3, "ud")),
    ("6", "loncha", "jamón serrano", Cantidad(90, "g")),
    ("1", "cucharada", "levadura", Cantidad(15, "g")),
    ("1", "l", "leche", Cantidad(1000, "ml")),
    ("", "", "algo", Cantidad(0, "ud")),
])
def test_interpretar_cantidad(cantidad, unidad, producto, esperado):
    assert interpretar_cantidad(cantidad, unidad, producto, PESOS) == esperado


def test_unidad_desconocida():
    with pytest.raises(ValueError, match="Unidad desconocida"):
        interpretar_cantidad("1", "caja", "x", PESOS)


def test_peso_por_prefijo_de_palabras_completas():
    assert interpretar_cantidad("2", "ud", "cebolla blanca", PESOS) == Cantidad(360, "g")
    assert interpretar_cantidad("2", "ud", "cebollino", PESOS) == Cantidad(2, "ud")


def test_productos_desde_filas():
    por_nombre = {p.producto: p for p in productos_desde_filas(FILAS, PESOS)}
    assert [p.id for p in productos_desde_filas(FILAS, PESOS)] == [1, 2, 3, 4, 5, 6]
    assert por_nombre["Cebolla"].cantidad == Cantidad(720, "g") and por_nombre["Cebolla"].en_casa
    assert por_nombre["Lombarda"].cantidad == Cantidad(250, "g") and not por_nombre["Lombarda"].en_casa
    assert por_nombre["Jamón serrano"].cantidad == Cantidad(120, "g")
    assert por_nombre["Huevos"].cantidad == Cantidad(12, "ud")
    assert por_nombre["Café"].comprar is False and por_nombre["Parmesano"].comprar is True
    assert por_nombre["Parmesano"].alternativa_tm7 == "parmesano cuña"
    assert por_nombre["Parmesano"].notas == "rallado" and por_nombre["Parmesano"].unidad_lista == "g"


def test_valor_raro_de_en_casa_avisa_y_cuenta_como_no():
    avisos: list[str] = []
    ps = productos_desde_filas([{"producto": "Pan", "cantidad": "1", "unidad": "ud", "en_casa": "quizá"}],
                               PESOS, avisos)
    assert ps[0].en_casa is False and len(avisos) == 1 and "Pan" in avisos[0]


def test_marcar_en_casa_ignora_mayusculas_tildes_y_espacios():
    productos = productos_desde_filas(FILAS, PESOS)
    nuevos, desconocidos = marcar_en_casa(productos, ["  jamón   SERRANO ", "Jamon serrano", "Nada"])
    assert {p.producto for p in nuevos if p.en_casa} == {"Cebolla", "Jamón serrano"}
    assert desconocidos == ["Nada"]
    assert not any(p.en_casa for p in productos if p.producto == "Jamón serrano")  # no muta


def test_el_modulo_de_dominio_no_lee_ficheros_ni_config():
    arbol = ast.parse(inspect.getsource(dominio))
    prohibidos = {"pathlib", "os", "yaml", "csv", "sqlite3", "comparador"}
    importados = {a.name.split(".")[0] for n in ast.walk(arbol) if isinstance(n, ast.Import) for a in n.names}
    importados |= {n.module.split(".")[0] for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom) and n.module}
    assert not importados & prohibidos
    assert "open" not in {n.func.id for n in ast.walk(arbol)
                          if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
