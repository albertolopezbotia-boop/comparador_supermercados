import json
from pathlib import Path

from comparador.emparejar import candidatos, puntuar
from comparador.modelo import Articulo, Cantidad, ProductoLista
from comparador.tiendas import condis, lidl

FIXTURES = Path(__file__).parent / "fixtures"


def _producto(nombre: str) -> ProductoLista:
    return ProductoLista(1, nombre, Cantidad(1, "ud"), "Despensa", None, True, "")


def _articulo(nombre: str, marca: str | None = None, categoria: str | None = None) -> Articulo:
    return Articulo(
        "Test", nombre, nombre, marca, "", None, False, 1.0, None, False, None,
        None, True, "", categoria, None, "2026-01-01T00:00:00",
    )


def test_tomate_cherry_prefiere_el_tomate_a_la_salsa():
    p = _producto("Tomate cherry")
    cherry = _articulo("Tomate cherry 500g")
    salsa = _articulo("Salsa de tomate receta artesana")
    assert puntuar(p, cherry) > puntuar(p, salsa)
    res = candidatos(p, [salsa, cherry])
    assert res[0][0] is cherry
    assert salsa not in [a for a, _, _ in res]


def test_tomate_no_se_deja_enganar_por_ingrediente():
    p = _producto("Tomate")
    assert puntuar(p, _articulo("Salsa de tomate")) < 60
    assert puntuar(p, _articulo("Pizza de tomate")) < 60
    assert puntuar(p, _articulo("Tomate pera")) >= 75


def test_garbanzos_cocidos_descarta_secos():
    p = _producto("Garbanzos cocidos")
    assert candidatos(p, [_articulo("Garbanzos secos")]) == []
    assert candidatos(p, [_articulo("Garbanzos cocidos 400 g")])


def test_yogur_natural_marca_blanca_y_danone_por_igual():
    p = _producto("Yogur natural")
    a = _articulo("Yogur natural", marca="Hacendado")
    b = _articulo("Yogur natural", marca="Danone")
    assert puntuar(p, a) == puntuar(p, b)
    assert puntuar(p, a) >= 75


def test_parmesano_empareja_con_grana_padano_por_sinonimos():
    p = _producto("Parmesano")
    res = candidatos(p, [_articulo("Grana Padano rallado")])
    assert len(res) == 1 and res[0][1] >= 60


def test_judia_verde_y_bebida_de_coco_por_sinonimos():
    assert puntuar(_producto("Judía verde"), _articulo("Judías verdes planas")) >= 75
    assert puntuar(_producto("Bebida de coco"), _articulo("Coco bebida 1 L")) >= 60


def test_acentos_y_mayusculas_no_importan():
    assert puntuar(_producto("Canónigos"), _articulo("CANONIGOS bolsa 100 g")) >= 75


def test_producto_sin_candidatos():
    p = _producto("Tomate cherry")
    assert candidatos(p, [_articulo("Detergente líquido ropa"), _articulo("Taladro 500W")]) == []


def test_revisar_cuando_puntuacion_menor_de_75_y_orden():
    p = _producto("Atún al natural")
    a = _articulo("Atún al natural lata")
    b = _articulo("Atún al natural lata")
    res = candidatos(p, [a, b])
    assert [r[0] for r in res] == [a, b]  # empate: orden de entrada
    assert all(not r[2] for r in res)
    res2 = candidatos(_producto("Judía verde"), [_articulo("Judías verdes")], umbral=0)
    assert isinstance(res2[0][2], bool)


def test_maximo():
    p = _producto("Tomate")
    arts = [_articulo(f"Tomate {i}") for i in range(10)]
    assert len(candidatos(p, arts, maximo=3)) == 3


def test_lidl_sin_resultados_no_da_candidatos():
    datos = json.loads((FIXTURES / "lidl" / "api_busqueda_sin_resultados.json").read_text("utf-8"))
    arts = lidl.extraer_articulos_json(datos, "2026-01-01T00:00:00")
    assert candidatos(_producto("Tomate cherry"), arts) == []


def test_condis_tomate_no_elige_tomate_frito():
    datos = json.loads((FIXTURES / "condis" / "api_busqueda_tomate.json").read_text("utf-8"))
    arts = condis.extraer_articulos_json(datos, "2026-01-01T00:00:00")
    for _, _, _ in candidatos(_producto("Tomate"), arts):
        pass
    nombres = [a.nombre.lower() for a, _, _ in candidatos(_producto("Tomate"), arts)]
    assert not any("frito" in n or "salsa" in n for n in nombres)


SONDAS_ACEPTAR = [
    ("Patata", "Patatas lavadas 3 kg"),
    ("Limón", "Limones malla 1 kg"),
    ("Tomate", "Tomates ensalada 1 kg"),
    ("Puerro", "Puerros bandeja"),
    ("Mandarina", "Mandarinas clementinas"),
    ("Nueces", "Nuez pelada"),
    ("Anacardos", "Anacardos naturales"),
    ("Brócoli", "Brécol"),
    ("Naranja", "Naranjas de zumo"),
    ("Yogur natural", "Yogur griego natural"),
]
SONDAS_RECHAZAR = [
    ("Leche", "Arroz con leche"),
    ("Leche", "Chocolate con leche"),
    ("Patata", "Puré de patata"),
    ("Avena", "Bebida de avena"),
    ("Huevos", "Tortilla de huevos"),
    ("Parmesano", "Pasta con parmesano"),
    ("Parmesano", "Risotto con parmesano"),
    ("Cebolla", "Cebolla frita crujiente"),
    ("Tomate", "Tomate triturado"),
    ("Pechuga de pollo", "Pechuga de pavo"),
    ("Lentejas secas", "Lentejas cocidas"),
    ("Pimiento verde", "Pimiento rojo"),
    ("Aceite de oliva", "Aceite de girasol"),
    ("Tomate", "Pizza de pollo y tomate"),
    ("Tomate", "Crema de tomate"),
    ("Pollo", "Pizza de pollo"),
]


import pytest  # noqa: E402


@pytest.mark.parametrize("producto, nombre", SONDAS_ACEPTAR)
def test_sonda_se_acepta(producto, nombre):
    res = candidatos(_producto(producto), [_articulo(nombre)])
    assert len(res) == 1, puntuar(_producto(producto), _articulo(nombre))


@pytest.mark.parametrize("producto, nombre", SONDAS_RECHAZAR)
def test_sonda_se_rechaza(producto, nombre):
    assert candidatos(_producto(producto), [_articulo(nombre)]) == []


def test_crema_de_es_excluyente_solo_si_el_producto_no_la_tiene():
    assert candidatos(_producto("Calabaza"), [_articulo("Crema de calabaza 500 ml")]) == []
    assert candidatos(_producto("Crema de calabaza"), [_articulo("Crema de calabaza 500 ml")])


def test_revisar_con_sinonimo_o_cobertura_parcial():
    (_, s1, r1), = candidatos(_producto("Parmesano"), [_articulo("Grana Padano rallado")])
    assert r1
    (_, s2, r2), = candidatos(_producto("Tomate cherry"), [_articulo("Tomate cherry 500g")])
    assert s2 == 100 and not r2
    (_, s3, r3), = candidatos(_producto("Pan de molde integral"), [_articulo("Pan molde")])
    assert r3


@pytest.mark.parametrize(
    "producto, nombre",
    [
        ("Plátano", "Plátanos de Canarias 1 kg"),
        ("Plátano muy maduro", "Plátanos de Canarias 1 kg"),
        ("Huevos", "Huevos 12 Unidades"),
        ("Pechuga de pollo", "Pechuga De Pollo Fileteada"),
        ("Yogur natural", "Danone yogur natural"),
        ("Queso fresco batido 0 %", "Queso fresco batido 0% Hacendado"),
        ("Garbanzos cocidos", "Garbanzos cocidos Luengo"),
        ("Tomate triturado", "Tomate Condis triturado"),
        ("Atún al natural", "Atún claro al natural"),
        ("Arroz integral", "Arroz integral SOS"),
        ("Espinaca baby", "Espinacas baby"),
        ("Salsa de soja", "Salsa de soja Kikkoman"),
        ("Leche", "Leche entera brik"),
        ("Aceite de oliva", "Aceite de oliva virgen extra"),
        ("Pimiento verde", "Pimientos verdes"),
        ("Judía verde", "Judías verdes planas"),
    ],
)
def test_coincidencias_legitimas(producto, nombre):
    assert candidatos(_producto(producto), [_articulo(nombre)])


def test_cafe_con_leche_se_conserva_pero_se_revisa():
    ((_, s, revisar),) = candidatos(_producto("Café"), [_articulo("Café con leche")])
    assert revisar and s <= 75
    ((_, s2, r2),) = candidatos(_producto("Atún al natural"), [_articulo("Atún claro al natural")])
    assert s2 == 100 and not r2


# --- falsos positivos de la primera ejecución real (tarea 18a) ---

REAL_RECHAZAR = [
    ("Calabacín", "CREMA ECO CONDIS CALABACÍN 250 ML"),
    ("Calabacín", "CREMA CONDIS CALABACIN 500 G"),
    ("Arándanos", "Red Bull de coco y arándanos 250 ml"),
    ("Arándanos", "Pan de higo con manzana y arándanos Dia Naturmundo 100 g"),
    ("Parmesano", "Tallarines parmesana Gallina Blanca 143 g"),
    ("Parmesano", "MEZZELUNE GAROFALO JAMON PARMIGIANO 230 G"),
    ("Arroz integral", "Cereales copos de trigo integral y arroz Kellogg's Special K 335 g"),
    ("Arroz integral", "Copos de trigo integral, avena integral y arroz tostados Nestlé 300 g"),
    ("Bebida de coco", "BEBIDA BODYARMOR COCO/LEMON 575 ML"),
    ("Salmón", "Salmón ahumado Noruego Dia 100 g"),
    ("Pechuga de pollo", "Pechuga de pollo 95% Dia Nuestra Alacena 120 g"),
    ("Pechuga de pollo", "Pechuga de pollo braseado Dia 200 g"),
    ("Huevos", "Cuecehuevos compacto para hasta 3 huevos"),
]

REAL_ACEPTAR = [
    ("Pechuga de pollo", "Pechugas enteras de pollo Selección de Dia 750 g aprox."),
    ("Pechuga de pollo", "PECHUGA DE POLLO FILETEADA 400 G APROX."),
    ("Salmón", "Salmón en porciones Norway seafood 500 g"),
    ("Arroz integral", "Arroz integral Dia Arrozona 1 Kg"),
    ("Bebida de coco", "BEBIDA ALPRO COCO SIN AZÚCAR 1 L"),
    ("Parmesano", "PARMIGIANO ZANETTI CUÑA 150 G"),
    ("Parmesano", "Queso parmesano D.O.P. Dia Selección 150 g"),
    ("Queso fresco batido 0 %", "Queso fresco batido 0% materia grasa Dia 500 g"),
    ("Queso fresco batido 0 %", "Queso fresco batido 0 % Hacendado 500 g"),
]


@pytest.mark.parametrize("producto, nombre", REAL_RECHAZAR)
def test_real_se_rechaza(producto, nombre):
    assert candidatos(_producto(producto), [_articulo(nombre)]) == []


@pytest.mark.parametrize("producto, nombre", REAL_ACEPTAR)
def test_real_se_acepta(producto, nombre):
    assert candidatos(_producto(producto), [_articulo(nombre)])


def test_porcentaje_del_producto_sin_el_en_el_articulo_va_a_revisar():
    p = _producto("Queso fresco batido 0 %")
    (_, s1, r1), = candidatos(p, [_articulo("Queso fresco batido 0% materia grasa Dia 500 g")])
    assert s1 == 100 and not r1
    (_, s2, r2), = candidatos(p, [_articulo("Queso fresco batido Dia 500 g")])
    assert r2 and s2 < 100


# --- reglas generales de la tarea 18a, ronda 3 ---

RONDA3_RECHAZAR = [
    ("Arándanos", "YOGUR GRANGES MONTSENY CABRA ARANDANOS 125 G"),
    ("Arándanos", "QUESO LE ROULE ARANDANOS 125 G"),
    ("Calabacín", "CALABACÍN MAHESO FRIES PALITOS 300 G"),
    ("Arroz integral", "TORTITAS BICENTURY ARROZ INTEGRAL 130 G"),
    ("Espinaca baby", "ENSALADA HC ESPINACA BABY 100 G"),
    ("Bebida de coco", "BEBIDA YOSOY ARROZ Y COCO 1 L"),
    ("Tomate", "Tomates y pimientos"),
    ("Salmón", "SALMON ROYAL AHUM. ISLANDIA 60 G"),
    ("Salmón", "Suprema Findus salmón 200 g"),
    ("Salmón", "Salmón teriyaki 250 g"),
    ("Pechuga de pollo", "Pechuga de pollo 95% Dia Nuestra Alacena 120 g"),
]
RONDA3_ACEPTAR = [
    ("Yogur natural", "Danone yogur natural 4 x 125 g"),
    ("Yogur natural", "Alpro yogur natural"),
    ("Salmón", "Salmón en porciones Norway seafood 500 g"),
    ("Pan integral", "Pan de molde 100% integral Bimbo 460 g"),
    ("Yogur natural 0 %", "Yogur natural 0% Danone"),
    ("Yogur natural", "Yogur natural 0% Danone"),
]


@pytest.mark.parametrize("producto, nombre", RONDA3_RECHAZAR)
def test_ronda3_se_rechaza(producto, nombre):
    assert candidatos(_producto(producto), [_articulo(nombre)]) == []


@pytest.mark.parametrize("producto, nombre", RONDA3_ACEPTAR)
def test_ronda3_se_acepta(producto, nombre):
    assert candidatos(_producto(producto), [_articulo(nombre)])
