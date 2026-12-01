import json

import pytest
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


# --- Ronda final A: puerta de categorías, ventana por precio, presentaciones y sinónimos ---

def _prod(nombre: str, seccion: str) -> ProductoLista:
    return ProductoLista(1, nombre, Cantidad(1, "ud"), seccion, None, True, "")


def _art(nombre: str, categoria: str | None, precio: float = 1.0, base: float | None = None,
         contenido: Cantidad | None = None) -> Articulo:
    return Articulo(
        "Test", nombre, nombre, None, "", contenido, False, precio, base, False, None,
        None, True, "", categoria, None, "2026-01-01T00:00:00",
    )


@pytest.mark.parametrize("producto,seccion,nombre,categoria", [
    ("Naranja", "Verdura y fruta", "TRINA NARANJA LATA 33 CL", "Refrescos de naranja > Bebidas > Refrescos"),
    ("Naranja", "Verdura y fruta", "REFRESCO FANTA NARANJA LATA 33 CL", "Refrescos de naranja > Bebidas > Refrescos"),
    ("Naranja", "Verdura y fruta", "Fanta de naranja 330 ml", "Naranja, limón y lima-limón"),
    ("Naranja", "Verdura y fruta", "Picadora Quick, de 5 piezas, naranja.", "Cocina y hogar > Electrodomésticos de cocina"),
    ("Naranja", "Verdura y fruta", "Camiseta técnica naranja", "Deporte y ocio > Deportes de invierno"),
    ("Avena", "Despensa", "BEGETAL KAIKU AVENA SIN AZÚCAR 1 L", "Bebida vegetal > Bebidas > Bebida Vegetal, batidos y horchata"),
    ("Avena", "Despensa", "Bebida de avena Dia Vegedia 1 L", "Bebidas vegetales y horchatas"),
    ("Avena", "Despensa", "Café cappuccino avena Dia Arom'arte 250 ml", "Cafés fríos"),
    ("Avena", "Despensa", "Gel de ducha avena 1 L", "Gel de ducha y esponjas"),
    ("Arándanos", "Verdura y fruta", "KEFIR DRINK ACTIVIA ARANDANOS 1 UN 280 ML", "Yogures > Refrigerados > Líquidos"),
    ("Arándanos", "Verdura y fruta", "Kéfir sabor arándanos Activia 280 g", "Kéfir y postres vegetales"),
    ("Frambuesas", "Verdura y fruta", "KEFIR ACTIVIA FRESA-FRAMBUESA 380 G", "Yogures > Refrigerados > Griegos y especiales"),
    ("Frambuesas", "Verdura y fruta", "Kéfir de fresa y frambuesa Activia 4 x 125 g", "Kéfir y postres vegetales"),
])
def test_categoria_o_tipo_ajeno_no_entra_como_candidato(producto, seccion, nombre, categoria):
    assert candidatos(_prod(producto, seccion), [_art(nombre, categoria)]) == []


def test_la_puerta_de_categorias_solo_rechaza_por_categoria():
    # Mismo nombre «inocente»: lo decide la categoría de la tienda.
    p = _prod("Naranja", "Verdura y fruta")
    assert candidatos(p, [_art("NARANJA SELECTA", "Refrescos de naranja > Bebidas > Refrescos")]) == []
    assert candidatos(p, [_art("NARANJA SELECTA", "Frutas y hortalizas > Fruta")])


@pytest.mark.parametrize("producto,seccion,nombre,categoria", [
    ("Naranja", "Verdura y fruta", "Naranja malla 4 Kg", "Naranjas, mandarinas y limones"),
    ("Naranja", "Verdura y fruta", "Naranja mesa", "Frutas y hortalizas > Fruta"),
    ("Avena", "Despensa", "SALVADO DIAT RÁDISSON AVENA 250 G", "Cereales y barritas dietéticas > Dietéticos > Alimentación"),
    ("Avena", "Despensa", "Avena tostada con semillas Gran Dia 400 g", "Cereales integrales y muesli"),
    ("Arándanos", "Verdura y fruta", "ARÁNDANOS BANDEJA 125 G", "Fresas i frutos rojos > Frutas > Frescos"),
    ("Bebida de coco", "Lácteos", "Bebida de coco Dia", "Bebidas vegetales y horchatas"),
])
def test_los_articulos_validos_siguen_entrando(producto, seccion, nombre, categoria):
    assert candidatos(_prod(producto, seccion), [_art(nombre, categoria)])


def test_ventana_por_precio_incluye_el_mas_barato_dentro_del_mismo_nivel():
    p = _prod("Patata", "Verdura y fruta")
    caras = [_art(f"PATATA BLANCA BOLSA {i} KG", "Frescos > Verduras", 2.19 + i, 2.19 + i,
                  Cantidad(1000, "g")) for i in range(8)]
    barata = _art("PATATA PEQUEÑA BOLSA 1 KG", "Frescos > Verduras", 1.49, 1.49, Cantidad(1000, "g"))
    res = candidatos(p, caras + [barata], maximo=5)
    assert res[0][0] is barata
    assert len(res) == 5


def test_ventana_por_precio_no_sube_un_revisar_por_encima_de_un_exacto():
    p = _prod("Alubias blancas cocidas", "Despensa")
    exacto = _art("ALUBIAS BLANCAS COCIDAS 400 G", "Legumbres cocidas", 2.0, 5.0, Cantidad(400, "g"))
    parcial = _art("ALUBIAS BLANCAS EXTRA 1 KG", "Legumbres cocidas", 0.50, 0.5, Cantidad(1000, "g"))
    res = candidatos(p, [parcial, exacto])
    assert [a for a, _, _ in res][0] is exacto


def test_ventana_alubias_cocidas_condis_encuentra_el_de_0_79():
    p = _prod("Alubias cocidas", "Despensa")
    base = "Legumbres cocidas > Conservas vegetales > Alimentación"
    nombres = [
        ("ALUBIA LUENGO ROJA COCIDA 400 G", 1.65, 4.13), ("ALUBIA LUENGO COCIDA BAJA EN SAL 400 G", 1.45, 3.63),
        ("ALUBIAS LUENGO COCIDAS NATURAL 400 G", 1.3, 3.25), ("ALUBIAS LUENGO COCIDAS NATURAL 200 G", 0.95, 4.75),
        ("ALUBIAS HEINZ COCIDAS 415 G", 1.5, 3.61), ("ALUBIAS BLANCA CONDIS ECO COCIDAS 330 G", 2.05, 6.21),
        ("ALUBIAS EXTRA CONDIS COCIDAS BLANCA 400 G", 0.79, 1.98),
    ]
    arts = [_art(n, base, pr, b, Cantidad(400, "g")) for n, pr, b in nombres]
    res = candidatos(p, arts, maximo=5)
    assert res[0][0].precio == 0.79


def test_maximo_por_defecto_es_8():
    p = _prod("Patata", "Verdura y fruta")
    arts = [_art(f"PATATA BLANCA {i} KG", None, 1.0 + i, 1.0 + i, Cantidad(1000, "g")) for i in range(12)]
    assert len(candidatos(p, arts)) == 8


@pytest.mark.parametrize("producto,seccion,nombre,categoria", [
    ("Espinaca baby", "Verdura y fruta", "Brotes de espinaca baby Dia Vegecampo 70 g", "Lechugas y hojas verdes"),
    ("Salmón", "Carne, pescado y huevos", "Lomos de salmón 300 g", "Pescado"),
    ("Lentejas secas", "Despensa", "LENTEJAS LUENGO PARDINA 500 G", "Arroz, pasta y legumbres secas > Legumbres secas > Alimentación"),
    ("Lentejas secas", "Despensa", "LENTEJAS CONDIS ROJA EXTRA 1 KG", "Arroz, pasta y legumbres secas > Legumbres secas > Alimentación"),
    ("Fajitas integrales", "Despensa", "Tortillas de trigo integral Dia Al Punto 320 g", "Tortillas de trigo y pitas"),
    ("Fajitas integrales", "Despensa", "TORTILLAS OLD EL PASO INTEGRALES TRIGO 6 UNIDADES", "Platos preparados > Mexicanos e internacionales > Alimentación"),
    ("Fajitas integrales", "Despensa", "TORTILLAS OLD EL PASO INTEGRALES", "Platos preparados"),
    ("Levadura química", "Despensa", "Preparado para hornear Royal 5 sobres", "Repostería"),
    ("Levadura química", "Despensa", "Gasificante Royal 5 sobres", "Repostería"),
    ("Semillas de calabaza", "Despensa", "Pipas de calabaza peladas 200 g", "Frutos secos"),
])
def test_presentaciones_secas_y_sinonimos_nuevos_entran(producto, seccion, nombre, categoria):
    res = candidatos(_prod(producto, seccion), [_art(nombre, categoria)])
    assert res and res[0][1] >= 60


def test_fajitas_no_aceptan_tortilla_de_patata_con_nota_completa():
    p = _prod("Fajitas integrales", "Despensa")
    assert candidatos(p, [_art("Tortilla de patata Dia 500 g", "Platos preparados")]) == []


def test_presentacion_no_rompe_el_rechazo_de_ingredientes():
    p = _prod("Espinaca baby", "Verdura y fruta")
    assert candidatos(p, [_art("Salsa de espinaca baby", None)]) == []


def test_avena_acepta_copos_de_avena_por_sinonimo():
    p = _producto("Avena")
    assert puntuar(p, _articulo("Copos de avena Hacendado 500 g")) >= 60


def test_cocido_solo_penaliza_si_el_producto_no_lo_pide():
    assert puntuar(_producto("Jamón cocido"), _articulo("Jamón cocido extra 200 g")) >= 100
    assert puntuar(_producto("Jamón"), _articulo("Jamón serrano 200 g")) >= 60
    assert puntuar(_producto("Jamón"), _articulo("Jamón cocido 200 g")) < 60


@pytest.mark.parametrize("producto,seccion,nombre,categoria", [
    ("Plátano", "Verdura y fruta", "Champú plátano Imaqe 400 ml", "Champú"),
    ("Plátano", "Verdura y fruta", "Mascarilla plátano Imaqe 300 ml", "Acondicionadores y mascarillas"),
    ("Mandarina", "Verdura y fruta", "SORBETE FRIGO MANDARINA 1000 ML", "Helado en tarrina"),
    ("Yogur natural", "Lácteos", "TARRINA LA FAGEDA YOGUR NATURAL 500 ML", "Helado en tarrina"),
    ("Huevos", "Carne, pescado y huevos", "Huevo de chocolate con sorpresa", "Chocolatinas y bombones"),
    ("Nueces", "Despensa", "Nuez moscada molida", "Especias"),
])
def test_residuos_de_la_cache_real_no_entran(producto, seccion, nombre, categoria):
    assert candidatos(_prod(producto, seccion), [_art(nombre, categoria)]) == []
