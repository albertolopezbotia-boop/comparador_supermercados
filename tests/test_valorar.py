from pathlib import Path

import pytest

from comparador.modelo import Articulo, Cantidad, ProductoLista
from comparador.salud.valorar import Valoracion, cargar_reglas, es_fresco, valorar

RUTA = Path(__file__).resolve().parent.parent / "config" / "penalizaciones.yaml"


@pytest.fixture(scope="module")
def reglas():
    return cargar_reglas(RUTA)


def test_simple_verde(reglas):
    v = valorar("Garbanzos, agua, sal", False, reglas)
    assert v == Valoracion(10, "verde", [])


def test_azucar_y_aceite_girasol(reglas):
    v = valorar("Garbanzos, aceite de girasol, azúcar, sal", False, reglas)
    assert v.puntuacion == 2
    assert v.nivel == "rojo"
    assert v.motivos == ["azúcar añadido", "aceite refinado (girasol)"]


def test_aceite_oliva_no_penaliza(reglas):
    assert valorar("aceite de oliva virgen extra", False, reglas).puntuacion == 10


def test_aceite_oliva_refinado_y_orujo_penalizan(reglas):
    v = valorar("aceite de oliva refinado, aceite de orujo", False, reglas)
    assert v.puntuacion == 6
    assert v.motivos == ["aceite refinado (oliva refinado, orujo)"]


def test_girasol_alto_oleico_penaliza(reglas):
    v = valorar("Patatas, aceite de girasol alto oleico, sal", False, reglas)
    assert v.motivos == ["aceite refinado (girasol)"]


def test_dos_aceites_una_penalizacion(reglas):
    v = valorar("aceite de girasol, aceite de palma", False, reglas)
    assert v.puntuacion == 6
    assert v.motivos == ["aceite refinado (girasol, palma)"]


def test_leche_fermentos(reglas):
    assert valorar("leche, fermentos lácticos", False, reglas).puntuacion == 10


def test_fresco_sin_ingredientes(reglas):
    assert valorar(None, True, reglas) == Valoracion(10, "verde", [])


def test_sin_datos(reglas):
    v = valorar(None, False, reglas)
    assert v == Valoracion(None, "sin_datos", [])
    assert valorar("   ", False, reglas).nivel == "sin_datos"


def test_fresco_con_ingredientes_se_analiza(reglas):
    assert valorar("tomate, azúcar", True, reglas).puntuacion == 6


@pytest.mark.parametrize("texto", [
    "agua, jarabe de glucosa-fructosa", "AZÚCAR MORENO", "dextrosa", "maltodextrina",
    "sirope de agave", "miel", "melaza", "fructosa", "jarabe de glucosa",
])
def test_azucares(reglas, texto):
    assert "azúcar añadido" in valorar(texto, False, reglas).motivos


@pytest.mark.parametrize("texto", ["Tomate, E-202", "tomate, e 211", "tomate, E202", "conservante (sorbato)"])
def test_conservante(reglas, texto):
    v = valorar(texto, False, reglas)
    assert "conservante o colorante" in v.motivos
    assert v.puntuacion == 8 and v.nivel == "verde"


def test_e330_y_e300_son_leves(reglas):
    v = valorar("TOMATE, SAL Y ACIDULANTE: E330.", False, reglas)
    assert v.puntuacion == 9
    assert "conservante o colorante" not in v.motivos
    v = valorar("agua, ácido cítrico, E-300", False, reglas)
    assert v.puntuacion == 9


def test_colorante_y_potenciador(reglas):
    v = valorar("agua, E150d, glutamato monosódico", False, reglas)
    assert v.motivos == ["conservante o colorante", "potenciador del sabor"]
    assert v.puntuacion == 6


def test_edulcorantes_y_hidrogenadas(reglas):
    v = valorar("agua, sucralosa, E951, grasa vegetal hidrogenada", False, reglas)
    assert v.motivos == ["edulcorante", "grasa hidrogenada"]
    assert v.puntuacion == 2
    assert "edulcorante" in valorar("estevia", False, reglas).motivos
    assert "edulcorante" in valorar("glucósidos de esteviol", False, reglas).motivos


def test_harina_refinada_vs_integral(reglas):
    assert "harina refinada" in valorar("harina de trigo, agua", False, reglas).motivos
    assert valorar("harina de trigo integral, agua", False, reglas).motivos == []


def test_aroma_espesante(reglas):
    v = valorar("agua, aroma natural, goma xantana", False, reglas)
    assert v.motivos == ["aroma", "espesante o emulsionante"]
    assert v.puntuacion == 7 and v.nivel == "ambar"


def test_mas_de_cinco_ingredientes(reglas):
    assert valorar("a, b, c, d, e, f", False, reglas).motivos == ["más de 5 ingredientes"]
    assert valorar("a, b, c, d, e", False, reglas).motivos == []
    # las comas dentro de paréntesis no cuentan
    assert valorar("a (b, c, d, e, f, g), h", False, reglas).motivos == []


def test_porcentajes_y_parentesis(reglas):
    v = valorar("Tomate (25% tomate concentrado), aceite de girasol (12%), sal", False, reglas)
    assert v.motivos == ["aceite refinado (girasol)"]


def test_negaciones(reglas):
    assert valorar("agua, sin azúcares añadidos, sin conservantes", False, reglas).motivos == []


def test_minimo_cero(reglas):
    v = valorar("azúcar, aceite de palma, edulcorante, grasa hidrogenada", False, reglas)
    assert v.puntuacion == 0 and v.nivel == "rojo"


def test_limites_de_nivel(reglas):
    assert valorar("agua, E202", False, reglas).nivel == "verde"          # 8
    assert valorar("agua, E202, aroma", False, reglas).nivel == "ambar"   # 6
    # 5 -> ámbar
    assert valorar("agua, E202, aroma, goma guar", False, reglas).puntuacion == 5
    assert valorar("agua, E202, aroma, goma guar", False, reglas).nivel == "ambar"


def _art(nombre):
    return Articulo(
        tienda="dia", id_tienda="1", nombre=nombre, marca=None, formato="1 kg",
        contenido=Cantidad(1000, "g"), al_peso=False, precio=1.0, precio_unidad_base=1.0,
        en_oferta=False, texto_oferta=None, precio_socio=None, disponible=True,
        url="u", categoria=None, ean=None, fecha="2026-12-01T10:00:00")


def _prod(seccion):
    return ProductoLista(1, "x", Cantidad(1, "ud"), seccion, None, True, "")


@pytest.mark.parametrize("seccion,nombre,esperado", [
    ("Verdura y fruta", "Tomate pera", True),
    ("Carne, pescado y huevos", "Pechuga de pollo", True),
    ("Carne, pescado y huevos", "Salmón ahumado", False),
    ("Carne, pescado y huevos", "Pechuga de pollo empanada", False),
    ("Verdura y fruta", "Tomate frito", False),
    ("Verdura y fruta", "Pimientos en conserva", False),
    ("Despensa", "Garbanzos", False),
    ("verdura y fruta", "Manzana", True),
])
def test_es_fresco(seccion, nombre, esperado):
    assert es_fresco(_art(nombre), _prod(seccion)) is esperado
