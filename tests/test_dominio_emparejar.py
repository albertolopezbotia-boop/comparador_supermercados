"""Pruebas del DOMINIO de emparejamiento: reglas embebidas como datos, sin config/ ni rutas del repo.

Se ejecutan en la instalación limpia (venv aislado). Las pruebas que validan el `sinonimos.yaml`
real están en `test_emparejar.py` (marker `prototipo`).
"""

import ast
import inspect

import pytest

from smart_shopping.domain import emparejar as dominio
from smart_shopping.domain.emparejar import (
    candidatos, categoria_excluida, construir_reglas, normalizar, puntuar, sinonimos_de_busqueda)
from smart_shopping.domain.modelo import Articulo, Cantidad, ProductoLista

DATOS = {
    "sinonimos": {"parmesano": ["grana padano"], "cuscus": ["cous cous"], "brocoli": ["brecol"]},
    "excluyentes": ["salsa", "pizza", "zumo", "secos", "frito"],
    "tipos_producto": ["yogur", "queso", "tortita", "salsa", "arroz"],
    "presentaciones": ["brotes", "lomos"],
    "adjetivos_variedad": ["rojo", "verde", "amarillo"],
    "categorias_excluidas": {"*": ["drogueria", "hogar"], "verdura y fruta": ["bebidas"]},
    "emparejamiento": {"umbral": 60, "maximo_candidatos": 3,
                       "palabras_ignoradas": ["muy", "maduro", "maduros"]},
}
REGLAS = construir_reglas(DATOS)


def _producto(nombre, seccion="Despensa", cantidad=None):
    return ProductoLista(1, nombre, cantidad or Cantidad(1, "ud"), seccion, None, True, "")


def _articulo(nombre, categoria=None, precio=1.0, contenido=None):
    return Articulo("t", nombre, nombre, None, "", contenido, False, precio, None, False, None,
                    None, True, "", categoria, None, "2026-12-02T00:00:00")


def test_normalizar_quita_tildes_mayusculas_y_simbolos():
    assert normalizar("  Judías  VERDES! ") == "judias verdes"


def test_construir_reglas_con_none_o_vacio_es_valido():
    assert construir_reglas(None).sinonimos == {}
    assert construir_reglas({}).excluyentes == []


def test_construir_reglas_normaliza_los_datos():
    assert REGLAS.sinonimos["brocoli"] == ["brecol"]
    assert REGLAS.parametros["maximo_candidatos"] == 3.0
    assert "maduro" in REGLAS.ignoradas
    assert "verde" in REGLAS.adjetivos_variedad


def test_el_tomate_prefiere_el_fruto_a_la_salsa():
    p = _producto("Tomate cherry")
    cherry, salsa = _articulo("Tomate cherry 500g"), _articulo("Salsa de tomate receta artesana")
    assert puntuar(REGLAS, p, cherry) > puntuar(REGLAS, p, salsa)
    res = candidatos(REGLAS, p, [salsa, cherry])
    assert [a for a, _, _ in res] == [cherry]


def test_ingrediente_no_engana():
    p = _producto("Tomate")
    assert puntuar(REGLAS, p, _articulo("Pizza de tomate")) < 60
    assert puntuar(REGLAS, p, _articulo("Tomate pera")) == 100.0


def test_sinonimo_empareja_pero_pide_revisar():
    res = candidatos(REGLAS, _producto("Parmesano"), [_articulo("Grana Padano rallado")])
    assert len(res) == 1 and res[0][1] >= 60 and res[0][2] is True


def test_sin_sinonimos_el_mismo_caso_no_empareja():
    assert candidatos(construir_reglas({}), _producto("Parmesano"), [_articulo("Grana Padano rallado")]) == []


def test_excluyente_penaliza_solo_si_no_esta_en_el_producto():
    assert puntuar(REGLAS, _producto("Garbanzos"), _articulo("Garbanzos secos")) < 100
    assert puntuar(REGLAS, _producto("Garbanzos secos"), _articulo("Garbanzos secos")) == 100.0


def test_tipo_inicial_ajeno_descarta():
    assert puntuar(REGLAS, _producto("Arroz"), _articulo("Tortita de arroz")) < 60


def test_plurales_y_erratas():
    assert puntuar(REGLAS, _producto("Limón"), _articulo("Limones malla 1 kg")) == 100.0
    p, a = _producto("Zanahoria"), _articulo("Zanahorias")
    assert puntuar(REGLAS, p, a) == 100.0


def test_categoria_excluida_global_y_por_seccion():
    assert categoria_excluida(REGLAS, "Droguería y limpieza")
    assert not categoria_excluida(REGLAS, "Frutas")
    assert categoria_excluida(REGLAS, "Bebidas", "Verdura y fruta")
    assert not categoria_excluida(REGLAS, "Bebidas", "Despensa")


def test_categoria_excluida_no_descarta_si_el_producto_la_lleva():
    assert not categoria_excluida(REGLAS, "Hogar", "Despensa", producto="Pan del hogar")


def test_articulo_en_categoria_excluida_puntua_cero():
    assert puntuar(REGLAS, _producto("Tomate"), _articulo("Tomate pera", "Hogar")) == 0.0


def test_sinonimos_de_busqueda():
    assert sinonimos_de_busqueda(REGLAS, "Cuscús integral") == ["cous cous integral"]
    assert sinonimos_de_busqueda(REGLAS, "Harina de avena") == []


def test_candidatos_respeta_maximo_y_ordena_por_precio_comparable():
    p = _producto("Tomate")
    arts = [_articulo(f"Tomate {i}", precio=p_, contenido=Cantidad(500, "g"))
            for i, p_ in enumerate([3.0, 1.0, 2.0, 0.5])]
    res = candidatos(REGLAS, p, arts)
    assert len(res) == 3
    assert [a.precio for a, _, _ in res] == [0.5, 1.0, 2.0]
    assert len(candidatos(REGLAS, p, arts, maximo=1)) == 1


def test_reglas_distintas_dan_resultados_distintos():
    p, a = _producto("Naranja"), _articulo("Naranja zumo")
    assert puntuar(REGLAS, p, a) < puntuar(construir_reglas({}), p, a)


def test_el_modulo_de_dominio_no_lee_ficheros_ni_config():
    arbol = ast.parse(inspect.getsource(dominio))
    prohibidos = {"pathlib", "os", "yaml", "csv", "sqlite3", "comparador"}
    importados = {n.split(".")[0] for nodo in ast.walk(arbol) if isinstance(nodo, ast.Import)
                  for n in (a.name for a in nodo.names)}
    importados |= {nodo.module.split(".")[0] for nodo in ast.walk(arbol)
                   if isinstance(nodo, ast.ImportFrom) and nodo.module}
    assert not importados & prohibidos
    llamadas = {nodo.func.id for nodo in ast.walk(arbol)
                if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name)}
    assert "open" not in llamadas
