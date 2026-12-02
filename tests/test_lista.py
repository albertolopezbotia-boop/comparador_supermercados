from pathlib import Path

import pytest

from comparador.lista import cargar_pesos, interpretar_cantidad, leer_lista
from comparador.modelo import Cantidad, ProductoLista

PESOS = {"cebolla": 180.0, "lombarda": 1000.0, "loncha de jamón": 15.0}
RAIZ = Path(__file__).resolve().parent.parent

# Pruebas del PROTOTIPO: usan config/ y rutas del repo. Las del dominio están en test_dominio_*.py
pytestmark = pytest.mark.prototipo


def test_kg_a_gramos():
    assert interpretar_cantidad("1,5", "kg", "tomate", PESOS) == Cantidad(1500, "g")


def test_rango_usa_maximo():
    assert interpretar_cantidad("6-7", "ud", "cebolla", PESOS) == Cantidad(7 * 180, "g")


def test_fraccion():
    r = interpretar_cantidad("½", "pieza", "lombarda", PESOS)
    assert r == Cantidad(0.5 * PESOS["lombarda"], "g")


def test_aproximado():
    assert interpretar_cantidad("~770", "g", "zanahoria", PESOS) == Cantidad(770, "g")


def test_unidades_sin_peso_quedan_en_ud():
    assert interpretar_cantidad("22", "ud", "huevos", PESOS) == Cantidad(22, "ud")


def test_envases_quedan_en_ud():
    r = interpretar_cantidad("2", "bote", "garbanzos cocidos", PESOS)
    assert r == Cantidad(2, "ud")


def test_loncha_y_cucharada():
    assert interpretar_cantidad("6", "loncha", "jamón serrano", PESOS) == Cantidad(90, "g")
    assert interpretar_cantidad("1", "cucharada", "levadura química", PESOS) == Cantidad(15, "g")


def test_litros_a_ml():
    assert interpretar_cantidad("1", "l", "leche", PESOS) == Cantidad(1000, "ml")


def test_unidad_desconocida():
    with pytest.raises(ValueError):
        interpretar_cantidad("1", "caja", "x", PESOS)


def test_basicos_no_se_compran(tmp_path):
    f = tmp_path / "lista.csv"
    f.write_text(
        "producto,cantidad,unidad,seccion,alternativa_tm7,comprar,notas\n"
        "Café,,,Básicos,,no,\n"
        "Arroz,340,g,Despensa,,,\n",
        encoding="utf-8",
    )
    cafe, arroz = leer_lista(f, PESOS)
    assert cafe.comprar is False
    assert arroz.comprar is True
    assert arroz.cantidad == Cantidad(340, "g")
    assert arroz.unidad_lista == "g"


def test_unidad_lista_conserva_la_palabra_original(tmp_path):
    f = tmp_path / "lista.csv"
    f.write_text(
        """producto,cantidad,unidad,seccion
Garbanzos,2,bote,Despensa
Kiwi,3,ud,Fruta
""",
        encoding="utf-8",
    )
    garbanzos, kiwi = leer_lista(f, PESOS)
    assert (garbanzos.unidad_lista, kiwi.unidad_lista) == ("bote", "ud")


def test_cargar_pesos():
    pesos = cargar_pesos(RAIZ / "config" / "pesos_medios.csv")
    assert pesos["calabacín"] == 300
    assert pesos["loncha de jamón"] == 15


def test_lista_real_se_lee_entera():
    pesos = cargar_pesos(RAIZ / "config" / "pesos_medios.csv")
    lista = leer_lista(RAIZ / "lista.ejemplo.csv", pesos)
    assert len(lista) == 25
    assert sum(1 for p in lista if not p.comprar) == 2


def test_prefijo_por_palabras_completas():
    pesos = {"manzana": 180.0, "plátano": 150.0, "huevo": 60.0}
    assert interpretar_cantidad("5", "ud", "manzana golden", pesos) == Cantidad(900, "g")
    assert interpretar_cantidad("3", "ud", "plátano muy maduro", pesos) == Cantidad(450, "g")
    assert interpretar_cantidad("22", "ud", "huevos", pesos) == Cantidad(22, "ud")
    assert interpretar_cantidad("2", "ud", "x", {"x": 0.0}) == Cantidad(0, "g")


def test_lista_real_cantidades_concretas():
    pesos = cargar_pesos(RAIZ / "config" / "pesos_medios.csv")
    por_nombre = {p.producto: p for p in leer_lista(RAIZ / "lista.ejemplo.csv", pesos)}
    assert por_nombre["Cebolla"].cantidad == Cantidad(720, "g")  # 4 x 180
    assert por_nombre["Nueces"].cantidad == Cantidad(30, "g")  # 6 x 5
    assert por_nombre["Manzana golden"].cantidad == Cantidad(540, "g")  # 3 x 180
    assert por_nombre["Plátano"].cantidad == Cantidad(900, "g")  # 6 x 150
    assert por_nombre["Lombarda"].cantidad == Cantidad(250, "g")  # ¼ x 1000
    assert por_nombre["Jamón serrano"].cantidad == Cantidad(120, "g")  # 8 x 15
    assert por_nombre["Pan integral"].cantidad == Cantidad(1, "ud")
    assert por_nombre["Huevos"].cantidad == Cantidad(12, "ud")
    assert por_nombre["Parmesano"].alternativa_tm7 == "parmesano cuña"


def test_contenedores_unica_fuente_y_lista_acepta_sobre_malla_botellin():
    from comparador import costes, lista
    assert not hasattr(lista, "_ENVASES")
    assert costes.CONTENEDORES >= {"sobre", "malla", "botellín", "bandeja"}
    for palabra in ("sobre", "malla", "botellín"):
        assert interpretar_cantidad("3", palabra, "x", PESOS) == Cantidad(3, "ud")


def test_columna_en_casa_opcional(tmp_path):
    f = tmp_path / "lista.csv"
    f.write_text(
        "producto,cantidad,unidad,seccion,en_casa\n"
        "Arroz,340,g,Despensa,si\n"
        "Lentejas,200,g,Despensa,no\n"
        "Pasta,200,g,Despensa,\n"
        "Sal,1,ud,Despensa,SÍ\n",
        encoding="utf-8",
    )
    arroz, lentejas, pasta, sal = leer_lista(f, PESOS)
    assert [p.en_casa for p in (arroz, lentejas, pasta, sal)] == [True, False, False, True]


def test_sin_columna_en_casa_nadie_esta_en_casa(tmp_path):
    f = tmp_path / "lista.csv"
    f.write_text("producto,cantidad,unidad,seccion\nArroz,340,g,Despensa\n", encoding="utf-8")
    assert leer_lista(f, PESOS)[0].en_casa is False


def test_marcar_en_casa_ignora_mayusculas_y_tildes():
    from dataclasses import replace
    from comparador.lista import marcar_en_casa
    lista = [ProductoLista(1, "Aceite de oliva", Cantidad(1, "ud"), "", None, True, ""),
             ProductoLista(2, "Arroz integral", Cantidad(1, "ud"), "", None, True, ""),
             ProductoLista(3, "Pan", Cantidad(1, "ud"), "", None, True, "")]
    nuevos, desconocidos = marcar_en_casa(lista, ["ARROZ INTEGRAL", " aceite de óliva ", "Queso"])
    assert [p.en_casa for p in nuevos] == [True, True, False]
    assert desconocidos == ["Queso"]
    assert nuevos[2] == replace(lista[2])  # el resto, intacto


def test_valor_raro_de_en_casa_avisa_y_cuenta_como_no(tmp_path):
    f = tmp_path / "lista.csv"
    f.write_text("producto,cantidad,unidad,seccion,en_casa\nArroz,340,g,Despensa,quizá\n"
                 "Pasta,1,ud,Despensa,sí\n", encoding="utf-8")
    avisos = []
    arroz, pasta = leer_lista(f, PESOS, avisos)
    assert arroz.en_casa is False and pasta.en_casa is True
    assert len(avisos) == 1 and "Arroz" in avisos[0] and "quizá" in avisos[0]


def test_marcar_en_casa_colapsa_espacios_interiores():
    from comparador.lista import marcar_en_casa
    lista = [ProductoLista(1, "Aceite de oliva", Cantidad(1, "ud"), "", None, True, "")]
    nuevos, desconocidos = marcar_en_casa(lista, ["aceite   de\toliva"])
    assert nuevos[0].en_casa and desconocidos == []


def test_ejemplo_marca_en_casa():
    pesos = cargar_pesos(RAIZ / "config" / "pesos_medios.csv")
    por_nombre = {p.producto: p for p in leer_lista(RAIZ / "lista.ejemplo.csv", pesos)}
    assert por_nombre["Cebolla"].en_casa is True
    assert por_nombre["Brócoli"].en_casa is False


def test_crear_lista_si_falta_copia_el_ejemplo(tmp_path):
    from comparador.lista import crear_lista_si_falta
    ruta = tmp_path / "lista.csv"
    assert crear_lista_si_falta(ruta, RAIZ / "lista.ejemplo.csv") is True
    assert ruta.read_text(encoding="utf-8") == (RAIZ / "lista.ejemplo.csv").read_text(encoding="utf-8")
    ruta.write_text("producto\n", encoding="utf-8")
    assert crear_lista_si_falta(ruta, RAIZ / "lista.ejemplo.csv") is False
    assert ruta.read_text(encoding="utf-8") == "producto\n"
