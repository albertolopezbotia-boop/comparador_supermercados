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


def test_harina_solo_penaliza_si_se_espera_integral(reglas):
    assert valorar("harina de trigo, agua, sal", False, reglas).motivos == []
    v = valorar("harina de trigo, agua, sal", False, reglas, esperado_integral=True)
    assert v.motivos == ["harina refinada"] and v.puntuacion == 8
    v = valorar("harina de trigo integral, agua", False, reglas, esperado_integral=True)
    assert v.motivos == []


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


def _art(nombre, categoria=None):
    return Articulo(
        tienda="dia", id_tienda="1", nombre=nombre, marca=None, formato="1 kg",
        contenido=Cantidad(1000, "g"), al_peso=False, precio=1.0, precio_unidad_base=1.0,
        en_oferta=False, texto_oferta=None, precio_socio=None, disponible=True,
        url="u", categoria=categoria, ean=None, fecha="2026-12-01T10:00:00")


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


@pytest.mark.parametrize("nombre,categoria,esperado", [
    ("TRINA NARANJA LATA 33 CL", "Refrescos de naranja > Bebidas > Refrescos", False),
    ("Naranja malla 4 Kg", "Naranjas, mandarinas y limones", True),
    ("Naranja mesa", "Frutas y hortalizas > Fruta", True),
    ("Gel de ducha avena 1 L", "Gel de ducha y esponjas", False),
    ("Picadora Quick naranja", "Cocina y hogar > Electrodomésticos de cocina", False),
    ("Champú plátano Imaqe 400 ml", "Champú", False),
    ("SORBETE FRIGO MANDARINA 1000 ML", "Helado en tarrina", False),
    ("Tomate pera", None, True),
])
def test_es_fresco_exige_categoria_de_alimento(nombre, categoria, esperado):
    assert es_fresco(_art(nombre, categoria), _prod("Verdura y fruta")) is esperado


@pytest.mark.parametrize("texto", [
    "leche, azúcares naturalmente presentes",
    "fruta, azúcares naturales de la fruta",
    "agua, no contiene azúcares añadidos",
    "leche, azúcares (lactosa)",
    "agua, libre de azúcar",
    "agua, sin adición de azúcares",
    "agua, colorante: caramelo",
    "agua, caramelo de azúcar",
])
def test_azucares_naturales_o_negados_no_penalizan(reglas, texto):
    assert "azúcar añadido" not in valorar(texto, False, reglas).motivos


def test_caramelo_es_colorante_y_no_azucar(reglas):
    v = valorar("agua, caramelo de azúcar", False, reglas)
    assert v.motivos == ["conservante o colorante"]


def test_negacion_cubre_enumeracion_de_terminos_penalizables(reglas):
    v = valorar("Agua, harina. Sin colorantes, conservantes ni aromas artificiales.", False, reglas)
    assert v.motivos == [] and v.puntuacion == 10
    # lo que viene tras el punto vuelve a analizarse
    v = valorar("Sin colorantes ni conservantes. Contiene aroma.", False, reglas)
    assert v.motivos == ["aroma"]


def test_sin_gluten_no_oculta_lo_siguiente(reglas):
    v = valorar("Harina de maíz sin gluten, azúcar, aceite de palma", False, reglas)
    assert v.motivos == ["azúcar añadido", "aceite refinado (palma)"]


def test_ingrediente_concreto_tras_alegacion_penaliza(reglas):
    v = valorar("sin azúcares añadidos, aceite de girasol", False, reglas)
    assert v.motivos == ["aceite refinado (girasol)"]


def test_negacion_se_detiene_en_el_primer_no_penalizable(reglas):
    v = valorar("sin azúcares añadidos, cacao, aceite de girasol", False, reglas)
    assert v.motivos == ["aceite refinado (girasol)"]


@pytest.mark.parametrize("texto,motivo", [
    ("agua, sorbato potásico", "conservante o colorante"),
    ("agua, benzoato sódico", "conservante o colorante"),
    ("jamón, nitrito sódico", "conservante o colorante"),
    ("agua, sulfitos", "conservante o colorante"),
    ("agua, ácido sórbico", "conservante o colorante"),
    ("agua, carmín", "conservante o colorante"),
    ("agua, EDTA", "aditivo artificial"),
    ("agua, polisorbato 80", "aditivo artificial"),
    ("agua, fosfato cálcico", "espesante o emulsionante"),
])
def test_aditivos_por_nombre(reglas, texto, motivo):
    assert valorar(texto, False, reglas).motivos == [motivo]


def test_vitamina_e_no_es_codigo(reglas):
    assert valorar("leche, vitamina E 100", False, reglas).motivos == []
    assert valorar("leche, vitamina e", False, reglas).motivos == []


@pytest.mark.parametrize("texto, variante", [
    ("Garbanzo (68%), aceite refinado de girasol, agua, sal", "girasol"),
    ("aceite refinado de palma, sal", "palma"),
    ("aceites refinados de colza, sal", "colza"),
    ("aceite refinado de soja, sal", "soja"),
    ("grasa refinada de palma, sal", "palma"),
])
def test_aceite_refinado_de_semilla_penaliza(reglas, texto, variante):
    v = valorar(texto, False, reglas)
    assert v.puntuacion == 6
    assert v.motivos == [f"aceite refinado ({variante})"]


@pytest.mark.parametrize("texto", [
    "harina, aceites vegetales refinados (girasol, palma), sal",
    "harina, grasa vegetal (palma), sal",
])
def test_aceites_y_grasas_vegetales_penalizan_una_vez(reglas, texto):
    v = valorar(texto, False, reglas)
    assert v.puntuacion == 6
    assert len(v.motivos) == 1 and v.motivos[0].startswith("aceite refinado")


def test_hummus_real_de_dia_penaliza_el_girasol_refinado(reglas):
    texto = ("Garbanzo (68%), aceite refinado de girasol, agua, tahini (pasta de granos de "
             "sésamo), aceite de oliva (2%), zumo de limón, sal, ajo en polvo, acidulantes "
             "(ácido cítrico, ácido láctico), vinagre de manzana, fibra vegetal, aroma "
             "natural, conservador (E202).")
    assert "aceite refinado (girasol)" in valorar(texto, False, reglas).motivos
